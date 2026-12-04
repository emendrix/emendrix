"""The record reads the site build's list of amending acts beside its catalogue.

The document below is written here, beside a copy of the fixture catalogue, because the committed
fixture tree is the writers' output byte for byte and its changelogs name no amending act. Its
three rows are the three states a name can be in: a watchlist label, only a number rendered from
the key, and nothing but the key. The acts and names are invented. A contract test in the
`emendrix` suite holds the member's models to the site build's, over a file the build wrote.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from emendrix_record import DISCLAIMER
from emendrix_record.amending import AmendingFile
from emendrix_record.record import Record, Unavailable
from emendrix_record.site_files import AMENDING_FILE

TESTS = Path(__file__).resolve().parent
CHANGELOGS = TESTS / "fixtures" / "changelogs"
CATALOGUE = TESTS / "fixtures" / "catalogue.json"

DOCUMENT: dict[str, Any] = {
    "amending_schema": "1.0",
    "disclaimer": DISCLAIMER,
    "provenance": "Derived by the site build; not part of the record.",
    "acts": [
        {
            "key": "house-rules-amendment-1",
            "number": "Rule change 1",
            "title": "",
            "label": "June rule change",
            "eurlex_url": "",
            "url": "https://example.org/amendments/house-rules-amendment-1/",
            "amends": ["toy/garden-rules", "toy/house-rules"],
        },
        {
            "key": "house-rules-amendment-2",
            "number": "Rule change 2",
            "title": "",
            "label": "",
            "eurlex_url": "",
            "url": "https://example.org/amendments/house-rules-amendment-2/",
            "amends": ["toy/house-rules"],
        },
        {
            "key": "house-rules-amendment-3",
            "number": "",
            "title": "",
            "label": "",
            "eurlex_url": "",
            "url": "",
            "amends": [],
        },
    ],
}


def site_with_amending(target: Path, text: str) -> Path:
    """A site `api/v1/` directory under `target`: the fixture catalogue and `amending.json`."""
    target.mkdir(parents=True)
    shutil.copy(CATALOGUE, target / "catalogue.json")
    (target / AMENDING_FILE).write_text(text, encoding="utf-8")
    return target / "catalogue.json"


@pytest.fixture
def record(tmp_path: Path) -> Record:
    return Record(CHANGELOGS, site_with_amending(tmp_path / "v1", json.dumps(DOCUMENT)))


def test_the_list_reads_whole_and_names_each_act_by_its_best_name(record: Record) -> None:
    read = record.amending()
    assert isinstance(read, AmendingFile), read
    assert read.model_dump(mode="json") == DOCUMENT
    assert read.disclaimer == DISCLAIMER
    assert [act.short for act in read.acts] == [
        "June rule change",
        "Rule change 2",
        "house-rules-amendment-3",
    ]


def test_unknown_keys_are_ignored(tmp_path: Path) -> None:
    widened = {**DOCUMENT, "later": 1, "acts": [{**DOCUMENT["acts"][0], "later": 2}]}
    read = Record(CHANGELOGS, site_with_amending(tmp_path / "v1", json.dumps(widened))).amending()
    assert isinstance(read, AmendingFile), read
    assert [act.key for act in read.acts] == ["house-rules-amendment-1"]


def test_without_a_catalogue_nothing_is_read_and_the_reason_says_why() -> None:
    read = Record(CHANGELOGS, None).amending()
    assert isinstance(read, Unavailable)
    assert read.reason.startswith("the amending-act names are unavailable: ")
    assert "given no site catalogue" in read.reason


def test_a_missing_file_is_unavailable_with_its_sentence(tmp_path: Path) -> None:
    target = tmp_path / "v1"
    target.mkdir()
    shutil.copy(CATALOGUE, target / "catalogue.json")
    read = Record(CHANGELOGS, target / "catalogue.json").amending()
    assert isinstance(read, Unavailable)
    assert read.reason == (
        "the amending-act names are unavailable: amending.json could not be read beside the "
        "site catalogue"
    )


def test_a_file_that_does_not_parse_is_unavailable_with_its_sentence(tmp_path: Path) -> None:
    read = Record(CHANGELOGS, site_with_amending(tmp_path / "v1", "[]")).amending()
    assert isinstance(read, Unavailable)
    assert read.reason == (
        "the amending-act names are unavailable: amending.json is not a list this server can read"
    )


def test_the_path_guard_still_refuses_a_climb(record: Record) -> None:
    refused = record.substance("cas", "../../catalogue")
    assert isinstance(refused, Unavailable)
    assert refused.reason.startswith("refused the path")
