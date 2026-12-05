"""How fresh an answer is, read from the catalogue: how far the poller had read, what waits.

The fixture catalogue says the poller had read the notices through 2026-08-12, that the garden
act has a version announced with no English text since 2026-08-10, and that the house act has
an amendment producing `v4` awaiting consolidation since 2026-08-11.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from emendrix_mcp.freshness import PENDING, UNOFFERED, freshness, unrecorded_reason
from emendrix_mcp.tools_acts import list_acts
from emendrix_mcp.tools_read import changes_since
from emendrix_record.record import Record

FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"
CHANGELOGS = FIXTURES / "changelogs"
CATALOGUE = FIXTURES / "catalogue.json"
THROUGH = date(2026, 8, 12)


@pytest.fixture
def record() -> Record:
    return Record(CHANGELOGS, CATALOGUE)


def _quiet(key: str, waiting: list[dict[str, Any]]) -> dict[str, Any]:
    """A watched act that holds no recorded change."""
    return {
        "aliases": [],
        "corpus": "toy",
        "domain": "Housing",
        "eurlex_url": "",
        "events": {},
        "feed": None,
        "key": key,
        "label": key,
        "long_name": "",
        "provisions": {},
        "url": f"https://example.org/acts/{key}/",
        "waiting": waiting,
    }


def _with_quiet_acts(tmp_path: Path, through: str | None = "2026-08-12") -> Record:
    catalogue = json.loads(CATALOGUE.read_text(encoding="utf-8"))
    catalogue["checked_through"] = through
    catalogue["acts"] += [
        _quiet("attic-rules", [{"first_seen": "2026-07-01", "state": UNOFFERED, "version": "v1"}]),
        _quiet("cellar-rules", [{"first_seen": None, "state": PENDING, "version": None}]),
        _quiet("quiet-rules", []),
    ]
    path = tmp_path / "catalogue.json"
    path.write_text(json.dumps(catalogue), encoding="utf-8")
    return Record(CHANGELOGS, path)


def test_checked_through_and_waiting_are_the_catalogues(record: Record) -> None:
    result = list_acts(record)
    assert result.checked_through == THROUGH
    garden, house = result.acts
    assert {
        act: [(w.state, w.version, w.first_seen) for w in views]
        for act, views in result.waiting.items()
    } == {
        "toy/garden-rules": [(UNOFFERED, None, date(2026, 8, 10))],
        "toy/house-rules": [(PENDING, "v4", date(2026, 8, 11))],
    }
    assert garden.unrecorded_reason is None and house.unrecorded_reason is None
    assert result.freshness == (
        "The poller had read the EU's notices through 2026-08-12; 1 announced amendment to the "
        "acts asked about awaits consolidation; 1 announced version of the acts asked about is "
        "not offered in English."
    )


def test_the_freshness_is_of_the_acts_asked_about(record: Record) -> None:
    house = changes_since(record, date(2026, 1, 1), acts=("house-rules",))
    assert set(house.waiting) == {"toy/house-rules"}
    assert "1 announced amendment" in house.freshness and "English" not in house.freshness
    garden = list_acts(record, query="garden")
    assert set(garden.waiting) == {"toy/garden-rules"}
    assert "not offered in English" in garden.freshness and "consolidation" not in garden.freshness


def test_every_unrecorded_act_says_why(tmp_path: Path) -> None:
    acts = {act.key: act for act in list_acts(_with_quiet_acts(tmp_path)).acts}
    assert acts["attic-rules"].unrecorded_reason == (
        "English text is not offered for its newest version (since 2026-07-01)"
    )
    assert acts["cellar-rules"].unrecorded_reason == (
        "an amendment awaits consolidation (since an unknown date)"
    )
    assert acts["quiet-rules"].unrecorded_reason == (
        "watched, and no change recorded through 2026-08-12"
    )
    blind = list_acts(_with_quiet_acts(tmp_path, through=None)).acts
    quiet = next(act for act in blind if act.key == "quiet-rules")
    assert quiet.unrecorded_reason is not None
    assert "does not say how far the poller had read" in quiet.unrecorded_reason


def test_unrecorded_reason_prefers_the_missing_english_text() -> None:
    views = freshness(Record(CHANGELOGS, CATALOGUE)).waiting
    both = (*views["toy/house-rules"], *views["toy/garden-rules"])
    assert unrecorded_reason(both, THROUGH).startswith("English text is not offered")


def test_an_empty_changes_since_says_how_far_the_poller_had_read(record: Record) -> None:
    result = changes_since(record, date(2027, 1, 1))
    assert result.rows == () and result.checked_through == THROUGH
    assert result.sentence.startswith(
        "No recorded change to the acts asked about has `version_date` on or after 2027-01-01."
    )
    assert result.sentence.endswith(result.freshness)
    assert "through 2026-08-12" in result.sentence
    assert "awaits consolidation" in result.sentence


def test_a_non_empty_answer_keeps_the_freshness_beside_the_rows(record: Record) -> None:
    result = changes_since(record, date(2026, 1, 1))
    assert result.rows and result.freshness.startswith("The poller had read")
    assert result.freshness not in result.sentence


def test_without_a_catalogue_the_freshness_is_unknown_and_says_why() -> None:
    blind = Record(CHANGELOGS, None)
    for result in (list_acts(blind), changes_since(blind, date(2026, 1, 1))):
        assert result.checked_through is None
        assert "no site catalogue was given" in result.freshness
    assert changes_since(blind, date(2026, 1, 1)).waiting == {}
    assert list_acts(blind).waiting == {}


def test_an_unreadable_catalogue_is_said_as_such(tmp_path: Path) -> None:
    broken = tmp_path / "catalogue.json"
    broken.write_text("{", encoding="utf-8")
    result = list_acts(Record(CHANGELOGS, broken))
    assert result.checked_through is None
    assert "the site catalogue could not be read" in result.freshness
