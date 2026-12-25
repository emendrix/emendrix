"""Which annex an instruction means: the amended act's, a new one, or the amending act's own.

The two share their numbers, so an own annex read as a target is a claim about the wrong provision.
The controls are clauses these rules must not touch.
"""

from __future__ import annotations

import pytest

from emendrix.core import ChangeType, ProvisionTree, VersionId
from emendrix.corroborate import Corroboration, corroborate
from emendrix.diff import compute_delta
from emendrix.eu.adapter import EuCorpusAdapter
from emendrix.eu.cellar import CellarClient
from emendrix.eu.identifiers import Celex, act_id
from emendrix.eu.instructions import InstructionParse, InstructionRecord, parse_instructions
from emendrix.eu.signals import EuSignalSource
from eu_pins import DIGITAL_OMNIBUS, package
from instruction_pins import (
    BIOCIDES_AMENDER,
    CLP_AMENDER_2009,
    CLP_AMENDER_2011,
    COSMETICS,
    COSMETICS_2021_JUNE,
    COSMETICS_2021_MAY,
    COSMETICS_AMENDER,
    CSDR_AMENDER,
    DEFORESTATION_AMENDER,
    EIDAS,
    EIDAS_2024,
    EIDAS_AMENDER,
    EMIR_AMENDER,
    MARKETS_AMENDER,
    PROSPECTUS_AMENDER,
    instructions_client,
)
from places_pins import CRR_AMENDER, PLANT_HEALTH_AMENDER, RATING_AGENCIES_AMENDER, places_client

INSERTED, MODIFIED, DELETED = ChangeType.INSERTED, ChangeType.MODIFIED, ChangeType.DELETED

Claimed = list[tuple[str, ChangeType | None]]


def read(client: CellarClient, celex: str) -> InstructionParse:
    return parse_instructions(package(client, celex, celex))


def at(parse: InstructionParse, source: str) -> list[InstructionRecord]:
    found = [record for record in parse.records if record.source_ref == source]
    assert found, source
    return found


def claimed(records: list[InstructionRecord]) -> Claimed:
    return [(record.location.canonical, record.change_type) for record in records]


# --------------------------------------------------------------------- delegation


def test_an_annex_amended_in_accordance_with_an_own_annex_is_modified() -> None:
    """`32011R0286`: "Annex I is amended in accordance with Annex I to this Regulation", to VII."""
    parse = read(instructions_client(), CLP_AMENDER_2011)
    delegated = [record for record in parse.records if record.unit.canonical.startswith("AN ")]
    assert claimed(delegated) == [
        (f"AN {numeral}", MODIFIED) for numeral in ("I", "II", "III", "IV", "V", "VI", "VII")
    ]


def test_a_range_of_annexes_is_delegated_as_one_record() -> None:
    """`32024R1183` point 52: "Annexes I to IV are amended, respectively, in accordance with"."""
    (record,) = at(read(instructions_client(), EIDAS_AMENDER), "AR 001 (52)")
    assert record.location.canonical == "AN I"
    assert record.through is not None and record.through.canonical == "AN IV"
    assert record.change_type is MODIFIED


def test_two_paragraphs_that_each_instruct_are_read_apart() -> None:
    """`32021R0525` amends Annex II in one paragraph and Annex III in the next."""
    parse = read(instructions_client(), BIOCIDES_AMENDER)
    assert claimed(list(parse.records)) == [("AN II", MODIFIED), ("AN III", MODIFIED)]
    assert parse.unread == ()


# -------------------------------------------------------------------- new annexes


@pytest.mark.parametrize(
    ("celex", "source", "expected"),
    [
        # "the text set out in Annex II to this Regulation is added as Annex III."
        (DEFORESTATION_AMENDER, "AR 001 (28)", ["AN III"]),
        # "The texts set out in the Annex to this Regulation are added as Annexes III and IV."
        (EMIR_AMENDER, "AR 001 (19)", ["AN III", "AN IV"]),
        # "new Annexes V, VI and VII are added as set out in Annexes V, VI and VII to this …"
        (EIDAS_AMENDER, "AR 001 (53)", ["AN V", "AN VI", "AN VII"]),
    ],
)
def test_a_new_annex_is_inserted_under_its_own_number(
    celex: str, source: str, expected: list[str]
) -> None:
    records = at(read(instructions_client(), celex), source)
    assert claimed(records) == [(unit, INSERTED) for unit in expected]


# ----------------------------------------------------------- following an own annex


def test_annexes_the_clause_leaves_unnamed_are_read_from_the_own_annex() -> None:
    """`32011R0513`: "the Annexes set out in Annex II hereto are added."."""
    records = at(read(places_client(), RATING_AGENCIES_AMENDER), "AR 001 (27)")
    assert claimed(records) == [("AN III", INSERTED), ("AN IV", INSERTED)]
    assert all(record.from_quotation for record in records)


