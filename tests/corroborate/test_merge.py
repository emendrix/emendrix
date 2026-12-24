"""What the corroborator does with agreement, dissent and silence, on the toy corpus.

Core types only, no law: these are the scenarios the merge has to get right, written against
the second implementor of the seam so that nothing here can accidentally depend on EU
vocabulary. The real-corpus numbers live in `test_eu_corroboration.py`.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from emendrix.core import (
    ActId,
    ChangeType,
    Delta,
    GroupClaim,
    ProvisionLocation,
    Signal,
    SignalClaim,
    SignalReport,
    SignalStatus,
)
from emendrix.core.changes import DisputeReason
from emendrix.corroborate import Corroboration, agreement, corroborate
from emendrix.corroborate.report import SignalUnits
from emendrix.diff import compute_delta
from emendrix.gate import GateOutcome
from emendrix.graph.report import EmittedChange, EmittedDelta
from emendrix.output import ChangelogEntry
from emendrix.repair import RepairTarget
from emendrix.repair.corroborate import instructions_of, remerge, signals_of
from toy_corpus import HOUSE_RULES, V1, V2, ToyCorpusAdapter

OBSERVED_ON = date(2026, 8, 6)
IN_FORCE = date(2026, 6, 1)
AMENDER_ONE = ActId(corpus="toy", key="amender-1")
AMENDER_TWO = ActId(corpus="toy", key="amender-2")


@pytest.fixture
def delta() -> Delta:
    adapter = ToyCorpusAdapter(observed_on=OBSERVED_ON)
    before = adapter.fetch_version(HOUSE_RULES, V1)
    after = adapter.fetch_version(HOUSE_RULES, V2)
    assert not isinstance(before, Exception)
    return compute_delta(before, after)  # type: ignore[arg-type]


def claim(
    location: str,
    kind: ChangeType | None = None,
    in_force: date | None = None,
    amending_act: ActId | None = None,
) -> SignalClaim:
    return SignalClaim(
        location=ProvisionLocation.parse(location),
        change_type=kind,
        in_force=in_force,
        amending_act=amending_act,
    )


def report(
    signal: Signal, *claims: SignalClaim, groups: tuple[GroupClaim, ...] = ()
) -> SignalReport:
    return SignalReport(signal=signal, claims=claims, groups=groups)


def group(
    name: str,
    *members: str,
    kind: ChangeType | None = None,
    in_force: date | None = None,
    source: str | None = None,
    amending_act: ActId | None = None,
) -> GroupClaim:
    return GroupClaim(
        name=name,
        members=tuple(ProvisionLocation.parse(member) for member in members),
        change_type=kind,
        in_force=in_force,
        source=source,
        amending_act=amending_act,
    )


def entry_of(merged: Corroboration) -> ChangelogEntry:
    return ChangelogEntry.of(
        EmittedDelta(
            act=merged.delta.act,
            from_version=merged.delta.from_version,
            to_version=merged.delta.to_version,
            summary=merged.delta.summary,
            changes=tuple(
                EmittedChange(change=change, outcome=GateOutcome.UNEXPLAINED)
                for change in merged.delta.changes
            ),
            corroboration=merged.report,
        ),
        detected_on=OBSERVED_ON,
        diff_only=True,
    )


def units(delta: Delta) -> set[str]:
    return {change.unit.canonical for change in delta.changes}


# ------------------------------------------------------------------- the baseline


def test_the_toy_delta_is_what_the_scenarios_are_built_on(delta: Delta) -> None:
    """`AR 2` modified, `AR 3` deleted, `AR 4` inserted, `AN I` modified."""
    assert units(delta) == {"AR 2", "AR 3", "AR 4", "AN I"}
    assert delta.summary.disputed == 0


def test_a_signal_nobody_supplied_is_unavailable_and_never_dissents(delta: Delta) -> None:
    """The whole point of `UNAVAILABLE`: a corpus with no metadata is not disagreeing."""
    merged = corroborate(delta)
    assert merged.disputed == 0
    for change in merged.delta.changes:
        assert change.signals.corpus_metadata.status is SignalStatus.UNAVAILABLE
        assert change.signals.instruction_parse.status is SignalStatus.UNAVAILABLE
        assert change.signals.structural_diff.observed
    assert merged.report.agreements == ()


# ---------------------------------------------------------------- full agreement


def test_full_agreement_produces_no_disputes(delta: Delta) -> None:
    metadata = report(
        Signal.CORPUS_METADATA,
        claim("AR 2 PA 1", ChangeType.MODIFIED, in_force=IN_FORCE),
        claim("AR 3", ChangeType.DELETED, in_force=IN_FORCE),
        claim("AR 4", ChangeType.INSERTED, in_force=IN_FORCE),
        claim("AN I SLOT 2", ChangeType.MODIFIED, in_force=IN_FORCE),
    )
    merged = corroborate(delta, metadata=metadata)
    assert merged.disputed == 0
    assert merged.report.disagreements == ()
    pair = merged.report.agreement_of(Signal.STRUCTURAL_DIFF, Signal.CORPUS_METADATA)
    assert pair is not None
    assert (pair.precision, pair.recall, pair.f1) == (1.0, 1.0, 1.0)
    assert pair.kind_mismatches == 0


def test_the_metadata_clock_lands_on_every_change_it_covers(delta: Delta) -> None:
    """Clock 1: `in_force` is the corpus's, not the diff's; the diff cannot see it."""
    metadata = report(
        Signal.CORPUS_METADATA,
        claim("AR 2", ChangeType.MODIFIED, in_force=IN_FORCE),
    )
    merged = corroborate(delta, metadata=metadata)
    stamped = {c.unit.canonical: c.in_force for c in merged.delta.changes}
    assert stamped["AR 2"] == IN_FORCE
    assert stamped["AR 4"] is None


def test_a_deeper_claim_is_counted_under_its_unit(delta: Delta) -> None:
    """`AR 2 PA 1 PTA (a)` is a claim about `AR 2`, and the vocabularies elide segments."""
    metadata = report(Signal.CORPUS_METADATA, claim("AR 2 PA 1 PTA (a)", ChangeType.INSERTED))
    merged = corroborate(delta, metadata=metadata)
    change = next(c for c in merged.delta.changes if c.unit.canonical == "AR 2")
    assert change.signals.corpus_metadata.observed
    # Inserting a point *into* `AR 2` is a modification of `AR 2`, not an insertion of it.
    assert change.signals.corpus_metadata.change_types == (ChangeType.MODIFIED,)
    assert change.disputed is False


# ------------------------------------------------------------------- disagreement


def test_a_unit_the_diff_missed_is_appended_disputed_and_textless(delta: Delta) -> None:
    """Never silently dropped. The diff carries the text, so this change has none."""
    metadata = report(Signal.CORPUS_METADATA, claim("AR 9", ChangeType.MODIFIED, in_force=IN_FORCE))
    merged = corroborate(delta, metadata=metadata)
    assert "AR 9" in units(merged.delta)
    extra = next(c for c in merged.delta.changes if c.unit.canonical == "AR 9")
    assert extra.before is None and extra.after is None
    assert extra.change_type is ChangeType.MODIFIED
    assert extra.in_force == IN_FORCE
    assert extra.signals.structural_diff.status is SignalStatus.ABSENT
    assert extra.disputed
    assert merged.report.metadata_only_units == (ProvisionLocation.parse("AR 9"),)


def test_an_appended_change_lands_among_its_neighbours(delta: Delta) -> None:
    """The diff's document order is preserved and the extra is placed inside it, not after it.

    A changelog reader reads in document order; a clump of corroboration-only changes at the
    end would be the one place nothing is where it belongs.
    """
    metadata = report(
        Signal.CORPUS_METADATA,
        claim("AR 9", ChangeType.MODIFIED),
        claim("AR 1", ChangeType.MODIFIED),
    )
    merged = corroborate(delta, metadata=metadata)
    assert [change.location.canonical for change in merged.delta.changes] == [
        "AR 1",
        "AR 2",
        "AR 3",
        "AR 4",
        "AR 9",
        "AN I",
    ]


def test_the_diffs_own_order_survives_corroboration(delta: Delta) -> None:
    before = [change.location.canonical for change in delta.changes]
    after = [change.location.canonical for change in corroborate(delta).delta.changes]
    assert after == before


def test_a_unit_only_the_diff_saw_is_disputed_with_a_reason(delta: Delta) -> None:
    metadata = report(Signal.CORPUS_METADATA, claim("AR 2", ChangeType.MODIFIED))
    merged = corroborate(delta, metadata=metadata)
    assert merged.disputed == 3
    reasons = {d.unit.canonical: d.reason for d in merged.report.disagreements}
    assert reasons["AR 4"] == "seen by structural_diff, not by corpus_metadata"
    disagreement = next(d for d in merged.report.disagreements if d.unit.canonical == "AR 4")
    assert disagreement.observed_by == (Signal.STRUCTURAL_DIFF,)
    assert disagreement.absent_from == (Signal.CORPUS_METADATA,)


def test_a_kind_mismatch_is_a_dispute_even_when_both_signals_saw_it(delta: Delta) -> None:
    """The diff says `AR 4` was inserted; a signal that says it was deleted is dissent."""
    metadata = report(
        Signal.CORPUS_METADATA,
        claim("AR 2", ChangeType.MODIFIED),
        claim("AR 3", ChangeType.DELETED),
        claim("AR 4", ChangeType.DELETED),
        claim("AN I", ChangeType.MODIFIED),
    )
    merged = corroborate(delta, metadata=metadata)
    change = next(c for c in merged.delta.changes if c.unit.canonical == "AR 4")
    assert change.signals.corpus_metadata.observed
    assert change.disputed
    disagreement = next(d for d in merged.report.disagreements if d.unit.canonical == "AR 4")
    assert disagreement.reason == "signals disagree on the kind of change"
    assert dict(disagreement.kinds)[Signal.CORPUS_METADATA] == (ChangeType.DELETED,)
    pair = merged.report.agreement_of(Signal.STRUCTURAL_DIFF, Signal.CORPUS_METADATA)
    assert pair is not None
    assert pair.f1 == 1.0  # the *units* agree perfectly; the classification does not
    assert pair.kind_mismatches == 1


def test_a_signal_that_names_no_kind_never_disagrees_about_one(delta: Delta) -> None:
    metadata = report(
        Signal.CORPUS_METADATA,
        claim("AR 2"),
        claim("AR 3"),
        claim("AR 4"),
        claim("AN I"),
    )
    merged = corroborate(delta, metadata=metadata)
    assert merged.disputed == 0


def test_two_signals_that_both_saw_a_unit_in_one_of_several_ways_agree(delta: Delta) -> None:
    """One unit can carry several claims: inserted points beside replaced ones."""
    metadata = report(
        Signal.CORPUS_METADATA,
        claim("AR 2", ChangeType.MODIFIED),
        claim("AR 2 PA 4", ChangeType.INSERTED),
    )
    merged = corroborate(delta, metadata=metadata)
    change = next(c for c in merged.delta.changes if c.unit.canonical == "AR 2")
    assert change.signals.corpus_metadata.change_types == (ChangeType.MODIFIED,)
    assert change.disputed is False


# ----------------------------------------------------------------- three signals


def test_all_three_signals_are_recorded_and_scored_pairwise(delta: Delta) -> None:
    metadata = report(
        Signal.CORPUS_METADATA,
        claim("AR 2", ChangeType.MODIFIED),
        claim("AR 3", ChangeType.DELETED),
        claim("AR 4", ChangeType.INSERTED),
        claim("AN I", ChangeType.MODIFIED),
    )
    instructions = report(
        Signal.INSTRUCTION_PARSE,
        claim("AR 2", ChangeType.MODIFIED),
        claim("AR 3", ChangeType.DELETED),
        claim("AR 4", ChangeType.INSERTED),
    )
    merged = corroborate(delta, metadata=metadata, instructions=instructions)
    assert [item.signal for item in merged.report.signals] == [
        Signal.STRUCTURAL_DIFF,
        Signal.CORPUS_METADATA,
        Signal.INSTRUCTION_PARSE,
    ]
    assert len(merged.report.agreements) == 3
    against_prose = merged.report.agreement_of(Signal.STRUCTURAL_DIFF, Signal.INSTRUCTION_PARSE)
    assert against_prose is not None
    assert against_prose.precision == 0.75
    assert against_prose.recall == 1.0
    # `AN I` is seen by the diff and the metadata but not by the instruction parse.
    assert merged.disputed == 1


def test_a_unit_only_the_instruction_parse_names_is_listed_and_not_appended(
    delta: Delta,
) -> None:
    """One textless signal naming a unit nothing else names is not evidence of a change.

    The unit is published by name in the report instead of shipping as a textless change that
    is disputed against two signals that never heard of it. It still counts in the instruction
    parse's own unit set, so the agreement figures read exactly what that signal claimed.
    """
    instructions = report(
        Signal.INSTRUCTION_PARSE,
        claim("AR 2", ChangeType.MODIFIED),
        claim("AR 9", ChangeType.MODIFIED),
        claim("AR 7", ChangeType.INSERTED),
    )
    merged = corroborate(delta, instructions=instructions)
    assert units(merged.delta) == {"AR 2", "AR 3", "AR 4", "AN I"}
    assert merged.report.instruction_only_units == (
        ProvisionLocation.parse("AR 7"),
        ProvisionLocation.parse("AR 9"),
    )
    assert merged.report.metadata_only_units == ()
    named = {unit.canonical for unit in merged.report.units_of(Signal.INSTRUCTION_PARSE)}
    assert named == {"AR 2", "AR 7", "AR 9"}


def test_a_unit_the_instruction_parse_names_against_silent_metadata_is_listed(
    delta: Delta,
) -> None:
    """Available metadata that does not name the unit is no more a corroboration than none."""
    merged = corroborate(
        delta,
        metadata=report(Signal.CORPUS_METADATA, claim("AR 2", ChangeType.MODIFIED)),
        instructions=report(Signal.INSTRUCTION_PARSE, claim("AR 9", ChangeType.MODIFIED)),
    )
    assert "AR 9" not in units(merged.delta)
    assert merged.report.instruction_only_units == (ProvisionLocation.parse("AR 9"),)


def test_a_unit_the_metadata_also_names_is_still_appended(delta: Delta) -> None:
    """The metadata is the reference set: a unit it names and the diff missed is a dissent."""
    merged = corroborate(
        delta,
        metadata=report(Signal.CORPUS_METADATA, claim("AR 9", ChangeType.MODIFIED)),
        instructions=report(Signal.INSTRUCTION_PARSE, claim("AR 9", ChangeType.MODIFIED)),
    )
    extra = next(c for c in merged.delta.changes if c.unit.canonical == "AR 9")
    assert extra.textless and extra.disputed
    assert extra.signals.instruction_parse.observed
    assert merged.report.metadata_only_units == (ProvisionLocation.parse("AR 9"),)
    assert merged.report.instruction_only_units == ()


def test_a_unit_only_the_metadata_names_is_still_appended_and_disputed(delta: Delta) -> None:
    """With the instruction parse available and silent on it, the metadata's unit still ships."""
    merged = corroborate(
        delta,
        metadata=report(Signal.CORPUS_METADATA, claim("AR 9", ChangeType.MODIFIED)),
        instructions=report(Signal.INSTRUCTION_PARSE, claim("AR 2", ChangeType.MODIFIED)),
    )
    extra = next(c for c in merged.delta.changes if c.unit.canonical == "AR 9")
    assert extra.textless and extra.disputed
    assert extra.signals.instruction_parse.status is SignalStatus.ABSENT
    assert merged.report.instruction_only_units == ()


