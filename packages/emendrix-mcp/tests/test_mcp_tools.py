"""Every tool over the committed fixture: what it selects, how it pages, what it carries.

The fixture holds two toy acts and three events (see `test_record_reader.py` in the
`emendrix-record` member). Its texts are short, so paging is exercised with a small
`max_chars`; its one disputed change per act has the reason `textless_metadata_only`, and the
garden act's payload stores no `dispute_reason`.
"""

from __future__ import annotations

import json
import shutil
from datetime import date
from pathlib import Path
from typing import Any

import anyio
import httpx
import pytest
from pydantic import BaseModel

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.resources import methodology
from emendrix_mcp.rows import ChangeRow, EventRef
from emendrix_mcp.search_client import SearchClient
from emendrix_mcp.search_models import AUTHENTIC
from emendrix_mcp.tools_acts import NOT_GIVEN, list_acts
from emendrix_mcp.tools_event import describe_act, get_event, list_disputed
from emendrix_mcp.tools_history import HistoryResult, provision_history
from emendrix_mcp.tools_read import changes_since, find_provisions
from emendrix_mcp.tools_text import (
    LEADING_MARKER,
    MAX_CHARS_LIMIT,
    TRUNCATION_MARKER,
    TextPage,
    get_change,
    page,
)
from emendrix_record import certainty
from emendrix_record.reads import PERMALINK_UNAVAILABLE
from emendrix_record.reasons import REASON_SENTENCES
from emendrix_record.record import Record

FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"
CHANGELOGS = FIXTURES / "changelogs"
CATALOGUE = FIXTURES / "catalogue.json"

HOUSE = "house-rules"
GARDEN = "garden-rules"
EARLY = date(2026, 1, 1)


@pytest.fixture
def record() -> Record:
    return Record(CHANGELOGS, CATALOGUE)


