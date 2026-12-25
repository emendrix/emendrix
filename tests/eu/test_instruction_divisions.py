"""Clauses that name a division, and replacements that quote more articles than they name.

A division confirms a change found in one of its articles and adds none. An article found only in
the quoted text is claimed without a kind. The controls are clauses neither rule may touch.
"""

from __future__ import annotations

import pytest

from emendrix.core import (
    ChangeType,
    GroupClaim,
    ProvisionLocation,
    ProvisionTree,
    SignalReport,
    VersionId,
)
from emendrix.corroborate import corroborate
from emendrix.diff import compute_delta
from emendrix.eu.adapter import EuCorpusAdapter
from emendrix.eu.cellar import CellarClient
from emendrix.eu.formex import Outlines, outline_of
from emendrix.eu.identifiers import Celex, act_id
from emendrix.eu.instructions import (
    InstructionParse,
    InstructionRecord,
    instruction_signal,
    parse_instructions,
)
from emendrix.eu.instructions.divisions import DivisionInstruction, names_heading, read_divisions
from eu_pins import DIGITAL_OMNIBUS, package
from instruction_pins import (
    CRR_AMENDER_2019,
    EIDAS_AMENDER,
    MARKETS_AMENDER,
    SRM_AMENDER,
    instructions_client,
)
from places_pins import (
    ACCREDITATION_AMENDER,
    CRR,
    CRR_2020,
    CRR_2021_JUNE,
    RATING_AGENCIES,
    RATING_AGENCIES_AMENDER,
    places_client,
)

CRR_ACT = act_id(Celex.parse(CRR))
INSERTED, MODIFIED, DELETED = ChangeType.INSERTED, ChangeType.MODIFIED, ChangeType.DELETED


def read(client: CellarClient, celex: str) -> InstructionParse:
    return parse_instructions(package(client, celex, celex))


@pytest.fixture(scope="module")
def crr_2019() -> InstructionParse:
    return read(instructions_client(), CRR_AMENDER_2019)


@pytest.fixture(scope="module")
def crr_outlines() -> Outlines:
    client = places_client()
    before, after = (
        outline_of(package(client, CRR, version)) for version in (CRR_2020, CRR_2021_JUNE)
    )
    return Outlines(before=before, after=after)


def at(parse: InstructionParse, source: str) -> list[InstructionRecord]:
    return [record for record in parse.records if record.source_ref == source]


def divisions_at(parse: InstructionParse, source: str) -> list[DivisionInstruction]:
    return [division for division in parse.divisions if division.source_ref == source]


def claimed(records: list[InstructionRecord]) -> list[tuple[str, ChangeType | None]]:
    return [(record.location.canonical, record.change_type) for record in records]


def group_at(report: SignalReport, source: str) -> GroupClaim:
    (group,) = [group for group in report.groups if group.source == source]
    return group


# ---------------------------------------------------------------------- divisions


def test_a_replaced_chapter_is_a_group_and_claims_the_articles_it_quotes(
    crr_2019: InstructionParse, crr_outlines: Outlines
) -> None:
    """`32019R0876` point 89: "in Title IV of Part Three, Chapter 1 is replaced"."""
    quoted = at(crr_2019, "AR 001 (89)")
    assert claimed(quoted) == [("AR 325", None), ("AR 325a", None), ("AR 325b", None)]
    assert all(record.from_quotation and record.through is None for record in quoted)
    (division,) = divisions_at(crr_2019, "AR 001 (89)")
    assert (division.name, division.change_type) == ("PART 3 TITLE 4 CHAPTER 1", MODIFIED)

    report = instruction_signal(crr_2019, CRR_ACT, outlines=crr_outlines)
    group = group_at(report, "AR 001 (89)")
    assert group.name == "PART 3 TITLE 4 CHAPTER 1"
    assert [unit.canonical for unit in group.members] == ["AR 325", "AR 325a", "AR 325b"]
    assert group.change_type is None, "replaced can mean that only its heading was"
    assert group.amending_act == crr_2019.act


def test_a_deleted_chapter_is_looked_up_in_the_older_text(
    crr_2019: InstructionParse, crr_outlines: Outlines
) -> None:
    """`32019R0876` point 49: "in Title I of Part Three, Chapter 2 is deleted"."""
    assert at(crr_2019, "AR 001 (49)") == []
    group = group_at(instruction_signal(crr_2019, CRR_ACT, outlines=crr_outlines), "AR 001 (49)")
    assert (group.name, group.change_type) == ("PART 3 TITLE 1 CHAPTER 2", DELETED)
    assert [unit.canonical for unit in group.members] == ["AR 99", "AR 100", "AR 101"]


