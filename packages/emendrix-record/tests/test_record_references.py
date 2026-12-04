"""A typed reference reads to a canonical location by string rules alone: an act by any of its
names, a provision in the forms `parse_location` reads plus `Art`, any case and canonical codes,
and a point below a paragraph is left unread rather than guessed."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from emendrix_record.references import (
    act_names,
    read_location,
    read_reference,
    split_act,
    unit_of,
    unread_sentence,
)


@dataclass(frozen=True)
class Act:
    key: str
    label: str
    aliases: tuple[str, ...] = ()


ACTS = (
    Act("32017R0745", "MDR", ("Medical Devices Regulation",)),
    Act("house-rules", "House rules"),
    Act("house", "House"),
)


def names(act: Act) -> tuple[str, ...]:
    return act_names(act.label, act.key, act.aliases)


def reads(query: str) -> tuple[str, str, str] | None:
    split = split_act(query, ACTS, names)
    if split is None:
        return None
    act, rest = split
    reference = read_reference(rest)
    return None if reference is None else (act.key, *reference)


def test_act_names_are_folded_and_skip_empty_ones() -> None:
    assert act_names("MDR", "32017R0745", ("", "Medical Devices")) == (
        "mdr",
        "32017r0745",
        "medical devices",
    )


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("MDR 10(9)", ("32017R0745", "AR 10 PA 9", "")),
        ("mdr 10(9)(a)", ("32017R0745", "AR 10 PA 9", "(a)")),
        ("House rules Article 2", ("house-rules", "AR 2", "")),
        ("Annex IV 32017R0745", ("32017R0745", "AN IV", "")),
        ("Article 5 Medical Devices Regulation", ("32017R0745", "AR 5", "")),
    ],
)
def test_an_act_and_a_reference_read_to_a_location(
    query: str, expected: tuple[str, str, str]
) -> None:
    assert reads(query) == expected


def test_the_longest_opening_name_wins() -> None:
    split = split_act("House rules Article 2", ACTS, names)
    assert split is not None
    assert split[0].key == "house-rules"


def test_an_opening_name_wins_over_a_closing_one() -> None:
    split = split_act("House Article 2 MDR", ACTS, names)
    assert split == (ACTS[2], "Article 2 MDR")


def test_a_name_matches_only_at_a_space_boundary() -> None:
    assert split_act("MDRX 10", ACTS, names) is None
    assert split_act("MDR", ACTS, names) == (ACTS[0], "")


def test_anything_but_a_trailing_group_is_not_dropped() -> None:
    assert reads("MDR Article 6 bis") is None
    assert reads("MDR fees") is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Article 10", ("AR 10", "")),
        ("art. 10(2)", ("AR 10 PA 2", "")),
        ("Art 10(2)", ("AR 10 PA 2", "")),
        ("ARTICLE  10a", ("AR 10a", "")),
        ("AR 10 PA 2", ("AR 10 PA 2", "")),
        ("AR 5 PA 1 ALN 1 PTA (bb)", ("AR 5 PA 1 ALN 1 PTA (bb)", "")),
        ("AN IV", ("AN IV", "")),
        ("Annex 4", ("AN IV", "")),
        ("annex iv", ("AN IV", "")),
        ("10(9)(a)", ("AR 10 PA 9", "(a)")),
        ("Article 10(9)(a)(ii)", ("AR 10 PA 9", "(a)(ii)")),
    ],
)
def test_read_location_reads_a_bare_reference(text: str, expected: tuple[str, str]) -> None:
    assert read_location(text) == expected


@pytest.mark.parametrize(
    "text",
    ["Article 6 bis", "§ 4", "Recital 12", "", "AR 10(2)", "AR 10 XYZ 2", "AR", "Annex 40"],
)
def test_read_location_guesses_nothing_else(text: str) -> None:
    assert read_location(text) is None


def test_unit_of_is_the_first_role_and_value() -> None:
    assert unit_of("AR 10 PA 2 PTA (b)") == "AR 10"
    assert unit_of("AN IV") == "AN IV"


def test_the_unread_sentence_names_what_was_left_and_why() -> None:
    assert unread_sentence("Art. 10(9)", "MDR", "(a)") == (
        "Read as Art. 10(9) of MDR; “(a)” was not read, because a point below a paragraph is "
        "written two ways in the record and is not guessed."
    )
