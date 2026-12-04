"""`amending_act`: the stored attributions of one amending act, grouped by the act it amended.

The record fixture's rows name no amending act, so the tests attribute some here: the omnibus
to rows of both acts, one row of each event, the disputed `AR 9` among them; a second act, known
only by number, to two house rows, one of which the omnibus also names; a third act listed in
`amending.json` with no row at all; and a fourth named by a row and missing from the file.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import anyio
import mcp

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.server import build_server
from emendrix_mcp.tools import TITLES
from emendrix_mcp.tools_amending import (
    NAMED_BY,
    NOT_PENDING,
    AmendingResult,
    amending_act,
    register_amending_act,
)
from emendrix_record.ordering import location_key
from emendrix_record.record import Record
from emendrix_record.site_files import AMENDING_FILE

FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"
HOUSE, GARDEN = "toy/house-rules", "toy/garden-rules"
OMNIBUS, NUMBERED, IDLE, UNLISTED = "32026R1744", "32020R0561", "32021R0001", "32099R9999"
SHARED_TITLE = "A regulation amending the rules of Flat 3B"
ATTRIBUTED: dict[str, dict[tuple[str, str], list[str]]] = {
    "house-rules": {
        ("AR 2", "v3"): [OMNIBUS, NUMBERED],
        ("AR 9", "v3"): [OMNIBUS],
        ("AN I", "v2"): [OMNIBUS],
        ("AR 4", "v2"): [NUMBERED],
        ("AR 3", "v2"): [UNLISTED],
    },
    "garden-rules": {("AR 3", "v2"): [OMNIBUS]},
}


def _row(key: str, number: str, label: str, title: str, amends: list[str]) -> dict[str, Any]:
    return {
        "key": key,
        "number": number,
        "title": title,
        "label": label,
        "eurlex_url": f"https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:{key}",
        "url": f"https://example.org/amendments/{key.lower()}/" if amends else "",
        "amends": amends,
    }


NAMES = {
    "amending_schema": "1.0",
    "disclaimer": "Not legal advice.",
    "provenance": "A test's names.",
    "acts": [
        _row(NUMBERED, "Regulation (EU) 2020/561", "", "", [HOUSE]),
        _row(IDLE, "Regulation (EU) 2021/1", "", SHARED_TITLE, []),
        _row(
            OMNIBUS,
            "Regulation (EU) 2026/1744",
            "Digital Omnibus on AI",
            SHARED_TITLE,
            [
                GARDEN,
                HOUSE,
            ],
        ),
    ],
}


def _record(tmp_path: Path, names: bool = True) -> Record:
    copy = tmp_path / "changelogs"
    shutil.copytree(FIXTURES / "changelogs", copy)
    for act, attributed in ATTRIBUTED.items():
        path = copy / "toy" / act / "index.json"
        index = json.loads(path.read_text(encoding="utf-8"))
        for (location, version), keys in attributed.items():
            (row,) = [row for row in index["provisions"][location] if row["version"] == version]
            row["amending_acts"] = keys
        path.write_text(json.dumps(index), encoding="utf-8")
    site = tmp_path / "site"
    site.mkdir()
    shutil.copy(FIXTURES / "catalogue.json", site / "catalogue.json")
    if names:
        (site / AMENDING_FILE).write_text(json.dumps(NAMES), encoding="utf-8")
    return Record(copy, site / "catalogue.json")


def _seen(result: AmendingResult) -> list[tuple[str, str, str]]:
    return [(f"{row.corpus}/{row.key}", row.location, row.row.version) for row in result.rows]


def test_by_key_every_attributed_row_grouped_by_amended_act(tmp_path: Path) -> None:
    result = amending_act(_record(tmp_path), OMNIBUS)
    assert result.unavailable == () and result.resolved == ()
    assert result.instrument is not None and result.instrument.key == OMNIBUS
    assert result.instrument.label == "Digital Omnibus on AI"
    assert result.named_by == NAMED_BY and result.disclaimer == DISCLAIMER
    assert _seen(result) == [
        (GARDEN, "AR 3", "v2"),
        (HOUSE, "AR 2", "v3"),
        (HOUSE, "AR 9", "v3"),
        (HOUSE, "AN I", "v2"),
    ]
    garden, house = result.acts
    assert (garden.act, garden.label) == (GARDEN, "Garden Rules of Flat 3B")
    assert house.url == "https://example.org/acts/house-rules/"
    assert house.events == (f"{HOUSE}@v3", f"{HOUSE}@v2")
    assert house.provisions == ("AR 2", "AR 9", "AN I")
    assert (house.touched, house.disputed) == (3, 1)
    assert set(result.events) == {f"{GARDEN}@v2", f"{HOUSE}@v3", f"{HOUSE}@v2"}
    assert result.sentence == (
        f"Digital Omnibus on AI changed 2 watched acts in 3 versions. {NOT_PENDING}"
    )


def test_by_number_and_by_label_case_and_whitespace_folded(tmp_path: Path) -> None:
    record = _record(tmp_path)
    by_number = amending_act(record, "regulation (eu)  2020/561")
    assert by_number.instrument is not None and by_number.instrument.key == NUMBERED
    assert by_number.resolved == (
        f"amending act 'regulation (eu)  2020/561' read as {NUMBERED}, by its number",
    )
    assert _seen(by_number) == [(HOUSE, "AR 2", "v3"), (HOUSE, "AR 4", "v2")]
    assert by_number.sentence.startswith("Regulation (EU) 2020/561 changed 1 watched act in 2 ")
    by_label = amending_act(record, "  digital OMNIBUS on ai ")
    assert by_label.instrument is not None and by_label.instrument.key == OMNIBUS
    assert "by its label" in by_label.resolved[0]
    assert amending_act(record, OMNIBUS.lower()).resolved[0].endswith("by its key")


def test_an_ambiguous_and_an_unknown_name_are_refused_with_names(tmp_path: Path) -> None:
    record = _record(tmp_path)
    ambiguous = amending_act(record, SHARED_TITLE.upper())
    assert ambiguous.instrument is None and ambiguous.rows == () and ambiguous.acts == ()
    (said,) = ambiguous.unavailable
    assert "more than one amending act" in said and IDLE in said and OMNIBUS in said
    unknown = amending_act(record, "Digital Omnibus on A")
    assert unknown.instrument is None
    (said,) = unknown.unavailable
    assert "a string rule, not a match" in said
    assert said.index(f"Digital Omnibus on AI ({OMNIBUS})") < said.index(NUMBERED)


def test_summary_returns_the_groups_alone(tmp_path: Path) -> None:
    record = _record(tmp_path)
    rows, summary = amending_act(record, OMNIBUS), amending_act(record, OMNIBUS, view="summary")
    assert summary.rows == () and summary.next_cursor is None and summary.omitted == 0
    assert (summary.acts, summary.events, summary.sentence) == (
        rows.acts,
        rows.events,
        rows.sentence,
    )


def test_counts_equal_the_rows(tmp_path: Path) -> None:
    result = amending_act(_record(tmp_path), OMNIBUS)
    for act in result.acts:
        mine = [row for row in result.rows if f"{row.corpus}/{row.key}" == act.act]
        locations = sorted({row.location for row in mine}, key=location_key)
        assert act.provisions == tuple(locations) and act.touched == len(locations)
        assert act.disputed == sum(row.row.disputed for row in mine)
        assert act.events == tuple(dict.fromkeys(row.event for row in mine))


def test_pages_walk_every_row_once(tmp_path: Path) -> None:
    record = _record(tmp_path)
    whole = amending_act(record, OMNIBUS).rows
    walked: list[Any] = []
    cursor: str | None = None
    while True:
        page = amending_act(record, OMNIBUS, limit=3, cursor=cursor)
        walked.extend(page.rows)
        assert page.omitted == len(whole) - len(walked)
        assert set(page.events) == set(amending_act(record, OMNIBUS).events)
        if page.next_cursor is None:
            break
        cursor = page.next_cursor
    assert tuple(walked) == whole
    bad = amending_act(record, OMNIBUS, cursor="nonsense")
    assert bad.rows == () and "not one this server gave" in bad.unavailable[-1]


def test_a_row_naming_two_instruments_is_listed_under_each(tmp_path: Path) -> None:
    record = _record(tmp_path)
    omnibus, numbered = amending_act(record, OMNIBUS), amending_act(record, NUMBERED)
    assert (HOUSE, "AR 2", "v3") in _seen(omnibus) and (HOUSE, "AR 2", "v3") in _seen(numbered)
    assert list(omnibus.amending) == [NUMBERED]
    assert omnibus.amending[NUMBERED].number == "Regulation (EU) 2020/561"
    assert list(numbered.amending) == [OMNIBUS]


def test_an_act_with_no_row_and_one_the_file_does_not_list(tmp_path: Path) -> None:
    record = _record(tmp_path)
    idle = amending_act(record, IDLE)
    assert idle.acts == () and idle.rows == () and idle.unavailable == ()
    assert idle.sentence == (
        f"No recorded change in the watched acts names Regulation (EU) 2021/1. {NOT_PENDING}"
    )
    unlisted = amending_act(record, UNLISTED)
    assert unlisted.unavailable == () and _seen(unlisted) == [(HOUSE, "AR 3", "v2")]
    assert unlisted.instrument is not None and unlisted.instrument.number is None


def test_without_the_names_file_a_key_still_works(tmp_path: Path) -> None:
    record = _record(tmp_path, names=False)
    result = amending_act(record, OMNIBUS)
    assert len(result.rows) == 4 and result.instrument is not None
    assert result.instrument.label is None
    (said,) = result.unavailable
    assert said.startswith("the amending-act names are unavailable") and AMENDING_FILE in said
    assert result.sentence.startswith(f"{OMNIBUS} changed 2 watched acts in 3 versions.")
    by_label = amending_act(record, "Digital Omnibus on AI")
    assert by_label.rows == () and by_label.unavailable == result.unavailable
    assert by_label.sentence.startswith("No recorded change in the watched acts names Digital")


def test_registered_and_called_over_the_client(tmp_path: Path) -> None:
    record = _record(tmp_path)
    server = build_server(record)
    register_amending_act(server, record, None)

    async def main() -> tuple[Any, dict[str, Any] | None]:
        async with mcp.Client(server) as client:
            listed = {each.name: each for each in (await client.list_tools()).tools}
            called = await client.call_tool(
                "amending_act", {"name": "Digital Omnibus on AI", "view": "summary"}
            )
            assert not called.is_error
            return listed["amending_act"], called.structured_content

    listed, answer = anyio.run(main)
    assert listed.title == TITLES["amending_act"]
    assert listed.annotations is not None and listed.annotations.read_only_hint is True
    assert answer is not None and answer["disclaimer"] == DISCLAIMER
    assert [act["act"] for act in answer["acts"]] == [GARDEN, HOUSE]
    assert answer["rows"] == []
