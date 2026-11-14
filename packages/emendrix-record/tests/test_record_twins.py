"""`twin_maps` and `twin_of` over a twin map written here by hand.

`tests/output/test_record_texts.py` in the `emendrix` suite holds this reader to a map the
pipeline's own `render` wrote; these tests pin the lookups on their own.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from emendrix_record import DISCLAIMER
from emendrix_record.reads import Unavailable
from emendrix_record.twins import TwinAnswer, TwinMapFile, twin_maps, twin_of

_PATH = "twins/toy-alpha--toy-beta.json"


def _map() -> dict[str, Any]:
    return {
        "twins_schema": "1.0",
        "disclaimer": DISCLAIMER,
        "method": {"measure": "word-ratio", "floor": 0.6, "verified_on": "2026-10-19"},
        "a": {"corpus": "toy", "key": "alpha", "version": "v1"},
        "b": {"corpus": "toy", "key": "beta", "version": "b1"},
        "pairs": [
            {
                "a": "AR 2",
                "b": "AR 1",
                "ratio": 0.975,
                "identical": False,
                "numbering_only": False,
                "children": [{"a": "AR 2 PA 1", "b": "AR 1 PA 1", "ratio": 0.9}],
                "passages": [{"a": "w001 w002", "b": "w001 x w002", "cut": False}],
                "passages_omitted": 0,
                "passages_withheld": False,
                "headings_equal": True,
            }
        ],
        "unpaired_a": [{"unit": "AR 1", "best": None, "ratio": None}],
        "unpaired_b": [{"unit": "AR 3", "best": "AR 1", "ratio": 0.7}],
    }


@pytest.fixture
def changelogs(tmp_path: Path) -> Path:
    (tmp_path / "twins").mkdir()
    (tmp_path / _PATH).write_text(json.dumps(_map(), indent=2) + "\n", encoding="utf-8")
    return tmp_path


def test_the_maps_read_in_path_order(changelogs: Path) -> None:
    (changelogs / "twins" / "notes.txt").write_text("not a map", encoding="utf-8")
    maps = twin_maps(changelogs)
    assert [read.path for read in maps if isinstance(read, TwinMapFile)] == [_PATH]


def test_no_twins_directory_is_no_maps(tmp_path: Path) -> None:
    assert twin_maps(tmp_path) == ()


def test_a_unit_finds_its_twin_from_side_a(changelogs: Path) -> None:
    answer = twin_of(changelogs, "toy", "alpha", "AR 2")
    assert isinstance(answer, TwinAnswer)
    (found,) = answer.twins
    assert (found.side, found.version, found.twin_unit) == ("a", "v1", "AR 1")
    assert (found.twin.key, found.twin.version) == ("beta", "b1")
    assert (found.pair.ratio, found.pair.identical, found.pair.numbering_only) == (
        0.975,
        False,
        False,
    )
    assert found.pair.passages[0].b == "w001 x w002"
    assert (found.method.floor, found.method.verified_on) == (0.6, "2026-10-19")
    assert answer.disclaimer == DISCLAIMER


def test_a_unit_finds_its_twin_from_side_b(changelogs: Path) -> None:
    answer = twin_of(changelogs, "toy", "beta", "AR 1")
    assert isinstance(answer, TwinAnswer)
    (found,) = answer.twins
    assert (found.side, found.version, found.twin_unit, found.twin.key) == (
        "b",
        "b1",
        "AR 2",
        "alpha",
    )


def test_an_unpaired_unit_and_an_unknown_one_are_told_apart(changelogs: Path) -> None:
    unpaired = twin_of(changelogs, "toy", "beta", "AR 3")
    unknown = twin_of(changelogs, "toy", "beta", "AR 99")
    elsewhere = twin_of(changelogs, "toy", "gamma", "AR 1")
    assert isinstance(unpaired, Unavailable) and "has no twin" in unpaired.reason
    assert isinstance(unknown, Unavailable) and "not a unit of any" in unknown.reason
    assert isinstance(elsewhere, Unavailable) and "not a unit of any" in elsewhere.reason


def test_an_unreadable_map_is_a_value_and_is_named_in_the_answer(changelogs: Path) -> None:
    (changelogs / "twins" / "toy-alpha--toy-zeta.json").write_text("{", encoding="utf-8")
    maps = twin_maps(changelogs)
    assert sum(isinstance(read, Unavailable) for read in maps) == 1
    answer = twin_of(changelogs, "toy", "alpha", "AR 2")
    assert isinstance(answer, TwinAnswer)
    assert len(answer.notes) == 1 and "toy-alpha--toy-zeta.json" in answer.notes[0]
    missing = twin_of(changelogs, "toy", "alpha", "AR 99")
    assert isinstance(missing, Unavailable) and "could not be read" in missing.reason