def test_an_instruction_only_unit_is_in_the_published_payload(delta: Delta) -> None:
    """Not appended is not dropped: the report rides in every entry, and the unit with it."""
    merged = corroborate(
        delta, instructions=report(Signal.INSTRUCTION_PARSE, claim("AR 9", ChangeType.MODIFIED))
    )
    entry = entry_of(merged)
    payload = json.loads(entry.to_json())
    assert payload["corroboration"]["instruction_only_units"] == ["AR 9"]
    read_back = ChangelogEntry.model_validate_json(entry.to_json())
    assert read_back.corroboration is not None
    assert read_back.corroboration.instruction_only_units == (ProvisionLocation.parse("AR 9"),)


def test_an_explicitly_unavailable_signal_takes_no_part_in_the_scores(delta: Delta) -> None:
    merged = corroborate(
        delta,
        metadata=SignalReport.unavailable(Signal.CORPUS_METADATA, note="no metadata published"),
    )
    assert merged.disputed == 0
    assert merged.report.agreements == ()
    change = merged.delta.changes[0]
    assert change.signals.corpus_metadata.detail == "no metadata published"


# ------------------------------------------------------------------ the amending act


def test_a_change_carries_every_act_a_signal_names_as_amending_it(delta: Delta) -> None:
    """Two annotations of one unit by two acts ship as two entries, deduplicated, in order."""
    merged = corroborate(
        delta,
        metadata=report(
            Signal.CORPUS_METADATA,
            claim("AR 2", ChangeType.MODIFIED, amending_act=AMENDER_ONE),
            claim("AR 2", ChangeType.MODIFIED, amending_act=AMENDER_ONE),
            claim("AR 2", ChangeType.MODIFIED, amending_act=AMENDER_TWO),
        ),
    )
    change = next(c for c in merged.delta.changes if c.unit.canonical == "AR 2")
    assert change.amending_acts == (AMENDER_ONE, AMENDER_TWO)


