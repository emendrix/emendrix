"""Which provisions a clause orders changed, read off pinned amending acts.

A provision the reading leaves out looks like dissent from the other two signals, and one it adds
looks like a confirmation nobody gave. The controls are clauses this reading must not touch.
"""

from __future__ import annotations

import pytest

from emendrix.core import ChangeType, ProvisionLocation
from emendrix.eu.cellar import CellarClient
from emendrix.eu.instructions import InstructionParse, InstructionRecord, parse_instructions
from emendrix.eu.instructions.targets import read_targets, target_words
from eu_pins import DIGITAL_OMNIBUS, package
from instruction_pins import (
    CRR_AMENDER_2021,
    EIDAS_AMENDER,
    MARKETS_AMENDER,
    SRM_AMENDER,
    instructions_client,
)
from places_pins import PLANT_HEALTH_AMENDER, RATING_AGENCIES_AMENDER, places_client


def read(client: CellarClient, celex: str) -> InstructionParse:
    return parse_instructions(package(client, celex, celex))


def at(parse: InstructionParse, source: str) -> list[InstructionRecord]:
    found = [record for record in parse.records if record.source_ref == source]
    assert found, source
    return found


def located(records: list[InstructionRecord]) -> list[str]:
    return [record.location.canonical for record in records]


# --------------------------------------------------------------------------- lists


def test_a_list_of_articles_gives_a_record_for_each() -> None:
    """`32011R0513`: "Articles 28 and 29 are deleted", and point 13 replaces three."""
    parse = read(places_client(), RATING_AGENCIES_AMENDER)
    deleted = at(parse, "AR 001 (12)")
    assert located(deleted) == ["AR 28", "AR 29"]
    assert {record.change_type for record in deleted} == {ChangeType.DELETED}
    replaced = at(parse, "AR 001 (13)")
    assert located(replaced) == ["AR 30", "AR 31", "AR 32"]
    assert {record.change_type for record in replaced} == {ChangeType.MODIFIED}


def test_a_list_of_annexes_gives_a_record_for_each() -> None:
    """`32021R2117`: "Annexes XI, XII and XIII are deleted."."""
    records = at(read(instructions_client(), MARKETS_AMENDER), "AR 001 (78)")
    assert located(records) == ["AN XI", "AN XII", "AN XIII"]


def test_a_list_that_repeats_the_word_article_is_read_to_its_end() -> None:
    """`32017R0625`: "Articles 14, 15, 16 and 21, Article 22(2), and Articles 23, 24 and 26".

    The paragraph is Article 22's own and belongs to no other member.
    """
    records = at(read(places_client(), PLANT_HEALTH_AMENDER), "AR 154(1) (2)")
    assert located(records) == [
        *("AR 14", "AR 15", "AR 16", "AR 21"),
        *("AR 22 PA 2", "AR 23", "AR 24", "AR 26"),
    ]


@pytest.mark.parametrize(
    ("clause", "expected"),
    [
        # `32017R0625` Article 155(1): "Article 28(1) and (2)" is a form the list does not read.
        ("Articles 26 and 27, Article 28(1) and (2) and Article 30 of Regulation", ["AR 26 PA 1"]),
        # `32017R0625` Article 153, point 1.
        ("Articles 19 and 21 are deleted;", ["AR 19", "AR 21"]),
        # `32021R0850` Article 1. The regulation's own number is no member of the list.
        (
            "Annexes II, III, IV and VI to Regulation (EC) No 1223/2009 are amended",
            ["AN II", "AN III", "AN IV", "AN VI"],
        ),
    ],
)
def test_a_list_is_read_whole_or_by_its_first_member(clause: str, expected: list[str]) -> None:
    assert [target.location.canonical for target in read_targets(clause, None)] == expected


# ------------------------------------------------------------------------- numbers


def test_an_article_number_keeps_all_its_letters() -> None:
    """`32021R0424`: "in Article 325ae, …" is not about Article 325a."""
    parse = read(instructions_client(), CRR_AMENDER_2021)
    assert located(at(parse, "AR 001 (6)")) == ["AR 325ae PA 1"]
    assert located(at(parse, "AR 001 (13)")) == ["AR 325ar", "AR 325as"]
    assert "AR 325a" not in {record.unit.canonical for record in parse.records}


# ------------------------------------------------------------------- the target words


def test_a_provision_inside_the_replaced_words_is_not_the_target() -> None:
    """`32019R0877` point 4(c)(i) replaces "the words Article 12" inside Article 10."""
    (record,) = at(read(instructions_client(), SRM_AMENDER), "AR 001 (4) (c) (i)")
    assert record.location.canonical == "AR 10 PA 11 PTA (i)"


@pytest.mark.parametrize(
    ("clause", "words"),
    [
        # `32019R0877` Article 1, point 4(c)(i).
        (
            "in points (i) and (j), the words Article 12 are replaced by the words",
            "in points (i) and (j), ",
        ),
        # `32011R0513` Article 1, point 12.
        ("Articles 28 and 29 are deleted;", "Articles 28 and 29 "),
        # `32019R2099` Article 1, point 11: neither a quotation nor a cut verb.
        ("the following Articles are inserted:", "the following Articles are inserted:"),
    ],
)
def test_the_target_words_stop_at_the_quotation_or_the_verb(clause: str, words: str) -> None:
    assert target_words(clause) == words


# ---------------------------------------------------------------- quoted paragraphs


def test_a_quoted_paragraph_belongs_to_the_article_its_instruction_names() -> None:
    """`32024R1183` point 24 amends Article 26 and marks the paragraph it quotes as 24's."""
    records = at(read(instructions_client(), EIDAS_AMENDER), "AR 001 (24) (b)")
    assert located(records) == ["AR 26 PA 2"]
    assert records[0].from_quotation


# ------------------------------------------------------------------------ controls


def test_control_the_flagship_amender_names_no_list(client: CellarClient) -> None:
    """`32026R1744` reads as it did: every clause that is not a quotation gives one record."""
    parse = read(client, DIGITAL_OMNIBUS)
    assert parse.matched == 95
    assert parse.unread == ()
    named = [record.source_ref for record in parse.records if not record.from_quotation]
    assert len(named) == len(set(named))
    assert all(record.through is None for record in parse.records)


def test_control_a_range_is_still_one_record_with_its_last_unit() -> None:
    """`32011R0513`: "Articles 15 to 21 are replaced by the following:"."""
    (record,) = at(read(places_client(), RATING_AGENCIES_AMENDER), "AR 001 (9)")
    assert record.location.canonical == "AR 15"
    assert record.through == ProvisionLocation.parse("AR 21")


def test_control_a_list_below_the_unit_stays_its_first_member() -> None:
    (target,) = read_targets("in Annex VIII, section B, points 7 and 9 are deleted;", None)
    assert target.location.canonical == "AN VIII SCT B PO 7"
    assert target.through is None
