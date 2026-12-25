"""The outline against real packages: which articles a division or a range covers."""

from __future__ import annotations

from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import Final

import pytest

from deletions_pins import DELETIONS_DIR
from emendrix.core import ProvisionLocation, VersionId
from emendrix.eu.formex import (
    ActOutline,
    DivisionKind,
    DivisionStep,
    OutlineUnit,
    between,
    division_number,
    members_of,
    outline_of,
    parse_act,
)
from emendrix.eu.identifiers import Celex, act_id
from emendrix.eu.packages import FormexMember, FormexPackage
from eu_pins import FIXTURE_DIR
from places_pins import (
    CABLEWAYS,
    CABLEWAYS_2026,
    CRR,
    CRR_2020,
    CRR_2021_JUNE,
    CRR_2026,
    CRR_2027,
    PLACES_DIR,
    places_client,
)

PACKAGES: Final = sorted(
    path
    for directory in (FIXTURE_DIR, PLACES_DIR, DELETIONS_DIR)
    for path in directory.glob("*.fmx4.zip")
)

WORDS: Final = (
    *("ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX"),
    *("SEVEN", "EIGHT", "NINE", "TEN", "ELEVEN", "TWELVE"),
)
NUMERALS: Final = (
    *("I", "II", "III", "IV", "V", "VI", "VII", "VIII"),
    *("IX", "X", "XI", "XII", "XIII", "XIV", "XV"),
)

PART, TITLE, CHAPTER, SECTION = (
    DivisionKind.PART,
    DivisionKind.TITLE,
    DivisionKind.CHAPTER,
    DivisionKind.SECTION,
)


@cache
def _outline(celex: str, version: str) -> ActOutline:
    package = places_client().fetch_formex(Celex.parse(celex), VersionId(version))
    assert isinstance(package, FormexPackage)
    return outline_of(package)


def _package(path: Path) -> FormexPackage:
    """A committed package read off disk, under an act whose tables nobody profiles."""
    act = Celex.parse("32024R1689")
    return FormexPackage.from_zip(
        path.read_bytes(),
        act=act_id(act),
        requested_version=act.version,
        served_version=act.version,
        language="ENG",
        source_url="",
        fetched_at=datetime(2026, 12, 24, tzinfo=UTC),
    )


def _package_of(xml: str) -> FormexPackage:
    """One document as a package of its own."""
    act = Celex.parse("32024R1689")
    return FormexPackage(
        act=act_id(act),
        requested_version=act.version,
        served_version=act.version,
        language="ENG",
        source_url="",
        fetched_at=datetime(2026, 12, 25, tzinfo=UTC),
        members=(FormexMember(name="act.xml", data=xml.encode()),),
    )


def _path(*steps: tuple[DivisionKind, str]) -> tuple[DivisionStep, ...]:
    return tuple(DivisionStep(kind=kind, number=number) for kind, number in steps)


def _at(raw: str) -> ProvisionLocation:
    return ProvisionLocation.parse(raw)


def _names(units: tuple[ProvisionLocation, ...] | None) -> list[str] | None:
    return None if units is None else [unit.canonical for unit in units]


@pytest.mark.parametrize("path", PACKAGES, ids=lambda path: path.name)
def test_the_outline_holds_the_units_of_the_tree_in_order(path: Path) -> None:
    package = _package(path)
    units = tuple(item.unit for item in outline_of(package).units)
    assert units == parse_act(package).tree.unit_locations()


def test_every_heading_that_cannot_be_read_is_named() -> None:
    unread = {
        path.name: outline.unread_headings
        for path in PACKAGES
        if (outline := outline_of(_package(path))).unread_headings
    }
    assert len(unread) == 2, "the two CRR consolidations and nothing else"
    assert set(unread.values()) == {(("Sub-Section - 1", 1),)}
    assert _outline(CRR, CRR_2026).unread_headings == (("Sub-Section - 1", 1),)
    assert _outline(CRR, CRR_2027).unread_headings == (("Sub-Section - 1", 1),)


@pytest.mark.parametrize(
    ("raw", "number"),
    [
        *((word, str(value)) for value, word in enumerate(WORDS, 1)),
        *((numeral, str(value)) for value, numeral in enumerate(NUMERALS, 1)),
        *((str(number), str(number)) for number in range(1, 12)),
        *(("1a", "1a"), ("1b", "1b"), ("3a", "3a"), ("5a", "5a")),
        *(("IIA", "2a"), ("IVa", "4a"), ("Va", "5a"), ("VA", "5a"), ("VIa", "6a")),
        ("SEVEN A", "7a"),
    ],
)
def test_every_way_a_division_is_numbered_reads_to_one_form(raw: str, number: str) -> None:
    assert division_number(raw) == number


@pytest.mark.parametrize("raw", ["", "- 1", "A", "C", "THIRTEEN", "0", "5 to 7", "7 A", "V\u0399"])
def test_a_number_in_any_other_form_is_not_read(raw: str) -> None:
    """`V` and a Greek iota is how one act prints a Roman six."""
    assert division_number(raw) is None


def test_a_title_closed_too_early_keeps_its_later_chapters() -> None:
    """The source closes Part Six Title IV after Chapter 2 and prints Chapters 3 to 7 beside it."""
    outline = _outline(CRR, CRR_2021_JUNE)
    assert outline.rejoined_chapters == 5
    title = _names(members_of(outline, _path((PART, "6"), (TITLE, "4"))))
    assert title is not None
    assert (title[0], title[-1], len(title)) == ("AR 428a", "AR 428az", 52)
    assert _outline(CRR, CRR_2020).rejoined_chapters == 0
    assert _outline(CRR, CRR_2027).rejoined_chapters == 0


