"""`text_dates` over a copy of the record fixture with dates written into its rows.

The committed fixture names no date in any row, so each test copies it and sets `dates_added`,
`dates_removed` and two ISO `applies_from` values on rows of both toy acts. The house act's
events are `v2` (older) and `v3`; the garden act has `v2` only.
"""

from __future__ import annotations

import json
import re
import shutil
from datetime import date
from pathlib import Path
from typing import Any

import anyio
import mcp
import pytest

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.server import build_server
from emendrix_mcp.tools import READ_ONLY, TITLES
from emendrix_mcp.tools_dates import MEANING, PURPOSE, DatesResult, register_text_dates, text_dates
from emendrix_record.record import Record

FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"
CATALOGUE = FIXTURES / "catalogue.json"
HOUSE = "toy/house-rules"
GARDEN = "toy/garden-rules"

EARLY = date(2026, 8, 2)
MIDDLE = date(2027, 12, 2)
LATE = date(2028, 8, 2)

# (act, location, version) -> fields written over the stored row
EDITS: dict[tuple[str, str, str], dict[str, Any]] = {
    ("house-rules", "AR 2", "v2"): {"dates_added": [EARLY.isoformat()]},
    ("house-rules", "AR 2", "v3"): {
        "dates_added": [MIDDLE.isoformat()],
        "dates_removed": [EARLY.isoformat()],
    },
    ("house-rules", "AN I", "v3"): {"dates_added": [MIDDLE.isoformat()]},
    ("house-rules", "AR 4", "v2"): {"dates_removed": [LATE.isoformat()]},
    ("house-rules", "AR 3", "v3"): {"applies_from": MIDDLE.isoformat()},
    ("garden-rules", "AR 2", "v2"): {"dates_added": [MIDDLE.isoformat()]},
    ("garden-rules", "AR 3", "v2"): {"applies_from": "2026-09-01"},
}

# Every named date, in the order the tool lists them: date, act, document order, oldest event
# first, an added date before a removed one.
NAMED = [
    (EARLY, "added_to_text", HOUSE, "AR 2", "v2"),
    (EARLY, "removed_from_text", HOUSE, "AR 2", "v3"),
    (MIDDLE, "added_to_text", GARDEN, "AR 2", "v2"),
    (MIDDLE, "added_to_text", HOUSE, "AR 2", "v3"),
    (MIDDLE, "added_to_text", HOUSE, "AN I", "v3"),
    (LATE, "removed_from_text", HOUSE, "AR 4", "v2"),
]

# Copied from `tests/site_/test_dates_page.py` `BANNED`, the site's guard for the same data.
BANNED = (
    "deadline",
    "obligation",
    "duty",
    "requirement",
    "comes into effect",
    "takes effect",
    "enters into application",
    "becomes applicable",
    "compliance date",
    "calendar",
    "schedule",
    "milestone",
    "due",
    "starts",
    "begins to apply",
)
PAIRING = ("moved", "postponed", "delayed", "extended")


@pytest.fixture
def record(tmp_path: Path) -> Record:
    copy = tmp_path / "changelogs"
    shutil.copytree(FIXTURES / "changelogs", copy)
    for act in ("house-rules", "garden-rules"):
        path = copy / "toy" / act / "index.json"
        index = json.loads(path.read_text(encoding="utf-8"))
        for location, rows in index["provisions"].items():
            for row in rows:
                row.update(EDITS.get((act, location, row["version"]), {}))
        path.write_text(json.dumps(index), encoding="utf-8")
    return Record(copy, CATALOGUE)


def _named(result: DatesResult) -> list[tuple[date, str, str, str, str]]:
    return [
        (one.date, one.direction, one.act, one.location, one.event.rsplit("@", 1)[1])
        for one in result.named
    ]


def test_every_named_date_is_listed_in_date_then_document_order(record: Record) -> None:
    result = text_dates(record)
    assert result.unavailable == ()
    assert _named(result) == NAMED
    assert result.sentence == (
        "The recorded changes to the acts asked about hold 6 named dates in the record and "
        "2 `applies_from` dates in the record."
    )
    assert result.named[0].sentence == (
        "2026-08-02 added to the text of Art. 2 of House Rules of Flat 3B, by version v2."
    )
    assert result.named[1].sentence.startswith("2026-08-02 removed from the text of Art. 2 of ")
    assert result.named[4].sentence == (
        "2027-12-02 added to the text of Annex I of House Rules of Flat 3B, by version v3."
    )
    assert result.named[0].provision_url == "https://example.org/acts/house-rules/ar-2/"
    assert [(one.date, one.act, one.location) for one in result.applies_from] == [
        (date(2026, 9, 1), GARDEN, "AR 3"),
        (MIDDLE, HOUSE, "AR 3"),
    ]
    named = {one.event for one in (*result.named, *result.applies_from)}
    assert set(result.events) == named
    assert result.meaning == MEANING and result.disclaimer == DISCLAIMER
    assert result.next_cursor is None and result.omitted == 0


def test_the_range_is_inclusive_at_both_ends(record: Record) -> None:
    on_the_day = text_dates(record, from_date=MIDDLE, to_date=MIDDLE)
    assert _named(on_the_day) == NAMED[2:5]
    assert [one.act for one in on_the_day.applies_from] == [HOUSE]
    assert _named(text_dates(record, to_date=EARLY)) == NAMED[:2]
    assert _named(text_dates(record, from_date=date(2026, 8, 3))) == NAMED[2:]
    assert _named(text_dates(record, from_date=LATE)) == NAMED[5:]
    assert text_dates(record, from_date=LATE).applies_from == ()


