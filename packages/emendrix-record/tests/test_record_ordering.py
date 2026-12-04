"""Document order: enumerators as a table of contents counts them, and whole locations, articles
first, each location directly before its own children."""

from __future__ import annotations

import pytest

from emendrix_record.ordering import location_key, natural_key, roman_value


def ordered(locations: list[str]) -> list[str]:
    return sorted(reversed(locations), key=location_key)


@pytest.mark.parametrize(
    "expected",
    [
        ["AR 1", "AR 2", "AR 10", "AR 10a", "AR 10b", "AR 11", "AR 111"],
        ["AN I", "AN II", "AN IV", "AN X", "AN XIV"],
        ["AR 10", "AR 10 PA 1", "AR 10 PA 2", "AR 10a"],
        ["AR 5 PA 1 PTA (b)", "AR 5 PA 1 PTA (ba)", "AR 5 PA 1 PTA (c)"],
        ["AR 2", "AR 99", "AN I", "AN II"],
    ],
)
def test_locations_sort_in_document_order(expected: list[str]) -> None:
    assert ordered(expected) == expected


def test_every_article_comes_before_every_annex() -> None:
    mixed = ["AN I", "AR 200", "AN XIV", "AR 1", "AN II PRT A", "AR 10a PA 2"]
    found = ordered(mixed)
    assert [location.split()[0] for location in found] == ["AR"] * 3 + ["AN"] * 3


def test_an_unknown_top_level_role_sorts_after_articles_and_annexes_by_name() -> None:
    assert ordered(["CONSID 2", "AN I", "APP 1", "AR 1"]) == ["AR 1", "AN I", "APP 1", "CONSID 2"]


def test_the_single_letter_rule_reads_x_as_ten_and_c_as_text() -> None:
    assert roman_value("X") == 10
    assert roman_value("C") is None
    assert natural_key("C") == ((1, 0, "C"),)
    assert ordered(["AN IX", "AN X", "AN XI"]) == ["AN IX", "AN X", "AN XI"]
    assert ordered(["AN VI PRT B", "AN VI PRT C", "AN VI PRT D"]) == [
        "AN VI PRT B",
        "AN VI PRT C",
        "AN VI PRT D",
    ]


def test_natural_key_is_the_pipelines_rule() -> None:
    assert natural_key("") == ()
    assert natural_key("4a") == ((0, 4, ""), (1, 0, "a"))
    assert natural_key("XIV") == ((0, 14, ""),)
    assert natural_key("8.6.2") < natural_key("8.10")


def test_sorting_is_stable_for_equal_keys() -> None:
    pairs = [("AR 5 PA 1", "second"), ("AR 2", "only"), ("AR 5 PA 1", "first")]
    assert sorted(pairs, key=lambda pair: location_key(pair[0])) == [pairs[1], pairs[0], pairs[2]]
    pairs = [("AR 5 PA 1", "b"), ("AR 5 PA 1", "a")]
    assert sorted(pairs, key=lambda pair: location_key(pair[0])) == pairs