def test_a_change_no_signal_attributes_carries_an_empty_tuple(delta: Delta) -> None:
    """The honest value when nothing names an amender. Never guessed from the diff."""
    merged = corroborate(delta)
    assert all(change.amending_acts == () for change in merged.delta.changes)


def test_an_appended_change_carries_the_amending_act_that_named_its_unit(delta: Delta) -> None:
    """A unit only the metadata saw still ships knowing which act amended it."""
    merged = corroborate(
        delta,
        metadata=report(
            Signal.CORPUS_METADATA,
            claim("AR 9", ChangeType.MODIFIED, amending_act=AMENDER_ONE),
        ),
    )
    appended = next(c for c in merged.delta.changes if c.unit.canonical == "AR 9")
    assert appended.disputed
    assert appended.amending_acts == (AMENDER_ONE,)


# ------------------------------------------------------------------------ groups


def test_a_group_holding_a_changed_unit_confirms_it(delta: Delta) -> None:
    """The signal named the group the unit sits in, which is not silence about the unit."""
    named = claim("AR 2", ChangeType.MODIFIED)
    alone = corroborate(delta, metadata=report(Signal.CORPUS_METADATA, named))
    merged = corroborate(
        delta,
        metadata=report(
            Signal.CORPUS_METADATA,
            named,
            groups=(
                group("G1", "AR 3", "AR 4", source="row 7", in_force=IN_FORCE),
                group("G2", "AR 4", amending_act=AMENDER_ONE),
            ),
        ),
    )
    before = {c.unit.canonical: c.disputed for c in alone.delta.changes}
    after = {c.unit.canonical: c for c in merged.delta.changes}
    assert before["AR 4"] and not after["AR 4"].disputed
    seen = after["AR 4"].signals.corpus_metadata
    assert seen.status is SignalStatus.OBSERVED
    assert seen.detail == "via G1: row 7; via G2"
    assert seen.change_types == ()
    assert after["AR 4"].in_force == IN_FORCE
    assert after["AR 4"].amending_acts == (AMENDER_ONE,)
    assert after["AN I"].disputed, "a unit no group holds is still disputed"


