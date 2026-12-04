"""Reading an act and a provision as a caller wrote them, over the record package's toy fixture.

The fixture's catalogue names two acts, `toy/house-rules` ("House Rules of Flat 3B", alias
"house rules") and `toy/garden-rules`; a copy with a third act sharing a label makes a name
ambiguous.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from emendrix_mcp.resolving import pass_on, read_citation, resolve_act, resolve_location
from emendrix_record.record import Record

FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"
CHANGELOGS = FIXTURES / "changelogs"
CATALOGUE = FIXTURES / "catalogue.json"


@pytest.fixture
def record() -> Record:
    return Record(CHANGELOGS, CATALOGUE)


@pytest.mark.parametrize(
    ("asked", "how"),
    [
        ("house-rules", None),
        ("toy/house-rules", None),
        ("House Rules of Flat 3B", "label"),
        ("  house   RULES of flat 3b ", "label"),
        ("house rules", "alias"),
        ("HOUSE-RULES", "key"),
        ("TOY/House-Rules", "key"),
    ],
)
def test_an_act_is_read_by_any_of_its_names_in_any_case(
    record: Record, asked: str, how: str | None
) -> None:
    read = resolve_act(record, asked)
    assert (read.corpus, read.key, read.name, read.unavailable) == (
        "toy",
        "house-rules",
        "toy/house-rules",
        (),
    )
    expected = None if how is None else f"act {asked!r} read as toy/house-rules, by its {how}"
    assert read.resolved_from == expected


def test_a_name_is_matched_exactly_never_as_a_part(record: Record) -> None:
    read = resolve_act(record, "house")
    assert read.key is None
    (said,) = read.unavailable
    assert said.startswith("the record holds no act 'house'; ")
    assert said.index("House Rules of Flat 3B") < said.index("Garden Rules of Flat 3B")


def test_an_unknown_act_lists_at_most_five_candidates(record: Record) -> None:
    (said,) = resolve_act(record, "zzz").unavailable
    assert "a string rule" in said
    assert "(toy/garden-rules)" in said and "(toy/house-rules)" in said


def _shared_label(tmp_path: Path) -> Record:
    catalogue: Any = json.loads(CATALOGUE.read_text(encoding="utf-8"))
    catalogue["acts"][1]["aliases"].append("Rules 2017/745")
    twin = {
        **catalogue["acts"][1],
        "key": "flat-rules",
        "aliases": ["house rules", "rules 2017/745"],
    }
    catalogue["acts"].append(twin)
    path = tmp_path / "catalogue.json"
    path.write_text(json.dumps(catalogue), encoding="utf-8")
    return Record(CHANGELOGS, path)


def test_a_name_two_acts_share_lists_both(tmp_path: Path) -> None:
    read = resolve_act(_shared_label(tmp_path), "house rules")
    assert read.key is None
    (said,) = read.unavailable
    assert "names more than one act" in said
    assert "toy/flat-rules" in said and "toy/house-rules" in said
    shared = pass_on(_shared_label(tmp_path), "rules 2017/745")
    assert shared.key is None and "names more than one act" in shared.unavailable[0]


def test_pass_on_hands_an_unplaced_corpus_key_to_the_reader_that_answers(record: Record) -> None:
    passed = pass_on(record, "toy/alpha")
    assert (passed.name, passed.unavailable) == ("toy/alpha", ())
    assert pass_on(record, "alpha").unavailable
    assert pass_on(Record(CHANGELOGS / "missing", None), "alpha").unavailable == ()


@pytest.mark.parametrize(
    ("asked", "location", "unit", "unread"),
    [
        ("Article 10", "AR 10", "AR 10", ""),
        ("Art. 10(2)", "AR 10 PA 2", "AR 10", ""),
        ("Annex 4", "AN IV", "AN IV", ""),
        ("10(9)(a)", "AR 10 PA 9", "AR 10", "(a)"),
        ("article 10a", "AR 10a", "AR 10a", ""),
    ],
)
def test_a_provision_is_read_and_the_reading_said(
    asked: str, location: str, unit: str, unread: str
) -> None:
    read = resolve_location(asked)
    assert (read.location, read.unit, read.unread, read.unavailable) == (location, unit, unread, ())
    assert read.resolved_from is not None
    assert read.resolved_from.startswith(f"{asked!r} read as {location}")
    assert (f"“{unread}” was not read" in read.resolved_from) == bool(unread)


@pytest.mark.parametrize("asked", ["AR 10 PA 2", "AN I SLOT 2", "AR 999"])
def test_a_canonical_location_is_kept_with_no_note(asked: str) -> None:
    read = resolve_location(asked)
    assert (read.location, read.resolved_from, read.unavailable) == (asked, None, ())


@pytest.mark.parametrize("asked", ["Article 6 bis", "Recital 12", "AR 10(2)", ""])
def test_what_the_grammar_does_not_read_is_unavailable(asked: str) -> None:
    read = resolve_location(asked)
    assert read.location is None and read.unit is None
    (said,) = read.unavailable
    assert "not a provision reference" in said and "`Article 50(7)`" in said


@pytest.mark.parametrize(
    ("asked", "location", "unread", "status", "part", "how"),
    [
        ("Art. 10(9)(a) house rules", "AR 10 PA 9", "(a)", "prefix", "house rules", "alias"),
        (
            "Article 2 of the House Rules of Flat 3B",
            "AR 2",
            "",
            "exact",
            "House Rules of Flat 3B",
            "label",
        ),
        ("toy/house-rules AR 2", "AR 2", "", "exact", "toy/house-rules", None),
        ("house-rules", None, "", "act_only", "house-rules", None),
    ],
)
def test_a_citation_reads_its_act_by_any_name_and_its_provision_by_the_grammar(
    record: Record,
    asked: str,
    location: str | None,
    unread: str,
    status: str,
    part: str,
    how: str | None,
) -> None:
    read = read_citation(record, asked)
    assert (read.location, read.unread, read.status) == (location, unread, status)
    assert read.act is not None
    assert (read.act.corpus, read.act.key, read.act.unavailable) == ("toy", "house-rules", ())
    assert read.act.asked == part
    expected = (
        None if how is None else f"act {read.act.asked!r} read as toy/house-rules, by its {how}"
    )
    assert read.act.resolved_from == expected


def test_a_citation_without_a_known_act_keeps_the_provision_and_names_no_act(
    record: Record,
) -> None:
    read = read_citation(record, "Art. 10(9)(a) MDR")
    assert read.act is None
    assert read.status == "not_a_reference"
    located = read_citation(record, "Article 10(9)(a)")
    assert (located.act, located.location, located.unread, located.status) == (
        None,
        "AR 10 PA 9",
        "(a)",
        "location_only",
    )
