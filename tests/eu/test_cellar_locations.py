"""CELLAR location codes read as the units the markup names, and containers kept apart."""

from __future__ import annotations

import pytest

from emendrix.eu.cellar_locations import (
    ROMAN_LIMIT,
    ContainerKey,
    ContainerKind,
    RangeKey,
    UnconvertedAnnex,
    gap_note,
    lettered_article,
    roman,
    unit_code,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("AN 4", "AN IV"),
        ("AN 5", "AN V"),
        ("AN 17", "AN XVII"),
        ("AN 4 PO 2", "AN IV PO 2"),
        ("AR 3.1", "AR 3"),
        ("AR 3.20", "AR 3"),
        ("AR 10a.2", "AR 10a"),
        ("AR 3.1 PA 2 PTA (b)", "AR 3 PA 2 PTA (b)"),
        ("{AN|http://publications.europa.eu/resource/authority/fd_370/AN} 11", "AN XI"),
        ("CHA 1 AR 5", "AR 5"),
        ("CHA III AR 15", "AR 15"),
        ("CHA III AR 3.1 PA 2", "AR 3 PA 2"),
        ("PRT 7 AR 430b", "AR 430b"),
        ("PRT 8 TIS I AR 432 P 1", "AR 432 PA 1"),
        ("PRT 3 TIS II CHA 6 SECTION 3 A 277 P 5", "AR 277 PA 5"),
    ],
)
def test_a_notation_is_rewritten_to_the_markups_spelling(raw: str, expected: str) -> None:
    assert unit_code(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "AN IV",
        "AN I PO 1.3.1 PA 2",
        "AN I.7",
        "AR 5 PA 1 ALN 1 PTA (bb)",
        "AR 77 TIT",
        "AR 4a",
        "AR 3 .20 PO B)",
        "APP 1",
        "AN I SECTION A 1",
        "AN II PO 1658-1680",
        "AR 22 BI",
    ],
)
def test_a_code_already_in_the_markups_spelling_is_left_as_written(raw: str) -> None:
    assert unit_code(raw) == raw


@pytest.mark.parametrize("raw", ["AN 4 PO 2", "PRT 8 TIS I AR 432 P 1", "CHA III AR 3.1 PA 2"])
def test_the_mapping_is_idempotent_on_what_it_rewrote(raw: str) -> None:
    once = unit_code(raw)
    assert isinstance(once, str)
    assert unit_code(once) == once


@pytest.mark.parametrize(
    ("raw", "kind"),
    [
        ("PRT 2", ContainerKind.PART),
        ("CHA III", ContainerKind.CHAPTER),
        ("TIT XI", ContainerKind.TITLE),
        ("TIS IV", ContainerKind.SUBTITLE),
        ("SCT 2", ContainerKind.SECTION),
        ("SECTION 3", ContainerKind.SECTION_LONG),
        ("P 2", ContainerKind.P),
        ("CONSID 61", ContainerKind.RECITAL),
        ("AN", ContainerKind.UNNUMBERED_ANNEX),
        ("AN PO 3", ContainerKind.UNNUMBERED_ANNEX),
        ("TIT", ContainerKind.TITLE),
        ("CHA III TIT", ContainerKind.CHAPTER),
        ("PRT 7 A", ContainerKind.PART),
        ("PRT 1 SECTION A 1", ContainerKind.PART),
        ("CONSID 5", ContainerKind.RECITAL),
        ("SCT 1", ContainerKind.SECTION),
    ],
)
def test_a_container_or_recital_is_a_counted_gap_not_a_unit(raw: str, kind: ContainerKind) -> None:
    assert unit_code(raw) == ContainerKey(kind=kind, raw=raw)


def test_a_range_of_articles_is_a_counted_gap_not_a_unit() -> None:
    span = RangeKey(first="495i", last="495v", raw="AR 495i-495v")
    assert unit_code("AR 495i-495v") == span
    assert gap_note(None, (span,)) == (
        "1 annotations named a range of articles this reader could not resolve"
    )


@pytest.mark.parametrize(
    ("location", "expected"),
    [
        ("AR 22 BI TIT", "AR 22a TIT"),
        ("AR 20 BI TXT", "AR 20a TXT"),
        ("AR 6 TR", "AR 6b"),
        ("AR 8 QT", "AR 8c"),
        ("AR 8 QQ", "AR 8d"),
        ("AR 36 SX", "AR 36e"),
        ("AR 63 FR", None),
        ("AR 325ak TAB 6", None),
        ("AR 4 PT 2", None),
        ("AR 22a", None),
        ("AR 36 BI.2 L1 PO A)", None),
        ("TIT III BI", None),
    ],
)
def test_a_latin_suffix_is_offered_as_a_letter(location: str, expected: str | None) -> None:
    assert lettered_article(location) == expected


def test_an_arabic_annex_beyond_the_converter_is_refused_not_guessed() -> None:
    assert unit_code(f"AN {ROMAN_LIMIT}") == "AN L"
    assert unit_code(f"AN {ROMAN_LIMIT + 1}") == UnconvertedAnnex(raw=f"AN {ROMAN_LIMIT + 1}")
    assert unit_code("AN 0") == UnconvertedAnnex(raw="AN 0")


def test_the_roman_converter_over_its_whole_range() -> None:
    assert [roman(n) for n in (1, 4, 9, 14, 19, 40, 44, 49, 50)] == [
        "I",
        "IV",
        "IX",
        "XIV",
        "XIX",
        "XL",
        "XLIV",
        "XLIX",
        "L",
    ]
    assert roman(0) is None
    assert roman(ROMAN_LIMIT + 1) is None
    assert len({roman(n) for n in range(1, ROMAN_LIMIT + 1)}) == ROMAN_LIMIT


def test_an_empty_code_is_returned_empty_for_the_caller_to_count() -> None:
    assert unit_code("   ") == ""


def test_the_note_names_the_gaps_and_is_untouched_without_them() -> None:
    note = "3 annotations in (2008-10-12, 2009-01-20]"
    assert gap_note(note, (None, None)) == note
    assert gap_note(None, ()) is None
    chapter = ContainerKey(kind=ContainerKind.CHAPTER, raw="CHA III")
    assert gap_note(note, (None, chapter, chapter)) == (
        f"{note}; 2 annotations named a part, chapter, title or recital "
        "and are not counted as units"
    )
    assert gap_note(None, (UnconvertedAnnex(raw="AN 51"),)) == (
        "1 annotations named an annex by a number not converted"
    )
