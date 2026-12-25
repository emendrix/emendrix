"""Ranges, divisions and Latin suffixes end to end: what the pinned pairs ship.

Every pair goes through the shipped signal source except REACH's, whose amending act is 3.3 MB
and unpinned, so its third signal is unavailable here.
"""

from __future__ import annotations

from collections import Counter
from datetime import date
from functools import cache

from emendrix.core import (
    Change,
    ChangeType,
    ProvisionLocation,
    ProvisionTree,
    Signal,
    SignalReport,
    VersionId,
)
from emendrix.core.changes import DisputeReason
from emendrix.corroborate import Corroboration, corroborate
from emendrix.diff import compute_delta
from emendrix.eu.adapter import EuCorpusAdapter
from emendrix.eu.cellar import CellarClient
from emendrix.eu.identifiers import Celex, act_id
from emendrix.eu.modmeta import metadata_signal, parse_branch_modifications
from emendrix.eu.signals import EuSignalSource, outlines_for
from eu_pins import REACH, REACH_2008, REACH_2009
from places_pins import (
    ACCREDITATION,
    ACCREDITATION_2021,
    CABLEWAYS,
    CABLEWAYS_2016,
    CABLEWAYS_2026,
    CRR,
    CRR_2026,
    CRR_2027,
    EBA,
    EBA_2013,
    PLANT_HEALTH,
    PLANT_HEALTH_2019,
    RATING_AGENCIES,
    RATING_AGENCIES_2009,
    RATING_AGENCIES_2011,
    places_client,
)


@cache
def pair(celex: str, before: str, after: str) -> Corroboration:
    client = places_client()
    act = act_id(Celex.parse(celex))
    trees = [
        EuCorpusAdapter(client).fetch_version(act, VersionId(version))
        for version in (before, after)
    ]
    old, new = trees
    assert isinstance(old, ProvisionTree) and isinstance(new, ProvisionTree)
    signals = EuSignalSource(client).signals_for(act, VersionId(before), VersionId(after))
    return corroborate(
        compute_delta(old, new), metadata=signals.metadata, instructions=signals.instructions
    )


def rows(result: Corroboration) -> dict[str, Change]:
    return {change.unit.canonical: change for change in result.delta.changes}


def reasons(result: Corroboration) -> Counter[DisputeReason | None]:
    return Counter(change.dispute_reason for change in result.delta.changes if change.disputed)


def test_a_range_names_its_articles_and_never_ships_as_a_row() -> None:
    """The metadata names the range, and the act quotes all fourteen articles it inserts."""
    crr = pair(CRR, CRR_2026, CRR_2027)
    assert crr.report.units_of(Signal.CORPUS_METADATA) == crr.report.units_of(
        Signal.STRUCTURAL_DIFF
    )
    assert len(rows(crr)) == 14
    assert "AR 495i-495v" not in rows(crr)
    assert all(
        verdict.observed
        for change in rows(crr).values()
        for verdict in (change.signals.corpus_metadata, change.signals.instruction_parse)
    )
    assert crr.disputed == 0


def test_an_inserted_chapter_confirms_its_five_articles() -> None:
    cableways = pair(CABLEWAYS, CABLEWAYS_2016, CABLEWAYS_2026)
    assert (len(rows(cableways)), cableways.disputed) == (6, 0)
    assert cableways.report.group_only_units == ()
    scored = cableways.report.agreement_of(Signal.STRUCTURAL_DIFF, Signal.CORPUS_METADATA)
    assert scored is not None
    assert (scored.left_units, scored.right_units, scored.group_confirmed) == (1, 1, 5)


def test_a_deleted_chapter_is_agreed_by_all_three_signals() -> None:
    """The metadata names the chapter, and the act names the articles it contains."""
    accreditation = pair(ACCREDITATION, ACCREDITATION, ACCREDITATION_2021)
    chapter = [rows(accreditation)[f"AR {number}"] for number in range(15, 30)]
    assert {change.change_type for change in chapter} == {ChangeType.DELETED}
    assert {change.signals.corpus_metadata.change_types for change in chapter} == {
        (ChangeType.DELETED,)
    }
    assert len(rows(accreditation)) == 18
    assert accreditation.disputed == 0


