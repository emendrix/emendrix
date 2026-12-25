"""What the final provisions of pinned amending acts date, and what they leave undated.

A date hides an instruction from every window before it, so one attached to more than the act
names hides a change the act did make. The controls are acts whose dates must stay as they are.
"""

from __future__ import annotations

from datetime import date

from emendrix.eu.cellar import CellarClient
from emendrix.eu.instructions import EffectDateSource, InstructionRecord, parse_instructions
from emendrix.eu.instructions.final_provisions import read_effect_dates
from emendrix.eu.xml_ import fromstring
from eu_pins import DIGITAL_OMNIBUS, package
from instruction_pins import (
    CLP_AMENDER_2024,
    COSMETICS_AMENDER,
    CRR_AMENDER_2019,
    CSDR_AMENDER,
    MARKETS_AMENDER,
    PROSPECTUS_AMENDER,
    instructions_client,
)

MDR_AMENDER_2024 = "32024R1860"


def records(client: CellarClient, celex: str) -> tuple[InstructionRecord, ...]:
    return parse_instructions(package(client, celex, celex)).records


def deferred(client: CellarClient, celex: str) -> dict[str, date | None]:
    """The instructions a final-provisions article dates, by where the act orders them."""
    return {
        record.source_ref: record.effect_date
        for record in records(client, celex)
        if record.effect_source is EffectDateSource.FINAL_PROVISIONS
    }


def pinned(celex: str) -> dict[str, date | None]:
    return deferred(instructions_client(), celex)


def test_a_statement_dates_the_letter_and_the_range_it_names() -> None:
    """`32024R2809`: "Article 1, point (7)(g), and points (11) to (14), shall apply from
    5 March 2026". The other dated statement carries "with respect to" and dates nothing."""
    assert pinned(PROSPECTUS_AMENDER) == {
        f"AR 001 {point}": date(2026, 3, 5) for point in ("(7) (g)", "(11)", "(12)", "(13)", "(14)")
    }


def test_letters_listed_after_a_point_are_the_letters_of_that_point() -> None:
    """`32023R2845`: "Article 1, point 33, points (a) and (b), shall apply from 1 May 2024".

    What 33(c) orders is undated: other points of that article are deferred in a list below
    their sentence, which is not read, so the article keeps no default.
    """
    assert pinned(CSDR_AMENDER) == {
        f"AR 001 (33) {letter}": date(2024, 5, 1)
        for letter in ("(a) (i)", "(a) (ii)", "(a) (iii)", "(b)")
    }
    rest = [
        record
        for record in records(instructions_client(), CSDR_AMENDER)
        if record.source_ref.startswith("AR 001 (33) (c)")
    ]
    assert rest
    assert {record.effect_date for record in rest} == {None}


def test_a_statement_that_cannot_be_read_to_its_end_dates_nothing() -> None:
    """`32024R2865`: "Article 1, point (3)(b), Article 1, points (4) to (7), … points (4), (8),
    (10) and (11) of Annex I and Annex II shall apply from 1 July 2026".

    "of Annex I and Annex II" may be points of both or all of the second, so none of it is read.
    Reading its first coordinate alone dated all of point 3 from words about 3(b).
    """
    found = records(instructions_client(), CLP_AMENDER_2024)
    assert found
    assert {record.effect_date for record in found} == {None}


def test_a_coordinate_read_short_of_its_letter_dates_nothing() -> None:
    """`32019R0876`: "Point (46)(b) of Article 1 of this Regulation, containing …" is not 46."""
    assert pinned(CRR_AMENDER_2019) == {}


def test_words_that_limit_a_whole_article_do_not_date_a_point_of_it() -> None:
    """`32021R0850`: "Article 1 shall apply from 1 October 2021 with respect to points (1), …
    of the Annex" names points of the annex and none of the article."""
    assert pinned(COSMETICS_AMENDER) == {}


def test_every_unit_of_an_unread_statement_is_guarded() -> None:
    """`32014R0910` Article 52(2), shortened: enumerators between two units end no list."""
    found = read_effect_dates(
        [
            fromstring(
                "<ARTICLE><ALINEA>This Regulation shall apply from "
                "<DATE ISO='20160701'>1 July 2016</DATE>.</ALINEA><ALINEA>Articles 8(3), 9(5), "
                "12(2) to (9), 17(8), 27(4) and (5), 28(6), and Articles 47 and 48 shall apply "
                "from <DATE ISO='20140917'>17 September 2014</DATE>;</ALINEA></ARTICLE>"
            )
        ]
    )
    assert found.deferrals == ()
    assert {unit.canonical for unit in found.guarded} == {
        f"AR {number}" for number in (8, 9, 12, 17, 27, 28, 47, 48)
    }


# ------------------------------------------------------------------------ controls


def test_the_acts_already_read_in_full_keep_their_dates(client: CellarClient) -> None:
    """`32021R2117` Article 6, `32024R1860` Article 3, and `32026R1744`, which defers nothing."""
    markets = pinned(MARKETS_AMENDER)
    assert len(markets) == 18
    # Point 8(a) replaces a title and 8(b) deletes a heading: neither is a claim to date.
    assert not {"AR 001 (8) (a)", "AR 001 (8) (b)"} & markets.keys()
    assert markets["AR 001 (8) (d) (i)"] == date(2021, 1, 1)
    assert markets["AR 002 (19) (b)"] == date(2022, 6, 8)
    assert markets["AR 001 (73)"] == date(2023, 1, 1)
    assert markets["AR 003 (5)"] == date(2023, 12, 8)
    assert deferred(client, MDR_AMENDER_2024) == {
        "AR 001 (1)": date(2025, 1, 10),
        "AR 002 (1)": date(2025, 1, 10),
    }
    assert deferred(client, DIGITAL_OMNIBUS) == {}
