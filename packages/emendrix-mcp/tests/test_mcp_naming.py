"""The `amending` map: each amending act a result's rows name, once, as the site build names it.

The record fixture's rows name no amending act, so the house act's `AR 2` row of v3 and its
change in the payload are given three here: one the site's `amending.json` labels, one it knows
only by number, and one it does not list.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import date
from pathlib import Path
from typing import Any

import anyio
from pydantic import BaseModel

from emendrix_mcp.naming import AmendingName, Names
from emendrix_mcp.tools_event import get_event, list_disputed
from emendrix_mcp.tools_history import provision_history
from emendrix_mcp.tools_read import changes_since, find_provisions
from emendrix_mcp.tools_text import get_change
from emendrix_record.record import Record
from emendrix_record.site_files import AMENDING_FILE

FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"
HOUSE = "house-rules"
LABELLED, NUMBERED, UNKNOWN = "32026R1744", "32020R0561", "32099R9999"
NAMED = (LABELLED, NUMBERED, UNKNOWN)
NAMES = {
    "amending_schema": "1.0",
    "disclaimer": "Not legal advice.",
    "provenance": "A test's names.",
    "acts": [
        {
            "key": NUMBERED,
            "number": "Regulation (EU) 2020/561",
            "title": "",
            "label": "",
            "eurlex_url": f"https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:{NUMBERED}",
            "url": "",
            "amends": [f"toy/{HOUSE}"],
        },
        {
            "key": LABELLED,
            "number": "Regulation (EU) 2026/1744",
            "title": "A regulation amending the house rules",
            "label": "Digital Omnibus on AI",
            "eurlex_url": f"https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:{LABELLED}",
            "url": "https://example.org/amendments/32026r1744/",
            "amends": [f"toy/{HOUSE}"],
        },
    ],
}


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _record(tmp_path: Path, names: bool) -> Record:
    """The fixture whose house `AR 2` change of v3 names the three acts, `amending.json` or not."""
    copy = tmp_path / "changelogs"
    shutil.copytree(FIXTURES / "changelogs", copy)
    act = copy / "toy" / HOUSE
    payload_path = act / "changes" / "v3.json"
    payload = _load(payload_path)
    for emitted in payload["changes"]:
        if emitted["change"]["provision"]["location"] == "AR 2":
            emitted["change"]["amending_acts"] = [{"corpus": "eu", "key": key} for key in NAMED]
    raw = json.dumps(payload).encode()
    payload_path.write_bytes(raw)
    index = _load(act / "index.json")
    index["provisions"]["AR 2"][0]["amending_acts"] = list(NAMED)
    for event in index["events"]:
        if event["to_version"] == "v3":
            event["sha256"] = hashlib.sha256(raw).hexdigest()
    (act / "index.json").write_text(json.dumps(index), encoding="utf-8")
    site = tmp_path / "site"
    site.mkdir()
    shutil.copy(FIXTURES / "catalogue.json", site / "catalogue.json")
    if names:
        (site / AMENDING_FILE).write_text(json.dumps(NAMES), encoding="utf-8")
    return Record(copy, site / "catalogue.json")


def _every_result(record: Record) -> list[BaseModel]:
    return [
        find_provisions(record, HOUSE, "AR 2"),
        changes_since(record, date(2026, 1, 1)),
        anyio.run(provision_history, record, None, HOUSE, "AR 2"),
        get_event(record, HOUSE, "v3"),
        get_change(record, HOUSE, "v3", "AR 2"),
    ]


def _map(result: BaseModel) -> dict[str, AmendingName]:
    found = vars(result)["amending"]
    assert isinstance(found, dict)
    return found


def test_each_amending_act_is_named_once_in_first_mention_order(tmp_path: Path) -> None:
    for result in _every_result(_record(tmp_path, names=True)):
        named = _map(result)
        assert list(named) == list(NAMED), type(result).__name__
        assert named[LABELLED] == AmendingName(
            key=LABELLED,
            number="Regulation (EU) 2026/1744",
            label="Digital Omnibus on AI",
            title="A regulation amending the house rules",
            url="https://example.org/amendments/32026r1744/",
            eurlex_url=f"https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:{LABELLED}",
        )
        assert (named[NUMBERED].number, named[NUMBERED].label) == ("Regulation (EU) 2020/561", None)
        assert (named[NUMBERED].title, named[NUMBERED].url) == (None, None)
        assert named[UNKNOWN] == AmendingName(
            key=UNKNOWN, number=None, label=None, title=None, url=None, eurlex_url=None
        )
        assert vars(result)["unavailable"] == (), type(result).__name__


def test_rows_keep_the_keys_as_stored(tmp_path: Path) -> None:
    event = get_event(_record(tmp_path, names=True), HOUSE, "v3").event
    assert event is not None
    (row,) = [row for row in event.rows if row.location == "AR 2"]
    assert row.row.amending_acts == NAMED


def test_without_the_names_file_keys_alone_and_one_sentence(tmp_path: Path) -> None:
    for result in _every_result(_record(tmp_path, names=False)):
        named = _map(result)
        assert list(named) == list(NAMED)
        assert all(name.number is None and name.label is None for name in named.values())
        (said,) = [each for each in vars(result)["unavailable"] if AMENDING_FILE in each]
        assert said.startswith("the amending-act names are unavailable")


def test_rows_that_name_nothing_have_an_empty_map_and_no_sentence(tmp_path: Path) -> None:
    record = _record(tmp_path, names=False)
    for result in (get_event(record, HOUSE, "v2"), list_disputed(record)):
        assert _map(result) == {}
        assert vars(result)["unavailable"] == ()


def test_the_names_file_is_not_read_when_no_key_is_asked() -> None:
    class Unread(Record):
        def amending(self) -> Any:
            raise AssertionError("read")

    names = Names(Unread(FIXTURES / "changelogs", FIXTURES / "catalogue.json"))
    assert names.of(()) == {} and names.unavailable == ()