def _chapters_beside_a_title(inside: str, beside: str) -> ActOutline:
    def division(heading: str, body: str) -> str:
        return f"<DIVISION><TITLE><TI><P>{heading}</P></TI></TITLE>{body}</DIVISION>"

    held = division("TITLE I", division(inside, '<ARTICLE IDENTIFIER="001"/>'))
    part = division("PART ONE", held + division(beside, '<ARTICLE IDENTIFIER="002"/>'))
    xml = f"<ACT><ENACTING.TERMS>{part}</ENACTING.TERMS></ACT>"
    return outline_of(_package_of(xml))


@pytest.mark.parametrize(
    ("inside", "beside", "joined"),
    [
        ("CHAPTER 2", "CHAPTER 3", True),
        ("CHAPTER 2a", "CHAPTER 3", True),
        ("CHAPTER 2", "CHAPTER 1", False),
        ("CHAPTER 2", "CHAPTER 4", False),
        ("CHAPTER 2", "TITLE II", False),
        ("SECTION 2", "CHAPTER 3", False),
    ],
)
def test_only_the_next_chapter_is_put_back(inside: str, beside: str, joined: bool) -> None:
    outline = _chapters_beside_a_title(inside, beside)
    assert outline.rejoined_chapters == int(joined)
    assert (_path((TITLE, "1"))[0] in outline.units[1].path) is joined


def test_an_inserted_chapter_holds_its_articles() -> None:
    chapter = members_of(_outline(CABLEWAYS, CABLEWAYS_2026), _path((CHAPTER, "5a")))
    assert chapter is not None
    assert len(chapter) == 5


def test_a_range_is_read_from_the_version_that_holds_both_ends() -> None:
    first, last = _at("AR 495i"), _at("AR 495v")
    members = _names(between(_outline(CRR, CRR_2027), first, last))
    assert members is not None
    assert len(members) == 14
    assert (members[0], members[-1]) == ("AR 495i", "AR 495v")
    assert between(_outline(CRR, CRR_2026), first, last) is None


def test_a_range_needs_one_kind_in_order() -> None:
    outline = _outline(CRR, CRR_2027)
    assert _names(between(outline, _at("AR 1"), _at("AR 1"))) == ["AR 1"]
    assert between(outline, _at("AR 3"), _at("AR 1")) is None
    assert between(outline, _at("AR 1"), _at("AN I")) is None


def test_part_seven_and_part_seven_a_are_two_divisions() -> None:
    outline = _outline(CRR, CRR_2027)
    seven = members_of(outline, _path((PART, "7")))
    seven_a = members_of(outline, _path((PART, "7a")))
    assert seven and seven_a
    assert not set(seven) & set(seven_a)


def test_a_section_number_many_chapters_use_names_no_division() -> None:
    outline = _outline(CRR, CRR_2027)
    assert members_of(outline, _path((SECTION, "1"))) is None
    assert members_of(outline, _path((PART, "99"))) is None
    assert members_of(outline, ()) is None


def test_enclosing_divisions_tell_one_chapter_from_its_namesakes() -> None:
    outline = _outline(CRR, CRR_2027)
    assert members_of(outline, _path((CHAPTER, "5"))) is None
    found = members_of(outline, _path((PART, "3"), (TITLE, "2"), (CHAPTER, "5")))
    assert found is not None
    assert _at("AR 362") not in found, "Article 362 is in Chapter 5 of Title IV"
    assert members_of(outline, _path((TITLE, "2"), (PART, "3"), (CHAPTER, "5"))) is None


def test_a_unit_printed_twice_is_a_member_once() -> None:
    step = _path((TITLE, "1"))
    outline = ActOutline(
        units=tuple(OutlineUnit(unit=_at(unit), path=step) for unit in ("AR 1", "AR 1", "AR 2"))
    )
    assert _names(members_of(outline, step)) == ["AR 1", "AR 2"]
    assert _names(between(outline, _at("AR 1"), _at("AR 2"))) == ["AR 1", "AR 2"]


def test_two_divisions_with_one_path_name_no_division() -> None:
    one, two = _path((TITLE, "1")), _path((TITLE, "2"))
    outline = ActOutline(
        units=(
            OutlineUnit(unit=_at("AR 1"), path=one),
            OutlineUnit(unit=_at("AR 2"), path=two),
            OutlineUnit(unit=_at("AR 3"), path=one),
        )
    )
    assert members_of(outline, one) is None
    assert _names(members_of(outline, two)) == ["AR 2"]


def test_nothing_resolves_through_a_heading_that_could_not_be_read() -> None:
    (chapter,) = _path((CHAPTER, "1"))
    outline = ActOutline(
        units=(
            OutlineUnit(unit=_at("AR 1"), path=(None, chapter)),
            OutlineUnit(unit=_at("AR 2"), path=(*_path((PART, "1")), chapter)),
        )
    )
    assert members_of(outline, (chapter,)) is None
    assert members_of(ActOutline(units=outline.units[:1]), (chapter,)) is None
    assert _names(members_of(outline, _path((PART, "1"), (CHAPTER, "1")))) == ["AR 2"]