def test_a_group_holding_an_unchanged_unit_lists_it_and_appends_nothing(delta: Delta) -> None:
    held = group("G1", "AR 10", "AR 2", "AR 9", kind=ChangeType.DELETED)
    merged = corroborate(delta, metadata=report(Signal.CORPUS_METADATA, groups=(held,)))
    assert units(merged.delta) == units(delta)
    assert merged.report.group_only_units == (
        ProvisionLocation.parse("AR 9"),
        ProvisionLocation.parse("AR 10"),
    )
    assert merged.report.metadata_only_units == ()
    assert merged.report.units_of(Signal.CORPUS_METADATA) == ()


def test_a_unit_a_claim_names_is_not_listed_as_a_groups(delta: Delta) -> None:
    metadata = report(
        Signal.CORPUS_METADATA, claim("AR 9", ChangeType.MODIFIED), groups=(group("G1", "AR 9"),)
    )
    merged = corroborate(delta, metadata=metadata)
    assert merged.report.metadata_only_units == (ProvisionLocation.parse("AR 9"),)
    assert merged.report.group_only_units == ()


def test_an_unavailable_signals_groups_say_nothing(delta: Delta) -> None:
    silent = SignalReport(
        signal=Signal.CORPUS_METADATA, available=False, groups=(group("G1", "AR 2", "AR 9"),)
    )
    merged = corroborate(delta, metadata=silent)
    assert merged.report.group_only_units == ()
    assert all(
        change.signals.corpus_metadata.status is SignalStatus.UNAVAILABLE
        for change in merged.delta.changes
    )