def test_a_list_of_sections_is_a_group_for_each(crr_2019: InstructionParse) -> None:
    """`32019R0876` point 74: "in Chapter 6 of Title II of Part Three, Sections 3, 4 and 5"."""
    assert [division.name for division in divisions_at(crr_2019, "AR 001 (74)")] == [
        f"PART 3 TITLE 2 CHAPTER 6 SECTION {number}" for number in (3, 4, 5)
    ]


def test_divisions_count_as_read_instructions(crr_2019: InstructionParse) -> None:
    assert len(crr_2019.divisions) == 7
    assert crr_2019.matched == len(crr_2019.records) + 7
    window = crr_2019.in_window(CRR_ACT, None)
    assert window.needs_outlines and window.divisions == crr_2019.divisions
    assert window.undated == crr_2019.undated


def test_a_division_no_outline_resolves_is_counted_in_the_note(
    crr_2019: InstructionParse, crr_outlines: Outlines
) -> None:
    alone = crr_2019.model_copy(update={"records": ()})
    unresolved = instruction_signal(alone, CRR_ACT)
    assert not unresolved.available and unresolved.groups == ()
    assert unresolved.note is not None
    assert "; 7 divisions not resolved to one place, nothing claimed" in unresolved.note

    resolved = instruction_signal(alone, CRR_ACT, outlines=crr_outlines)
    assert resolved.available and resolved.claims == () and len(resolved.groups) == 7
    assert resolved.note is not None and "not resolved" not in resolved.note


@pytest.mark.parametrize(
    ("celex", "clause", "names"),
    [
        ("32014R0652", "Chapter VII of Regulation (EC) No 396/2005 is deleted.", ["CHAPTER 7"]),
        ("32019R0876", "Part Seven is replaced by the following:", ["PART 7"]),
        (
            "32024R1623",
            "in Part Three, Title II, Chapter 3, Section 4, Sub-Section 3 is deleted;",
            ["PART 3 TITLE 2 CHAPTER 3 SECTION 4 SUBSECTION 3"],
        ),
        # A heading, a place inside a division, and a part of an annex are no division.
        ("32021R0168", "in Title III, the title of Chapter 2 is replaced by the following:", []),
        ("32021R2117", "the heading Section 1 and its title are deleted;", []),
        ("32024R1183", "in Chapter II, the following section is inserted:", []),
        (
            "32024R3005",
            "In Part A of the Annex to Regulation (EU) 2023/2859, the following entry is added:",
            [],
        ),
        # Named beside the articles it holds, which are the target.
        ("32019R1020", "Chapter III, containing Articles 15 to 29, is deleted;", []),
    ],
)
def test_a_division_is_read_whole_or_not_at_all(celex: str, clause: str, names: list[str]) -> None:
    paths = read_divisions(clause, None)
    read_as = [
        DivisionInstruction(path=path, change_type=MODIFIED, source_ref=celex).name
        for path in paths
    ]
    assert read_as == names


def test_a_part_inside_an_annex_is_a_coordinate_of_the_annex() -> None:
    """The same words, under an item about an annex."""
    clause = "Part Seven is replaced by the following:"  # `32019R0876`, point 117
    assert read_divisions(clause, ProvisionLocation.parse("AN VI")) == ()


# ----------------------------------------------------------------------- headings


def test_a_replaced_heading_is_no_claim_and_one_unread_clause() -> None:
    """`32011R0513` point 16: "the heading of Chapter I of Title IV … is replaced"."""
    parse = read(places_client(), RATING_AGENCIES_AMENDER)
    assert at(parse, "AR 001 (16)") == [] and divisions_at(parse, "AR 001 (16)") == []
    (unread,) = parse.unread
    assert (unread.source_ref, unread.reason) == ("AR 001 (16)", "names a heading only")
    assert "TIT" not in {str(unit.segments[0].code) for unit in parse.units(parse.targets[0])}
    assert parse.targets[0].key == RATING_AGENCIES


def test_a_title_replaced_inside_a_section_is_a_heading_too() -> None:
    """`32024R1183` point 16: "in Chapter III, Section 2, the title is replaced"."""
    parse = read(instructions_client(), EIDAS_AMENDER)
    assert at(parse, "AR 001 (16)") == [] and parse.divisions == ()
    assert [item.source_ref for item in parse.unread] == ["AR 001 (16)"]