def test_each_kind_lists_only_its_own_list(record: Record) -> None:
    named = text_dates(record, kind="named")
    assert named.applies_from == () and _named(named) == NAMED
    applies = text_dates(record, kind="applies_from")
    assert applies.named == () and applies.omitted == 0 and len(applies.applies_from) == 2
    assert {one.event for one in applies.applies_from} == set(applies.events)
    both = text_dates(record, kind="both")
    assert both.named == named.named and both.applies_from == applies.applies_from
    assert {named.unknown_count, applies.unknown_count} == {both.unknown_count}


def test_unknown_counts_unknown_rows_only(record: Record) -> None:
    # House: AR 3 v2, AR 4 v2, AR 4 v3, AR 9 v3 (AR 3 v3 now has a date); garden: AR 4, AR 9.
    every = text_dates(record)
    assert every.unknown_count == 6
    assert every.unknown_sentence == (
        "6 changes to the acts asked about carry `applies_from: unknown`: no application date "
        "could be read deterministically, which never means that no date applies."
    )
    garden = text_dates(record, acts=("garden rules",))
    assert garden.unknown_count == 2
    assert garden.resolved == ("act 'garden rules' read as toy/garden-rules, by its alias",)
    assert text_dates(record, from_date=LATE, to_date=LATE).unknown_count == 6


def test_named_dates_page_with_a_cursor(record: Record) -> None:
    first = text_dates(record, limit=4)
    assert _named(first) == NAMED[:4] and first.omitted == 2
    assert first.next_cursor is not None
    assert set(first.events) == {one.event for one in (*first.named, *first.applies_from)}
    second = text_dates(record, limit=4, cursor=first.next_cursor)
    assert _named(second) == NAMED[4:] and second.omitted == 0 and second.next_cursor is None
    assert second.applies_from == first.applies_from
    refused = text_dates(record, cursor="not-a-cursor")
    assert refused.named == () and "not one this server gave" in refused.unavailable[0]


def test_an_unknown_act_is_said_and_the_rest_answered(record: Record) -> None:
    result = text_dates(record, acts=("attic-rules", "house-rules"))
    (said,) = result.unavailable
    assert said.startswith("the record holds no act 'attic-rules'; ")
    assert _named(result) == [one for one in NAMED if one[2] == HOUSE]
    assert result.unknown_count == 4
    twice = text_dates(record, acts=("house rules", "toy/house-rules", "house-rules"))
    assert twice.named == result.named and twice.unknown_count == 4


def test_an_empty_answer_says_why(record: Record) -> None:
    nothing = text_dates(record, from_date=date(1999, 1, 1), to_date=date(1999, 12, 31))
    assert nothing.named == () and nothing.applies_from == () and nothing.unavailable == ()
    assert nothing.sentence.startswith(
        "No recorded change to the acts asked about holds a date from 1999-01-01 to 1999-12-31"
    )
    assert nothing.freshness in nothing.sentence
    reversed_range = text_dates(record, from_date=LATE, to_date=EARLY)
    assert reversed_range.named == () and reversed_range.applies_from == ()
    assert reversed_range.unavailable[0].startswith("from_date 2028-08-02 is after to_date")


def _words(text: str, phrases: tuple[str, ...]) -> list[str]:
    folded = text.casefold()
    return [phrase for phrase in phrases if re.search(rf"\b{re.escape(phrase)}\b", folded)]


def test_no_word_says_what_a_date_does(record: Record) -> None:
    result = text_dates(record)
    nothing = text_dates(record, from_date=date(1999, 1, 1), to_date=date(1999, 1, 1))
    texts = [
        PURPOSE,
        result.meaning,
        result.unknown_sentence,
        result.sentence,
        nothing.sentence,
        *(one.sentence for one in result.named),
    ]
    for text in texts:
        assert _words(text, (*BANNED, *PAIRING)) == [], text
    assert _words("a deadline was moved", (*BANNED, *PAIRING)) == ["deadline", "moved"]


def test_the_tool_is_registered_by_its_own_function_and_answers_over_the_client(
    record: Record,
) -> None:
    server = build_server(record)

    async def main() -> tuple[set[str], Any, Any]:
        async with mcp.Client(server) as client:
            before = {tool.name for tool in (await client.list_tools()).tools}
            register_text_dates(server, record, None)
            listed = {tool.name: tool for tool in (await client.list_tools()).tools}
            arguments = {"acts": ["house-rules"], "from_date": "2027-12-02", "limit": 1}
            called = await client.call_tool("text_dates", arguments)
            return before, listed["text_dates"], called

    before, listed, called = anyio.run(main)
    assert "text_dates" not in before
    assert listed.title == TITLES["text_dates"] and listed.annotations == READ_ONLY
    assert listed.description.startswith(PURPOSE)
    assert listed.output_schema is not None and "disclaimer" in listed.output_schema["properties"]
    assert not called.is_error
    expected = text_dates(record, ("house-rules",), MIDDLE, None, "both", 1)
    assert called.structured_content == expected.model_dump(mode="json")
    (text,) = called.content
    assert text.text == expected.model_dump_json()
