"""Ranges, divisions and Latin suffixes against the outlines of the acts that carry them."""

from __future__ import annotations

from datetime import date
from functools import cache
from typing import Final

import pytest

from emendrix.core import ChangeType, ProvisionLocation, SignalReport, VersionId
from emendrix.eu.cellar import CellarClient
from emendrix.eu.cellar_locations import ContainerKey, unit_code
from emendrix.eu.formex import (
    ActOutline,
    DivisionKind,
    DivisionStep,
    Outlines,
    OutlineUnit,
    members_of,
)
from emendrix.eu.identifiers import Celex
from emendrix.eu.mod_roles import ModRole
from emendrix.eu.modmeta import ModificationRecord, metadata_signal, parse_branch_modifications
from emendrix.eu.places import needs_outlines, path_of, resolve_places
from emendrix.eu.signals import outlines_for
from eu_pins import REACH, REACH_2008, REACH_2009
from places_pins import (
    ACCREDITATION,
    ACCREDITATION_2021,
    CABLEWAYS,
    CABLEWAYS_2016,
    CABLEWAYS_2026,
    CRR,
    CRR_2020,
    CRR_2021_JUNE,
    CRR_2026,
    CRR_2027,
    EBA,
    EBA_2013,
    RATING_AGENCIES,
    RATING_AGENCIES_2009,
    RATING_AGENCIES_2011,
    places_client,
)

PART, TITLE, CHAPTER, SECTION, SUBSECTION = (
    DivisionKind.PART,
    DivisionKind.TITLE,
    DivisionKind.CHAPTER,
    DivisionKind.SECTION,
    DivisionKind.SUBSECTION,
)
NOTHING_NAMED: Final = (
    "1 annotations named a part, chapter, title or recital and are not counted as units"
)


@cache
def _outlines(celex: str, before: str, after: str) -> Outlines:
    return outlines_for(
        places_client(), Celex.parse(celex), VersionId(before), VersionId(after), cache={}
    )


@cache
def _records(celex: str) -> tuple[ModificationRecord, ...]:
    notice = places_client().branch_notice(Celex.parse(celex))
    return parse_branch_modifications(notice).records


def _named(celex: str, code: str) -> ModificationRecord:
    """The first annotation the notice writes as `code`, a container, a range or a unit."""
    return next(record for record in _records(celex) if record.location.canonical == code)


def _container(raw: str) -> ContainerKey:
    key = unit_code(raw)
    assert isinstance(key, ContainerKey)
    return key


def _names(report: SignalReport) -> list[str]:
    return [claim.location.canonical for claim in report.claims]


@pytest.mark.parametrize(
    ("raw", "steps"),
    [
        ("CHA Va", ((CHAPTER, "5a"),)),
        ("P 5", ((PART, "5"),)),
        ("P 3 TIT II CHA 5", ((PART, "3"), (TITLE, "2"), (CHAPTER, "5"))),
        ("PRT 10 TIS IIA", ((PART, "10"), (TITLE, "2a"))),
        (
            "PRT 3 TIS II CHA 6 SECTION 3",
            ((PART, "3"), (TITLE, "2"), (CHAPTER, "6"), (SECTION, "3")),
        ),
        (
            "PRT 10 TIS I CHA 1 SCT 3 SBS 3a",
            ((PART, "10"), (TITLE, "1"), (CHAPTER, "1"), (SECTION, "3"), (SUBSECTION, "3a")),
        ),
    ],
)
def test_a_container_code_is_read_as_the_divisions_it_names(
    raw: str, steps: tuple[tuple[DivisionKind, str], ...]
) -> None:
    assert path_of(_container(raw)) == tuple(
        DivisionStep(kind=kind, number=number) for kind, number in steps
    )


@pytest.mark.parametrize(
    "raw",
    [
        *("CHA III TIT", "PRT 3 TIS II CHA 4 SCT 3 SBS 1 TIT", "PRT 2 TIS I CHA 6 TEXT"),
        *("PRT 7 A", "TIT III BI", "PRT 3 SCT 4 SBS -1", "TIT", "CONSID 22 TXT", "AN"),
    ],
)
def test_a_heading_a_recital_or_an_unread_number_names_no_division(raw: str) -> None:
    assert path_of(_container(raw)) is None