def test_a_title_named_with_its_number_is_a_division_and_not_a_heading() -> None:
    clause = "in Part Three, Title III is replaced by the following:"  # `32024R1623`, point 155
    assert not names_heading(clause)
    assert len(read_divisions(clause, None)) == 1


# --------------------------------------------------------------- quoted articles


@pytest.mark.parametrize(
    ("celex", "source", "named", "quoted"),
    [
        (MARKETS_AMENDER, "AR 001 (52)", "AR 172a", ["AR 172b"]),
        (SRM_AMENDER, "AR 001 (6)", "AR 12", [f"AR 12{letter}" for letter in "abcdefghijk"]),
    ],
)
def test_an_article_only_the_quotation_holds_is_claimed_without_a_kind(
    celex: str, source: str, named: str, quoted: list[str]
) -> None:
    """`32021R2117`: "Article 172a is replaced by the following:", over 172a and 172b."""
    records = at(read(instructions_client(), celex), source)
    assert claimed(records) == [(named, MODIFIED), *((unit, None) for unit in quoted)]
    assert [record.from_quotation for record in records] == [False, *(True for _ in quoted)]


# --------------------------------------------------------------------- end to end


def test_a_group_confirms_a_changed_article_and_adds_no_row(crr_2019: InstructionParse) -> None:
    """The divisions of `32019R0876` alone, over the consolidation of June 2021."""
    client = places_client()
    adapter = EuCorpusAdapter(client)
    old, new = (
        adapter.fetch_version(CRR_ACT, VersionId(version)) for version in (CRR_2020, CRR_2021_JUNE)
    )
    assert isinstance(old, ProvisionTree) and isinstance(new, ProvisionTree)
    outlines = Outlines(
        before=outline_of(package(client, CRR, CRR_2020)),
        after=outline_of(package(client, CRR, CRR_2021_JUNE)),
    )
    delta = compute_delta(old, new)
    signal = instruction_signal(
        crr_2019.model_copy(update={"records": ()}), CRR_ACT, outlines=outlines
    )
    merged = corroborate(delta, instructions=signal)

    changed = {change.unit.canonical for change in delta.changes}
    assert {change.unit.canonical for change in merged.delta.changes} == changed
    held = {unit.canonical for group in signal.groups for unit in group.members}
    assert held & changed and held - changed
    for change in merged.delta.changes:
        assert change.signals.instruction_parse.observed is (change.unit.canonical in held)
    assert {unit.canonical for unit in merged.report.group_only_units} == held - changed


# ----------------------------------------------------------------------- controls


def test_control_a_chapter_named_with_its_articles_is_a_range_of_articles() -> None:
    """`32019R1020`: "Chapter III, containing Articles 15 to 29, is deleted;"."""
    parse = read(places_client(), ACCREDITATION_AMENDER)
    (record,) = at(parse, "AR 039(1) (4)")
    assert (record.location.canonical, record.change_type) == ("AR 15", DELETED)
    assert record.through == ProvisionLocation.parse("AR 29")
    assert parse.divisions == ()


def test_control_the_annex_sections_of_a_pinned_act_stay_in_their_annex(
    client: CellarClient,
) -> None:
    """`32025R2457` Article 3: "in Section 10.4.1, point (b) is replaced", under Annex I."""
    parse = read(client, "32025R2457")
    assert parse.divisions == ()
    assert "AN I SCT 10.4.1 PTA (b)" in {record.location.canonical for record in parse.records}


def test_control_the_flagship_amender_names_no_division(client: CellarClient) -> None:
    parse = read(client, DIGITAL_OMNIBUS)
    assert (parse.matched, parse.divisions, parse.unread) == (95, (), ())
    assert all(record.change_type is not None for record in parse.records)


def test_control_a_range_quoted_in_full_adds_no_article() -> None:
    """`32011R0513`: "Articles 15 to 21 are replaced by the following:"."""
    records = at(read(places_client(), RATING_AGENCIES_AMENDER), "AR 001 (9)")
    assert claimed(records) == [("AR 15", MODIFIED)]


def test_control_an_insertion_still_says_its_articles_are_new() -> None:
    """`32019R0876` point 118: "the following part is inserted after Article 429g:"."""
    records = at(read(instructions_client(), CRR_AMENDER_2019), "AR 001 (118)")
    assert claimed(records) == [
        (unit, INSERTED) for unit in ("AR 430", "AR 430a", "AR 430b", "AR 430c")
    ]