def _raw(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _index(act: str) -> Any:
    return _raw(CHANGELOGS / "toy" / act / "index.json")


def _catalogue(act: str) -> Any:
    return next(row for row in _raw(CATALOGUE)["acts"] if row["key"] == act)


def _rows(result: BaseModel) -> list[ChangeRow]:
    """Every `ChangeRow` anywhere in a result."""
    found: list[ChangeRow] = []

    def walk(value: object) -> None:
        if isinstance(value, ChangeRow):
            found.append(value)
        elif isinstance(value, BaseModel):
            for name in type(value).model_fields:
                walk(getattr(value, name))
        elif isinstance(value, tuple | list):
            for item in value:
                walk(item)

    walk(result)
    return found


def _events(result: BaseModel) -> dict[str, EventRef]:
    """A result's `events` map, whichever result it is."""
    events = vars(result)["events"]
    assert isinstance(events, dict)
    return events


def _event(result: BaseModel, row: ChangeRow) -> EventRef:
    """The event a row names, read out of its result's `events` map."""
    return _events(result)[row.event]


def _history(
    record: Record, act: str, location: str, client: SearchClient | None = None
) -> HistoryResult:
    return anyio.run(provision_history, record, client, act, location)


def _every_result(record: Record) -> list[BaseModel]:
    return [
        list_acts(record),
        list_acts(record, detail=True),
        find_provisions(record, HOUSE, ""),
        changes_since(record, EARLY),
        _history(record, HOUSE, "AR 2"),
        get_change(record, HOUSE, "v3", "AR 9"),
        get_event(record, HOUSE, "v3"),
        list_disputed(record),
        describe_act(record, HOUSE),
    ]


# --- changes_since --------------------------------------------------------------------------


def test_changes_since_compares_the_basis_it_is_told(record: Record) -> None:
    updated = changes_since(record, date(2026, 8, 10), basis="updated_on")
    assert {(row.key, _event(updated, row).to_version) for row in updated.rows} == {(HOUSE, "v3")}
    assert list(updated.events) == [f"toy/{HOUSE}@v3"]
    detected = changes_since(record, date(2026, 8, 10), basis="detected_on")
    assert detected.rows == () and detected.events == {}
    detected = changes_since(record, date(2026, 8, 9), basis="detected_on")
    assert {(row.key, _event(detected, row).to_version) for row in detected.rows} == {(HOUSE, "v3")}
    assert changes_since(record, EARLY, basis="in_force").rows == ()
    assert changes_since(record, EARLY).basis == "version_date"


def test_changes_since_in_force_reads_the_row_date(tmp_path: Path) -> None:
    copy = tmp_path / "changelogs"
    shutil.copytree(CHANGELOGS, copy)
    path = copy / "toy" / HOUSE / "index.json"
    index = _raw(path)
    index["provisions"]["AR 2"][1]["in_force"] = "2026-09-01"
    path.write_text(json.dumps(index), encoding="utf-8")
    result = changes_since(Record(copy, None), date(2026, 9, 1), basis="in_force")
    assert [(row.key, row.location, _event(result, row).to_version) for row in result.rows] == [
        (HOUSE, "AR 2", "v2")
    ]
    assert changes_since(Record(copy, None), date(2026, 9, 2), basis="in_force").rows == ()


def test_excluding_disputed_drops_exactly_the_disputed_rows(record: Record) -> None:
    every = changes_since(record, EARLY).rows
    kept = changes_since(record, EARLY, include_disputed=False).rows
    assert [row for row in every if not row.row.disputed] == list(kept)
    assert len(every) - len(kept) == 2


def test_limit_keeps_the_newest_rows_and_counts_the_rest(record: Record) -> None:
    every = changes_since(record, EARLY, limit=500)
    assert len(every.rows) == 14 and every.omitted == 0 and every.next_cursor is None
    dates = [_event(every, row).updated_on for row in every.rows]
    assert dates == sorted(dates, reverse=True)
    short = changes_since(record, EARLY, limit=3)
    assert short.rows == every.rows[:3] and short.omitted == 11
    assert short.next_cursor is not None
    assert set(short.events) == {row.event for row in short.rows}


def test_an_act_the_record_does_not_hold_is_said_in_words(record: Record) -> None:
    result = changes_since(record, EARLY, acts=("attic-rules", HOUSE))
    (said,) = result.unavailable
    assert said.startswith("the record holds no act 'attic-rules'; ")
    assert {row.key for row in result.rows} == {HOUSE}


# --- provision_history and find_provisions --------------------------------------------------


def _numbered(tmp_path: Path) -> Record:
    """The fixture with the house act's `AR 2` row of v3 filed again under `AR 10` and `AR 10a`."""
    copy = tmp_path / "changelogs"
    shutil.copytree(CHANGELOGS, copy)
    path = copy / "toy" / HOUSE / "index.json"
    index = _raw(path)
    newest = index["provisions"]["AR 2"][0]
    index["provisions"] = {"AR 10a": [newest], **index["provisions"], "AR 10": [newest]}
    path.write_text(json.dumps(index), encoding="utf-8")
    return Record(copy, CATALOGUE)


ORDERED = ["AR 2", "AR 3", "AR 4", "AR 9", "AR 10", "AR 10a", "AN I"]


def test_an_events_rows_are_in_document_order(tmp_path: Path) -> None:
    result = get_event(_numbered(tmp_path), HOUSE, "v3")
    assert result.event is not None
    assert [row.location for row in result.event.rows] == ORDERED


def test_find_provisions_lists_in_document_order(tmp_path: Path) -> None:
    found = find_provisions(_numbered(tmp_path), HOUSE, "")
    assert [match.location for match in found.provisions] == ORDERED


def test_a_touched_provision_lists_its_stored_rows_newest_first(record: Record) -> None:
    result = _history(record, HOUSE, "AR 2")
    assert [row.row.model_dump(mode="json") for row in result.rows] == _index(HOUSE)["provisions"][
        "AR 2"
    ]
    assert (result.state, result.resolved, result.related) == ("changed", (), ())


def test_find_provisions_matches_names_and_headings_only(record: Record) -> None:
    by_heading = find_provisions(record, HOUSE, "bins")
    assert [(match.location, match.heading) for match in by_heading.provisions] == [
        ("AR 2", "Bins")
    ]
    assert by_heading.provisions[0].heading_version == "v3"
    by_code = find_provisions(record, HOUSE, "ar ")
    assert [match.location for match in by_code.provisions] == ["AR 2", "AR 3", "AR 4", "AR 9"]
    assert set(by_code.events) == {match.newest.event for match in by_code.provisions}
    assert find_provisions(record, HOUSE, "recycling").provisions == ()


def test_list_acts_filters_by_name_and_by_the_catalogue_sector(record: Record) -> None:
    assert [act.key for act in list_acts(record, query="garden").acts] == [GARDEN]
    assert len(list_acts(record, domain="housing").acts) == 2
    assert list_acts(record, domain="energy").acts == ()
    blind = list_acts(Record(CHANGELOGS, None), domain="housing")
    assert blind.acts == () and blind.unavailable[0] == NOT_GIVEN
    assert len(blind.unavailable) == 3


def _quiet_catalogue(tmp_path: Path) -> Path:
    """The fixture's catalogue with one more watched act, which holds no recorded change."""
    catalogue = _raw(CATALOGUE)
    quiet = {
        **_catalogue(HOUSE),
        "key": "quiet-rules",
        "label": "Quiet Rules of Flat 3B",
        "aliases": ["quiet hours"],
        "url": "https://example.org/acts/quiet-rules/",
        "feed": None,
        "provisions": {},
        "events": {},
        "waiting": [],
    }
    catalogue["acts"].append(quiet)
    path = tmp_path / "catalogue.json"
    path.write_text(json.dumps(catalogue), encoding="utf-8")
    return path


def test_list_acts_lists_a_watched_act_with_nothing_recorded(tmp_path: Path) -> None:
    record = Record(CHANGELOGS, _quiet_catalogue(tmp_path))
    result = list_acts(record)
    assert [act.key for act in result.acts] == [GARDEN, HOUSE, "quiet-rules"]
    quiet = result.acts[2]
    assert quiet.recorded is False and quiet.url == "https://example.org/acts/quiet-rules/"
    assert quiet.newest_version is None and quiet.updated_on is None
    assert (quiet.changes, quiet.disputed) == (0, 0)
    assert all(act.recorded for act in result.acts[:2])
    assert result.unavailable == () and result.details == ()
    assert [act.key for act in list_acts(record, query="quiet hours").acts] == ["quiet-rules"]


def test_list_acts_detail_is_aligned_with_the_rows(tmp_path: Path) -> None:
    record = Record(CHANGELOGS, _quiet_catalogue(tmp_path))
    result = list_acts(record, detail=True)
    assert [(d.corpus, d.key) for d in result.details] == [(a.corpus, a.key) for a in result.acts]
    garden, _, quiet = result.details
    assert garden.title == "Garden Rules of Flat 3B" and garden.row is not None
    assert garden.row.key == GARDEN and garden.aliases == ("garden rules",)
    assert quiet.title is None and quiet.row is None


def test_list_acts_without_a_catalogue_lists_the_recorded_acts() -> None:
    blind = list_acts(Record(CHANGELOGS, None))
    assert [act.key for act in blind.acts] == [GARDEN, HOUSE]
    assert blind.unavailable == (NOT_GIVEN,)
    assert all(act.recorded and act.label is None for act in blind.acts)


# --- get_change -----------------------------------------------------------------------------


def test_the_markers_are_fixed_text() -> None:
    assert TRUNCATION_MARKER == (
        "\n[… {omitted} characters omitted, continue with offset={next_offset}]"
    )
    assert LEADING_MARKER == "[… {offset} characters before this page, from offset=0]\n"


def _unmarked(text_page: TextPage) -> str:
    body = text_page.text
    if text_page.offset:
        body = body.removeprefix(LEADING_MARKER.format(offset=text_page.offset))
    if text_page.next_offset is not None:
        omitted = text_page.total_chars - text_page.next_offset
        marker = TRUNCATION_MARKER.format(omitted=omitted, next_offset=text_page.next_offset)
        assert body.endswith(marker)
        body = body.removesuffix(marker)
    return body


def test_a_long_side_is_cut_at_max_chars_and_marked(record: Record) -> None:
    stored = _raw(CHANGELOGS / "toy" / HOUSE / "changes" / "v2.json")["changes"][0]["change"]
    result = get_change(record, HOUSE, "v2", "AR 2", max_chars=10)
    assert result.change is not None and result.change.after is not None
    first = result.change.after
    marker = TRUNCATION_MARKER.format(omitted=len(stored["after"]) - 10, next_offset=10)
    assert first.text == stored["after"][:10] + marker
    assert (first.returned_chars, first.total_chars, first.next_offset) == (
        10,
        len(stored["after"]),
        10,
    )


@pytest.mark.parametrize("max_chars", [1, 7, 10, 35, 1000])
def test_paging_by_offset_loses_and_repeats_nothing(record: Record, max_chars: int) -> None:
    stored = _raw(CHANGELOGS / "toy" / HOUSE / "changes" / "v2.json")["changes"][0]["change"]
    for side in ("before", "after"):
        pieces: list[str] = []
        offset: int | None = 0
        while offset is not None:
            result = get_change(record, HOUSE, "v2", "AR 2", max_chars=max_chars, offset=offset)
            assert result.change is not None
            text_page = getattr(result.change, side)
            assert isinstance(text_page, TextPage) and text_page.offset == offset
            pieces.append(_unmarked(text_page))
            offset = text_page.next_offset
        assert "".join(pieces) == stored[side]


def test_max_chars_and_offset_are_clamped() -> None:
    assert page("abc", 0, 0).returned_chars == 1
    assert page("x" * (MAX_CHARS_LIMIT + 5), 0, 10**9).returned_chars == MAX_CHARS_LIMIT
    assert page("abc", -4, 2).offset == 0
    past = page("abc", 99, 2)
    assert (past.offset, past.returned_chars, past.next_offset) == (3, 0, None)
    assert page("abc", 0, 3).text == "abc"


def test_the_reason_comes_from_the_index_row_when_the_payload_lacks_it(record: Record) -> None:
    result = get_change(record, GARDEN, "v2", "AR 9")
    assert result.change is not None and result.change.row is not None
    assert result.change.row.dispute_reason == "textless_metadata_only"
    assert result.change.reason_sentence == REASON_SENTENCES["textless_metadata_only"]
    assert result.change.before is None and result.change.after is None


def test_get_change_returns_the_stored_facts_unaltered(record: Record) -> None:
    raw = _raw(CHANGELOGS / "toy" / HOUSE / "changes" / "v2.json")["changes"][0]
    result = get_change(record, HOUSE, "v2", "AR 2")
    assert result.change is not None
    dumped = result.change.model_dump(mode="json")
    for name in ("change_type", "heading", "changed_within", "signals", "applies_from"):
        assert dumped[name] == raw["change"][name], name
    assert dumped["sentences"] == raw["sentences"]
    assert dumped["before"]["text"] == raw["change"]["before"]
    assert result.change.sentences[0].citations[0].url == raw["sentences"][0]["citations"][0]["url"]
    assert result.change.provision_url == _catalogue(HOUSE)["provisions"]["AR 2"]


def test_the_sentence_on_moved_table_rows_is_returned_as_stored(tmp_path: Path) -> None:
    copy = tmp_path / "changelogs"
    shutil.copytree(CHANGELOGS, copy)
    path = copy / "toy" / HOUSE / "index.json"
    index = _raw(path)
    note = 'The table now has a row it did not have before: Entry 1, "alpha".'
    (stored,) = (row for row in index["provisions"]["AR 2"] if row["version"] == "v2")
    stored["row_note"] = note
    path.write_text(json.dumps(index), encoding="utf-8")
    record = Record(copy, CATALOGUE)
    change = get_change(record, HOUSE, "v2", "AR 2").change
    assert change is not None and change.row is not None
    assert change.row.row_note == note
    event = get_event(record, HOUSE, "v2").event
    assert event is not None
    assert {row.location: row.row.row_note for row in event.rows if row.row.row_note} == {
        "AR 2": note
    }


def test_an_unknown_change_is_said_in_words(record: Record) -> None:
    result = get_change(record, HOUSE, "v3", "AR 77")
    assert result.change is None and "'AR 77'" in result.unavailable[0]
    assert result.disclaimer == DISCLAIMER


def test_an_unknown_version_lists_the_newest_versions(record: Record) -> None:
    (said,) = get_change(record, HOUSE, "v9", "AR 2").unavailable
    assert said.startswith("the record holds no event of toy/house-rules producing 'v9'")
    assert said.endswith("; its newest versions are v3, v2")


def test_a_sub_provision_of_get_change_is_read_as_its_unit(record: Record) -> None:
    result = get_change(record, "House Rules of Flat 3B", "v2", "Article 2(1)")
    assert result.change is not None and result.change.location == "AR 2"
    assert result.change == get_change(record, HOUSE, "v2", "AR 2").change
    first, second, third = result.resolved
    assert "toy/house-rules" in first and second == "'Article 2(1)' read as AR 2 PA 1"
    assert third.startswith("AR 2 PA 1 lies in AR 2")


# --- get_event and list_disputed ------------------------------------------------------------


def test_get_event_names_the_units_only_one_signal_names(record: Record) -> None:
    result = get_event(record, HOUSE, "v3")
    assert result.event is not None and result.event.corroboration is not None
    assert result.event.view.event.instruction_only_units == ("AR 7",)
    assert result.event.view.event.metadata_only_units == ("AR 9",)
    assert result.event.corroboration.instruction_only_units == ("AR 7",)
    assert "AR 7" not in {row.location for row in result.event.rows}
    assert result.event.matches_index
    assert result.event.view.url == _catalogue(HOUSE)["events"]["v3"]


def test_list_disputed_groups_by_reason_with_the_published_sentence(record: Record) -> None:
    result = list_disputed(record)
    assert [(group.reason, group.sentence) for group in result.groups] == [
        ("textless_metadata_only", REASON_SENTENCES["textless_metadata_only"])
    ]
    assert [(row.key, row.location) for row in result.groups[0].rows] == [
        (GARDEN, "AR 9"),
        (HOUSE, "AR 9"),
    ]
    assert len(list_disputed(record, act=HOUSE).groups[0].rows) == 1
    assert list_disputed(record, reason="kind_mismatch").groups == ()
    unknown = list_disputed(record, reason="no_such_code")
    assert unknown.groups == () and "no_such_code" in unknown.unavailable[0]


# --- what every result carries --------------------------------------------------------------


def test_permalinks_are_the_catalogue_values(record: Record) -> None:
    result = changes_since(record, EARLY, limit=500)
    for row in _rows(result):
        listing = _catalogue(row.key)
        assert row.provision_url == listing["provisions"][row.location]
        event = _event(result, row)
        assert event.url == listing["events"][event.to_version]
    assert list_acts(record).acts[0].url == _catalogue(GARDEN)["url"]


def test_without_a_catalogue_every_permalink_is_unavailable() -> None:
    blind = Record(CHANGELOGS, None)
    pairs = [(result, row) for result in _every_result(blind) for row in _rows(result)]
    assert pairs
    for result, row in pairs:
        event = _event(result, row)
        assert row.provision_url is None and event.url is None
        assert row.provision_url_unavailable == PERMALINK_UNAVAILABLE
        assert event.url_unavailable == PERMALINK_UNAVAILABLE
    act = list_acts(blind).acts[0]
    assert act.url is None and act.label is None and act.recorded
    assert NOT_GIVEN in list_acts(blind).unavailable
    detail = list_acts(blind, detail=True).details[0]
    assert detail.url_unavailable == PERMALINK_UNAVAILABLE
    assert detail.title == "Garden Rules of Flat 3B"
    assert PERMALINK_UNAVAILABLE in methodology(blind)


def test_an_act_the_catalogue_omits_says_so_in_the_default_roster(tmp_path: Path) -> None:
    catalogue = json.loads(CATALOGUE.read_text(encoding="utf-8"))
    catalogue["acts"] = [act for act in catalogue["acts"] if act["key"] != GARDEN]
    partial = tmp_path / "catalogue.json"
    partial.write_text(json.dumps(catalogue), encoding="utf-8")
    result = list_acts(Record(CHANGELOGS, partial))
    garden = next(act for act in result.acts if act.key == GARDEN)
    assert garden.url is None
    assert result.unavailable == (f"permalink unavailable: the catalogue lists no toy/{GARDEN}",)


def test_every_result_carries_the_disclaimer_and_stored_rows(record: Record) -> None:
    stored = {
        (act, location, row["version"], row["occurrence"]): row
        for act in (HOUSE, GARDEN)
        for location, rows in _index(act)["provisions"].items()
        for row in rows
    }
    for result in _every_result(record):
        assert result.model_dump()["disclaimer"] == DISCLAIMER
        rows = _rows(result)
        if rows:
            assert set(_events(result)) == {row.event for row in rows}
        for row in rows:
            dumped = row.row.model_dump(mode="json")
            assert set(dumped["signals"]) == {
                "structural_diff",
                "corpus_metadata",
                "instruction_parse",
            }
            assert dumped == stored[(row.key, row.location, row.row.version, row.row.occurrence)]
            assert row.reason_sentence == (
                REASON_SENTENCES[dumped["dispute_reason"]] if dumped["disputed"] else None
            )
            assert row.certainty == certainty.level(row.row)
            assert row.certainty_say == certainty.say(row.row)
            assert row.in_force_note == certainty.in_force_note(row.row)
        if "amending" in type(result).model_fields:
            assert vars(result)["amending"] == {}


def test_the_methodology_names_no_figure(record: Record) -> None:
    text = methodology(record)
    assert DISCLAIMER in text
    assert not any(character.isdigit() for character in text)


# --- provision_history: what an empty history means ----------------------------------------


def _text_service(stored: set[str], requests: list[httpx.Request]) -> SearchClient:
    """A search service whose newest stored version of the house act holds `stored`."""

    def answer(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        location = request.url.params["location"]
        found = location in stored
        page = {"text": "w", "offset": 0, "returned_chars": 1, "total_chars": 9, "next_offset": 1}
        return httpx.Response(
            200,
            json={
                "corpus": "toy",
                "act": HOUSE,
                "location": location,
                "version": "v3",
                "version_date": None,
                "asked_at": None,
                "pending": False,
                "heading": None,
                "page": page if found else None,
                "parts": [],
                "authority_url": "",
                "page_url": "",
                "authentic": AUTHENTIC,
                "disclaimer": DISCLAIMER,
                "unavailable": []
                if found
                else [f"version v3 of the act has no provision at {location}"],
            },
        )

    return SearchClient("http://search.test", transport=httpx.MockTransport(answer))


def _lettered(tmp_path: Path) -> Record:
    """The fixture with the house act's newest `AR 2` row filed again under `AR 10a` only."""
    copy = tmp_path / "changelogs"
    shutil.copytree(CHANGELOGS, copy)
    path = copy / "toy" / HOUSE / "index.json"
    index = _raw(path)
    index["provisions"]["AR 10a"] = [index["provisions"]["AR 2"][0]]
    path.write_text(json.dumps(index), encoding="utf-8")
    return Record(copy, CATALOGUE)


def test_a_label_and_a_human_location_give_the_canonical_rows(record: Record) -> None:
    named = _history(record, "house rules", "Article 2")
    canonical = _history(record, HOUSE, "AR 2")
    assert named.rows == canonical.rows and named.rows
    assert named.resolved == (
        "act 'house rules' read as toy/house-rules, by its alias",
        "'Article 2' read as AR 2",
    )


def test_an_unchanged_unit_beside_a_lettered_sibling_says_both(tmp_path: Path) -> None:
    requests: list[httpx.Request] = []
    result = _history(_lettered(tmp_path), HOUSE, "Article 10", _text_service({"AR 10"}, requests))
    assert (result.state, result.rows, result.unavailable) == ("unchanged", (), ())
    assert [(unit.location, unit.newest_version) for unit in result.related] == [("AR 10a", "v3")]
    assert "No recorded change" not in result.sentence
    assert "related by numbering only" in result.sentence.casefold()
    assert result.window is not None and result.window.sentence in result.sentence
    (asked,) = requests
    assert dict(asked.url.params) == {
        "act": f"toy/{HOUSE}",
        "location": "AR 10",
        "max_chars": "1",
    }


def test_a_unit_the_act_does_not_have_is_not_a_provision(record: Record) -> None:
    result = _history(record, HOUSE, "AR 999", _text_service({"AR 9"}, []))
    assert result.state == "not_a_provision" and result.rows == ()
    assert result.candidates == ("AR 2", "AR 3", "AR 4", "AR 9", "AN I")
    assert "No recorded change" not in result.sentence
    assert result.unavailable == ("version v3 of the act has no provision at AR 999",)


def test_without_a_search_service_existence_is_unchecked(record: Record) -> None:
    result = _history(record, HOUSE, "AR 1")
    assert result.state == "unchecked" and result.rows == () and result.candidates == ()
    assert "could not be checked" in result.sentence
    assert not result.sentence.startswith("No recorded change")
    assert "search is not configured" in result.unavailable[0]


def test_a_service_that_fails_leaves_existence_unchecked(record: Record) -> None:
    failing = SearchClient(
        "http://search.test", transport=httpx.MockTransport(lambda _: httpx.Response(500))
    )
    result = _history(record, HOUSE, "AR 1", failing)
    assert result.state == "unchecked" and "status 500" in result.unavailable[0]


def test_a_sub_location_keeps_only_the_rows_that_touch_it(tmp_path: Path) -> None:
    copy = tmp_path / "changelogs"
    shutil.copytree(CHANGELOGS, copy)
    path = copy / "toy" / HOUSE / "index.json"
    index = _raw(path)
    index["provisions"]["AN I"][1]["changed_within"] = ["AN I", "AN I SLOT 1"]
    path.write_text(json.dumps(index), encoding="utf-8")
    result = _history(Record(copy, CATALOGUE), HOUSE, "AN I SLOT 2")
    assert [row.row.version for row in result.rows] == ["v3"]
    assert (result.state, result.unit, result.location) == ("changed", "AN I", "AN I SLOT 2")
    assert "filed under AN I" in result.sentence


def test_an_unread_act_or_location_is_said_and_never_guessed(record: Record) -> None:
    act = _history(record, "attic", "AR 2")
    assert act.state == "unchecked" and act.window is None
    assert act.unavailable[0].startswith("the record holds no act 'attic'")
    place = _history(record, HOUSE, "Article 6 bis")
    assert place.rows == () and "not a provision reference" in place.unavailable[0]