@pytest.mark.parametrize(
    "raw", ["PRT 3 TIS II CHA 4 SCT 3 SBS 1 TIT", "PRT 7 A", "SCT 1", "TIS III"]
)
def test_a_name_that_is_not_one_division_of_the_act_stays_a_counted_gap(raw: str) -> None:
    """Many titles of the CRR have a Section 1, and several of its parts a Title III."""
    record = _named(CRR, raw)
    report = metadata_signal((record,), outlines=_outlines(CRR, CRR_2026, CRR_2027))
    assert (report.available, report.groups) == (False, ())
    assert report.note == NOTHING_NAMED


def test_an_inserted_chapter_is_a_group_of_the_newer_versions_articles() -> None:
    outlines = _outlines(CABLEWAYS, CABLEWAYS_2016, CABLEWAYS_2026)
    record = _named(CABLEWAYS, "CHA Va")
    report = metadata_signal((record,), note="1 annotation", outlines=outlines)
    assert report.available, "a group alone is something to say"
    assert (report.claims, report.note) == ((), "1 annotation")
    (group,) = report.groups
    assert (group.name, group.change_type) == ("CHA Va", ChangeType.INSERTED)
    assert len(group.members) == 5
    assert group.source == record.to_claim().source
    assert (group.in_force, group.amending_act) == (
        date(2026, 5, 29),
        record.to_claim().amending_act,
    )


def test_a_deleted_chapter_is_read_from_the_older_version() -> None:
    outlines = _outlines(ACCREDITATION, ACCREDITATION, ACCREDITATION_2021)
    record = _named(ACCREDITATION, "CHA III")
    (group,) = resolve_places((record,), outlines).groups
    assert group.change_type is ChangeType.DELETED
    assert [unit.canonical for unit in group.members] == [f"AR {n}" for n in range(15, 30)]

    without = outlines.model_copy(update={"before": None})
    assert resolve_places((record,), without).gaps == (record.gap,)


def test_a_modified_title_states_no_kind_and_holds_both_versions_articles() -> None:
    outlines = _outlines(RATING_AGENCIES, RATING_AGENCIES_2009, RATING_AGENCIES_2011)
    record = _named(RATING_AGENCIES, "TIT IV")
    (group,) = resolve_places((record,), outlines).groups
    assert group.change_type is None
    assert outlines.before is not None and outlines.after is not None
    path = (DivisionStep(kind=TITLE, number="4"),)
    before, after = members_of(outlines.before, path), members_of(outlines.after, path)
    assert before and after
    assert set(group.members) == {*before, *after}
    assert len(group.members) == 16


def _outline(*units: tuple[str, str]) -> ActOutline:
    """Units each under one chapter, for the shapes no pinned pair has."""
    return ActOutline(
        units=tuple(
            OutlineUnit(
                unit=ProvisionLocation.parse(unit),
                path=(DivisionStep(kind=CHAPTER, number=chapter),),
            )
            for unit, chapter in units
        )
    )


def test_a_division_two_places_answer_to_on_one_side_is_a_gap_on_both() -> None:
    """Which of the two was replaced is not known, however clear the other version is."""
    replaced = _named(CABLEWAYS, "CHA Va").model_copy(update={"role": ModRole.R})
    one = _outline(("AR 1", "5a"), ("AR 2", "6"))
    two = _outline(("AR 1", "5a"), ("AR 2", "6"), ("AR 3", "5a"))
    none = _outline(("AR 1", "6"))
    for outlines in (Outlines(before=one, after=two), Outlines(before=two, after=one)):
        read = resolve_places((replaced,), outlines)
        assert (read.groups, read.gaps) == ((), (replaced.gap,))
    (group,) = resolve_places((replaced,), Outlines(before=one, after=none)).groups
    assert [unit.canonical for unit in group.members] == ["AR 1"]


def test_a_range_is_a_claim_for_each_article_it_covers() -> None:
    record = _named(CRR, "AR 495i-495v")
    outlines = _outlines(CRR, CRR_2026, CRR_2027)
    report = metadata_signal((record,), note="1 annotation", outlines=outlines)
    assert [_names(report)[0], _names(report)[-1], len(report.claims)] == ["AR 495i", "AR 495v", 14]
    assert {claim.change_type for claim in report.claims} == {ChangeType.INSERTED}
    assert (report.groups, report.note) == ((), "1 annotation")