def test_a_claim_decides_the_kind_over_a_group_on_the_same_unit(delta: Delta) -> None:
    metadata = report(
        Signal.CORPUS_METADATA,
        claim("AR 4", ChangeType.INSERTED, amending_act=AMENDER_TWO),
        groups=(group("G1", "AR 4", kind=ChangeType.DELETED, amending_act=AMENDER_ONE),),
    )
    change = next(
        c for c in corroborate(delta, metadata=metadata).delta.changes if c.unit.canonical == "AR 4"
    )
    assert change.signals.corpus_metadata.change_types == (ChangeType.INSERTED,)
    assert not change.disputed
    assert change.amending_acts == (AMENDER_TWO, AMENDER_ONE)


@pytest.mark.parametrize(
    ("kind", "reason"),
    [(ChangeType.INSERTED, DisputeReason.KIND_MISMATCH), (None, None)],
)
def test_only_a_group_that_states_a_kind_can_mismatch(
    delta: Delta, kind: ChangeType | None, reason: DisputeReason | None
) -> None:
    metadata = report(Signal.CORPUS_METADATA, groups=(group("G1", "AR 2", kind=kind),))
    merged = corroborate(delta, metadata=metadata)
    change = next(c for c in merged.delta.changes if c.unit.canonical == "AR 2")
    assert change.dispute_reason is reason
    pair = merged.report.agreement_of(Signal.STRUCTURAL_DIFF, Signal.CORPUS_METADATA)
    assert pair is not None and pair.kind_mismatches == 0


