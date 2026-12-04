"""Every row carries the qualifier a relay must keep, first, beside the facts it qualifies.

A model summarising a row keeps `change_type` and `in_force` and drops what qualifies them, so
each row leads with its certainty level, the sentence to repeat when the level is not `agreed`,
and why `in_force` is null when it is. The rows here are the record fixture's stored rows, with
one of them stored disputed over a kind mismatch and given an in-force date.
"""

from __future__ import annotations

import json
import shutil
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

from emendrix_mcp.compact import answer
from emendrix_mcp.rows import ChangeRow
from emendrix_mcp.server import INSTRUCTIONS
from emendrix_mcp.tools_event import get_event, list_disputed
from emendrix_mcp.tools_read import changes_since
from emendrix_record.certainty import IN_FORCE_MISSING, SAY
from emendrix_record.record import Record

FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"
HOUSE = "house-rules"
CERTAINTY_FIELDS = ("certainty", "certainty_say", "in_force_note")


@pytest.fixture
def record(tmp_path: Path) -> Record:
    """The fixture with the house act's `AR 2` row of v3 stored disputed and in force."""
    copy = tmp_path / "changelogs"
    shutil.copytree(FIXTURES / "changelogs", copy)
    path = copy / "toy" / HOUSE / "index.json"
    index = json.loads(path.read_text(encoding="utf-8"))
    row = index["provisions"]["AR 2"][0]
    row.update(disputed=True, dispute_reason="kind_mismatch", in_force="2026-08-01")
    path.write_text(json.dumps(index), encoding="utf-8")
    return Record(copy, FIXTURES / "catalogue.json")


def _rows(record: Record, version: str) -> dict[str, ChangeRow]:
    event = get_event(record, HOUSE, version).event
    assert event is not None
    return {row.location: row for row in event.rows}


def _text_rows(result: BaseModel) -> list[dict[str, Any]]:
    """The rows of a result as a client reads them: out of the compact text copy."""
    content = answer(result).content[0]
    text: str = getattr(content, "text", "")
    found: list[dict[str, Any]] = []

    def walk(value: object) -> None:
        if isinstance(value, dict):
            if "row" in value and "event" in value:
                found.append(value)
            for each in value.values():
                walk(each)
        elif isinstance(value, list):
            for each in value:
                walk(each)

    walk(json.loads(text))
    return found


def test_a_disputed_row_says_so_in_the_sentence_to_repeat(record: Record) -> None:
    row = _rows(record, "v3")["AR 2"]
    assert (row.certainty, row.certainty_say) == ("disputed", SAY["disputed"])
    assert row.row.in_force is not None and row.in_force_note is None


def test_a_textless_row_leads_with_its_sentence(record: Record) -> None:
    row = _rows(record, "v3")["AR 9"]
    assert row.certainty == "textless"
    assert row.certainty_say == SAY["textless"]
    (shown,) = [
        each for each in _text_rows(get_event(record, HOUSE, "v3")) if each["location"] == "AR 9"
    ]
    keys = list(shown)
    assert keys[: keys.index("certainty_say")] == ["certainty"]
    assert keys[:3] == list(CERTAINTY_FIELDS)


def test_an_agreed_row_carries_no_sentence(record: Record) -> None:
    row = _rows(record, "v3")["AN I"]
    assert (row.certainty, row.certainty_say) == ("agreed", None)
    (shown,) = [
        each for each in _text_rows(get_event(record, HOUSE, "v3")) if each["location"] == "AN I"
    ]
    assert shown["certainty_say"] is None


def test_one_observing_signal_is_a_single_source(record: Record) -> None:
    row = _rows(record, "v2")["AR 2"]
    assert row.row.signals.structural_diff == "observed"
    assert (row.certainty, row.certainty_say) == ("single_source", SAY["single_source"])


def test_a_null_in_force_carries_the_note_and_stays_null(record: Record) -> None:
    for row in _rows(record, "v2").values():
        assert row.row.in_force is None
        assert row.in_force_note == IN_FORCE_MISSING


def test_a_row_stored_undisputed_is_never_called_disputed(tmp_path: Path) -> None:
    copy = tmp_path / "changelogs"
    shutil.copytree(FIXTURES / "changelogs", copy)
    path = copy / "toy" / HOUSE / "index.json"
    index = json.loads(path.read_text(encoding="utf-8"))
    index["provisions"]["AR 2"][0]["signals"]["instruction_parse"] = "absent"
    path.write_text(json.dumps(index), encoding="utf-8")
    row = _rows(Record(copy, FIXTURES / "catalogue.json"), "v3")["AR 2"]
    assert row.row.disputed is False
    assert row.certainty == "agreed"


def test_every_listed_row_puts_its_certainty_first(record: Record) -> None:
    results = (
        get_event(record, HOUSE, "v3"),
        changes_since(record, date(2026, 1, 1)),
        list_disputed(record),
    )
    for result in results:
        shown = _text_rows(result)
        assert shown
        for row in shown:
            assert tuple(row)[:3] == CERTAINTY_FIELDS


def test_a_level_is_never_called_a_confidence_or_a_percentage() -> None:
    said = " ".join(
        (
            INSTRUCTIONS,
            *(str(field.description) for field in ChangeRow.model_fields.values()),
            *(sentence or "" for sentence in SAY.values()),
        )
    ).casefold()
    assert "confidence" not in said and "%" not in said and "percent" not in said