def test_a_range_is_read_from_the_side_its_change_is_on_and_needs_both_ends_there() -> None:
    record = _named(CRR, "AR 495i-495v")
    deleted = record.model_copy(update={"role": ModRole.DEL})
    outlines = _outlines(CRR, CRR_2026, CRR_2027)
    assert resolve_places((deleted,), outlines).gaps == (record.gap,), "not in the older version"
    swapped = Outlines(before=outlines.after, after=outlines.before)
    assert len(resolve_places((deleted,), swapped).claims) == 14
    assert resolve_places((record,), swapped).gaps == (record.gap,)


def test_a_latin_suffix_is_the_lettered_article_and_not_its_host() -> None:
    outlines = _outlines(RATING_AGENCIES, RATING_AGENCIES_2009, RATING_AGENCIES_2011)
    latin = [
        record
        for record in _records(RATING_AGENCIES)
        if record.start_of_validity == date(2011, 6, 1) and record.lettered is not None
    ]
    report = metadata_signal(latin, outlines=outlines)
    named = _names(report)
    assert {"AR 22a", "AR 23a", "AR 23b", "AR 23c", "AR 23d", "AR 23e"} <= set(named)
    assert "AR 22" not in named
    assert len(named) == len(latin), "one claim each, never the host as well"
    assert report.note is None


def test_a_lettered_article_the_version_does_not_hold_keeps_its_host_and_is_counted() -> None:
    outlines = _outlines(EBA, EBA, EBA_2013)
    latin = [record for record in _records(EBA) if record.lettered is not None]
    report = metadata_signal(latin, note="6 annotations", outlines=outlines)
    assert sorted(_names(report)) == [
        "AR 1 BI TXT",
        "AR 2 BI TXT",
        "AR 20a TXT",
        "AR 42 BI TXT",
        "AR 52a TXT",
        "AR 81a TXT",
    ]
    assert report.note == (
        "6 annotations; 3 annotations named a lettered article this version does not hold"
    )
    assert "lettered" not in (metadata_signal(latin, note="6 annotations").note or "")


def test_a_suffix_after_a_paragraph_number_names_no_lettered_article() -> None:
    """`AR 8.5 BI` is a paragraph 5a of Article 8, and only the raw code says so."""
    raw = [
        record
        for record in _records(RATING_AGENCIES)
        if record.start_of_validity == date(2018, 6, 1) and record.location.canonical == "AR 8 BI"
    ]
    assert sorted(str(record.lettered) for record in raw) == ["AR 8a", "None"]


def test_outlines_are_needed_only_where_a_window_names_a_place() -> None:
    plain = _named(CABLEWAYS, "CHA Va").model_copy(update={"gap": None})
    assert not needs_outlines((plain,))
    assert not needs_outlines((_named(CRR, "PRT 7 A"), _named(RATING_AGENCIES, "CONSID 22 TXT")))
    assert needs_outlines((plain, _named(CABLEWAYS, "CHA Va")))
    assert needs_outlines((_named(CRR, "AR 495i-495v"),))
    assert needs_outlines(tuple(record for record in _records(EBA) if record.lettered))


def test_the_reach_title_deletes_its_five_articles(client: CellarClient) -> None:
    celex = Celex.parse(REACH)
    outlines = outlines_for(client, celex, VersionId(REACH_2008), VersionId(REACH_2009), cache={})
    notice = parse_branch_modifications(client.branch_notice(celex))
    report = metadata_signal(
        notice.between(date(2008, 10, 12), date(2009, 1, 20)), outlines=outlines
    )
    (group,) = report.groups
    assert (group.name, group.change_type) == ("TIT XI", ChangeType.DELETED)
    assert [unit.canonical for unit in group.members] == [f"AR {n}" for n in range(112, 117)]
    assert report.note is None


def test_an_inserted_title_confirms_the_chapters_its_source_prints_beside_it() -> None:
    record = _named(CRR, "PRT 6 TIS IV")
    read = resolve_places([record], _outlines(CRR, CRR_2020, CRR_2021_JUNE))
    (group,) = read.groups
    assert group.change_type is ChangeType.INSERTED
    named = {member.canonical for member in group.members}
    assert len(named) == 52
    assert {"AR 428a", "AR 428h", "AR 428i", "AR 428az"} <= named