def test_a_group_cannot_raise_a_score(delta: Delta) -> None:
    """The figures are those of the same signals with the grouped units taken out."""
    claims = (claim("AR 2", ChangeType.MODIFIED), claim("AR 9", ChangeType.MODIFIED))
    instructions = report(Signal.INSTRUCTION_PARSE, claim("AR 2"), claim("AR 3"))
    merged = corroborate(
        delta,
        metadata=report(
            Signal.CORPUS_METADATA, *claims, groups=(group("G1", *sorted(units(delta)), "AR 8"),)
        ),
        instructions=instructions,
    )
    without = delta.model_copy(
        update={"changes": tuple(c for c in delta.changes if c.unit.canonical == "AR 2")}
    )
    expected = corroborate(
        without,
        metadata=report(Signal.CORPUS_METADATA, *claims),
        instructions=report(Signal.INSTRUCTION_PARSE, claim("AR 2")),
    )
    for right, confirmed in ((Signal.STRUCTURAL_DIFF, 3), (Signal.INSTRUCTION_PARSE, 1)):
        ends = (
            (right, Signal.CORPUS_METADATA)
            if right is Signal.STRUCTURAL_DIFF
            else (Signal.CORPUS_METADATA, right)
        )
        scored, plain = merged.report.agreement_of(*ends), expected.report.agreement_of(*ends)
        assert scored is not None and plain is not None
        assert plain.group_confirmed == 0
        assert scored == plain.model_copy(update={"group_confirmed": confirmed})