def test_a_list_under_a_numbered_paragraph_leaves_only_the_annex_it_does_not_name() -> None:
    plants = pair(PLANT_HEALTH, PLANT_HEALTH, PLANT_HEALTH_2019)
    assert len(rows(plants)) == 17
    assert {unit for unit, change in rows(plants).items() if change.disputed} == {"AN VIII"}


def test_a_title_lists_the_article_whose_text_did_not_change() -> None:
    agencies = pair(RATING_AGENCIES, RATING_AGENCIES_2009, RATING_AGENCIES_2011)
    metadata = next(
        item for item in agencies.report.signals if item.signal is Signal.CORPUS_METADATA
    )
    (title,) = metadata.groups
    assert title.name == "TIT IV"
    changed = [unit for unit in title.members if unit.canonical in rows(agencies)]
    assert (len(changed), len(title.members)) == (15, 16)
    assert agencies.report.group_only_units == (ProvisionLocation.parse("AR 41"),)

    assert rows(agencies)["AR 22a"].signals.corpus_metadata.observed
    assert "AR 22" not in rows(agencies)
    assert len(rows(agencies)) == 53
    assert reasons(agencies) == {DisputeReason.KIND_MISMATCH: 6}
    for annex in ("AN I", "AN III", "AN IV"):
        assert rows(agencies)[annex].signals.instruction_parse.observed


def test_a_latin_suffix_ships_no_row_for_the_article_it_follows() -> None:
    eba = pair(EBA, EBA, EBA_2013)
    named = {unit.canonical for unit in eba.report.units_of(Signal.CORPUS_METADATA)}
    assert {"AR 20a", "AR 52a", "AR 81a"} <= named
    assert not named & {"AR 20", "AR 52", "AR 1a", "AR 2a", "AR 42a"}
    assert not {"AR 20", "AR 52"} & set(rows(eba))
    assert (len(rows(eba)), eba.disputed) == (31, 4)
    metadata = next(item for item in eba.report.signals if item.signal is Signal.CORPUS_METADATA)
    assert metadata.note is not None
    assert metadata.note.endswith(
        "; 3 annotations named a lettered article this version does not hold"
    )


def test_a_change_no_annotation_names_is_still_disputed(client: CellarClient) -> None:
    """Article 3 of REACH turns "preparation" into "mixture" and the metadata does not say so.

    The title it does name clears Articles 112 to 116, which it deletes, and nothing else.
    """
    celex = Celex.parse(REACH)
    versions = VersionId(REACH_2008), VersionId(REACH_2009)
    adapter = EuCorpusAdapter(client)
    old, new = (adapter.fetch_version(act_id(celex), version) for version in versions)
    assert isinstance(old, ProvisionTree) and isinstance(new, ProvisionTree)
    window = parse_branch_modifications(client.branch_notice(celex)).between(
        date(2008, 10, 12), date(2009, 1, 20)
    )
    delta = compute_delta(old, new)
    third = SignalReport.unavailable(Signal.INSTRUCTION_PARSE)
    before = corroborate(delta, metadata=metadata_signal(window), instructions=third)
    after = corroborate(
        delta,
        metadata=metadata_signal(window, outlines=outlines_for(client, celex, *versions, cache={})),
        instructions=third,
    )
    assert (len(rows(after)), before.disputed, after.disputed) == (45, 37, 32)
    assert reasons(after) == {DisputeReason.METADATA_SILENT: 32}
    assert rows(after)["AR 3"].disputed
    cleared = {unit for unit, change in rows(before).items() if change.disputed} - {
        unit for unit, change in rows(after).items() if change.disputed
    }
    assert cleared == {f"AR {number}" for number in range(112, 117)}