def test_a_delegation_also_claims_the_whole_annexes_the_own_annex_adds() -> None:
    """`32024R2809` point 31: "Annexes I to Va are amended", by an Annex that also adds three."""
    records = at(read(instructions_client(), PROSPECTUS_AMENDER), "AR 001 (31)")
    assert [unit for unit, kind in claimed(records) if kind is INSERTED] == [
        "AN VII",
        "AN VIII",
        "AN IX",
    ]
    assert [unit for unit, kind in claimed(records) if kind is MODIFIED] == [
        *("AN I", "AN II", "AN III", "AN IV", "AN V"),
    ]
    assert records[0].through is not None and records[0].through.canonical == "AN Va"


# -------------------------------------------------------------------- own annexes


def test_an_own_annex_is_not_the_target_inside_an_item_about_an_annex() -> None:
    """`32009R0790`: "The entries set out in Annex II are inserted", in points on Annex VI."""
    parse = read(instructions_client(), CLP_AMENDER_2009)
    assert {record.unit.canonical for record in parse.records} == {"AN VI"}


# ------------------------------------------------------------------------ entries


def test_a_deleted_entry_leaves_its_annex_standing() -> None:
    """`32021R0850`: "In Annex II to Regulation …, the entry 1427, …, is deleted."."""
    parse = read(instructions_client(), COSMETICS_AMENDER)
    assert claimed(at(parse, "AR 002")) == [("AN II", MODIFIED)]


def test_a_deletion_inside_an_article_leaves_the_article_standing() -> None:
    """`32017R0625` Article 161(1)(b), under Article 68: "the second and third paragraphs are"."""
    records = at(read(places_client(), PLANT_HEALTH_AMENDER), "AR 161 (1) (b)")
    assert claimed(records) == [("AR 68", MODIFIED)]


def test_an_article_named_with_its_division_is_deleted_whole() -> None:
    """`32021R2117`: "in Part V, Chapter III, containing Article 226, is deleted."."""
    parse = read(instructions_client(), MARKETS_AMENDER)
    assert claimed(at(parse, "AR 001 (69)")) == [("AR 226", DELETED)]


# --------------------------------------------------------------------- end to end


def pair(celex: str, before: str, after: str) -> Corroboration:
    client = instructions_client()
    act = act_id(Celex.parse(celex))
    adapter = EuCorpusAdapter(client)
    old, new = (adapter.fetch_version(act, VersionId(version)) for version in (before, after))
    assert isinstance(old, ProvisionTree) and isinstance(new, ProvisionTree)
    signals = EuSignalSource(client).signals_for(act, VersionId(before), VersionId(after))
    return corroborate(
        compute_delta(old, new), metadata=signals.metadata, instructions=signals.instructions
    )


@pytest.mark.parametrize(
    ("celex", "before", "after", "annexes"),
    [
        (EIDAS, EIDAS, EIDAS_2024, ("I", "II", "III", "IV", "V", "VI", "VII")),
        (COSMETICS, COSMETICS_2021_MAY, COSMETICS_2021_JUNE, ("II", "III")),
    ],
)
def test_the_annexes_of_a_pinned_pair_agree_three_ways(
    celex: str, before: str, after: str, annexes: tuple[str, ...]
) -> None:
    changes = {change.unit.canonical: change for change in pair(celex, before, after).delta.changes}
    for numeral in annexes:
        change = changes[f"AN {numeral}"]
        assert change.signals.instruction_parse.observed, numeral
        assert not change.disputed, numeral


# ----------------------------------------------------------------------- controls


def test_control_a_lead_in_that_names_an_annex_still_scopes_its_list(client: CellarClient) -> None:
    """`32025R2457` Article 3: "Annex I to Regulation (EU) 2017/745 is amended as follows:"."""
    parse = read(client, "32025R2457")
    found = [record for record in parse.records if record.source_ref.startswith("AR 003")]
    assert claimed(found) == [
        ("AN I SCT 10.4.1 PTA (b)", MODIFIED),
        ("AN I SCT 10.4.2 PTA (d)", MODIFIED),
        ("AN I SCT 10.4.3", MODIFIED),
        ("AN I SCT 10.4.4", MODIFIED),
    ]


def test_control_the_flagship_amender_still_inserts_its_quoted_annex(client: CellarClient) -> None:
    """`32026R1744`: "the following Annex is added:", quoted beside the instruction."""
    parse = read(client, DIGITAL_OMNIBUS)
    assert (parse.matched, parse.unread) == (95, ())
    (annex,) = at(parse, "AR 001 (43)")
    assert (annex.location.canonical, annex.change_type) == ("AN XIV", INSERTED)
    assert annex.from_quotation


def test_control_an_article_with_one_instruction_keeps_the_text_it_quotes() -> None:
    """`32026R1221` and `32023R2845` Article 2 quote their articles after the instruction."""
    crr = read(places_client(), CRR_AMENDER)
    assert claimed(at(crr, "AR 001")) == [
        (f"AR 495{letter}", INSERTED) for letter in "ijklmnopqrstuv"
    ]
    csdr = read(instructions_client(), CSDR_AMENDER)
    assert claimed(at(csdr, "AR 002")) == [("AR 15", INSERTED)]


def test_control_a_deleted_annex_is_still_deleted() -> None:
    """`32021R2117`: "Annex VI is deleted;"."""
    parse = read(instructions_client(), MARKETS_AMENDER)
    assert claimed(at(parse, "AR 001 (73)")) == [("AN VI", DELETED)]