def test_a_stored_entry_keeps_its_groups_through_a_second_merge(delta: Delta) -> None:
    """A repair that lost the groups would raise every dispute they had settled."""
    merged = corroborate(
        delta,
        metadata=report(
            Signal.CORPUS_METADATA,
            claim("AR 2", ChangeType.MODIFIED),
            groups=(group("G1", "AR 3", "AR 4", "AR 9", "AN I", source="row 7"),),
        ),
    )
    assert merged.disputed == 0
    entry = entry_of(merged)
    stored = ChangelogEntry.model_validate_json(entry.to_json())
    assert stored == entry
    result = remerge(
        RepairTarget(path=Path("changes/v2.json"), entry=stored),
        metadata=signals_of(stored),
        instructions=instructions_of(stored),
    )
    assert result.entry is None and result.repaired == 0


@pytest.mark.parametrize("version", ["1.0", "1.1", "1.2", "1.3"])
def test_a_document_written_before_groups_existed_still_reads(delta: Delta, version: str) -> None:
    metadata = report(Signal.CORPUS_METADATA, claim("AR 2", ChangeType.MODIFIED))
    entry = entry_of(corroborate(delta, metadata=metadata))
    payload = json.loads(entry.to_json())
    payload["schema_version"] = version
    stored = payload["corroboration"]
    del stored["group_only_units"]
    for signal in stored["signals"]:
        del signal["groups"]
    for pair in stored["agreements"]:
        del pair["group_confirmed"]
    read = ChangelogEntry.model_validate(payload)
    assert read.schema_version == version
    assert read.corroboration == entry.corroboration


# ------------------------------------------------------------- the published claims


def test_the_report_publishes_each_signals_claims_at_the_depth_they_were_made(
    delta: Delta,
) -> None:
    """The corpus annotates sub-provisions, and the report publishes them at that depth."""
    merged = corroborate(
        delta,
        metadata=report(
            Signal.CORPUS_METADATA,
            claim("AR 2 PA 1", ChangeType.MODIFIED, amending_act=AMENDER_ONE),
        ),
    )
    published = next(
        item for item in merged.report.signals if item.signal is Signal.CORPUS_METADATA
    )
    assert published.units == (ProvisionLocation.parse("AR 2"),)
    assert [c.location.canonical for c in published.claims] == ["AR 2 PA 1"]
    assert published.claims[0].amending_act == AMENDER_ONE


def test_the_structural_diff_publishes_no_claims_because_it_publishes_the_changes(
    delta: Delta,
) -> None:
    """Its claims would be a second copy of the delta, which is the thing to avoid."""
    merged = corroborate(delta)
    diff = next(item for item in merged.report.signals if item.signal is Signal.STRUCTURAL_DIFF)
    assert diff.claims == ()
    assert diff.units


# ---------------------------------------------------------------------- the metric


@pytest.mark.parametrize(
    ("left", "right", "expected"),
    [
        (("AR 1", "AR 2"), ("AR 1", "AR 2"), (1.0, 1.0, 1.0)),
        (("AR 1",), ("AR 1", "AR 2"), (1.0, 0.5)),
        ((), (), (1.0, 1.0, 1.0)),
        ((), ("AR 1",), (1.0, 0.0, 0.0)),
    ],
)
def test_agreement_is_directional_and_defined_on_empty_sets(
    left: tuple[str, ...], right: tuple[str, ...], expected: tuple[float, ...]
) -> None:
    def side(signal: Signal, names: tuple[str, ...]) -> SignalUnits:
        return SignalUnits(
            signal=signal, units=tuple(ProvisionLocation.parse(name) for name in names)
        )

    scored = agreement(side(Signal.STRUCTURAL_DIFF, left), side(Signal.CORPUS_METADATA, right))
    assert scored.precision == expected[0]
    assert scored.recall == expected[1]


def test_the_merged_delta_is_byte_stable(delta: Delta) -> None:
    """Changelogs are diffed in git, so two runs must serialise identically."""
    metadata = report(Signal.CORPUS_METADATA, claim("AR 9", ChangeType.MODIFIED))
    first = corroborate(delta, metadata=metadata)
    second = corroborate(delta, metadata=metadata)
    assert first.model_dump_json() == second.model_dump_json()
