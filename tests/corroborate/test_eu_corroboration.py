"""Three-way corroboration over the pinned EU transitions: the headline claim, measured.

The structural diff was also measured against the corpus metadata by a standalone script on
2026-08-05 (`scripts/validation/`). This reproduces that a second way through the shipped
code, and adds the third signal: the amending act's own instructions. **If one of these
numbers moves, that is a finding to explain, not a test to update.**

The REACH row is the interesting one and is deliberately not curated out: it is the blanket
amendment where the reference set is the incomplete signal and the diff is right.
"""

from __future__ import annotations

from datetime import date

import pytest

from emendrix.core import ActId, Delta, ProvisionLocation, Signal, SignalReport, SignalStatus
from emendrix.corroborate import Corroboration, corroborate
from emendrix.diff import compute_delta
from emendrix.eu.cellar import CellarClient
from emendrix.eu.formex import parse_act
from emendrix.eu.identifiers import Celex, act_id
from emendrix.eu.instructions import instruction_signal, parse_instructions
from emendrix.eu.modmeta import metadata_signal, parse_branch_modifications
from eu_pins import (
    AI_ACT,
    AI_ACT_V2,
    CLP,
    DIGITAL_OMNIBUS,
    MDR,
    MDR_POSTPONEMENT,
    MDR_V1,
    MDR_V2,
    REACH,
    REACH_2008,
    REACH_2009,
    package,
)

AI_ACT_OJ = AI_ACT
"""The act as published in the OJ is its own version tag (`eu/identifiers.py`)."""


def delta(client: CellarClient, celex: str, before: str, after: str) -> Delta:
    return compute_delta(
        parse_act(package(client, celex, before)).tree,
        parse_act(package(client, celex, after)).tree,
    )


def metadata(client: CellarClient, celex: str, after: date | None, until: date) -> SignalReport:
    """The annotations whose `START_OF_VALIDITY` falls in this version pair's window."""
    notice = parse_branch_modifications(client.branch_notice(Celex.parse(celex)))
    return metadata_signal(notice.between(after, until))


def instructions(
    client: CellarClient,
    amender: str,
    amended: ActId,
    *,
    window: tuple[date | None, date] | None = None,
) -> SignalReport:
    """The third signal, optionally scoped to the consolidation window the pair covers."""
    parsed = parse_instructions(package(client, amender, amender))
    return instruction_signal(parsed, amended, window=window)


@pytest.fixture
def ai_act(client: CellarClient) -> Corroboration:
    return corroborate(
        delta(client, AI_ACT, AI_ACT_OJ, AI_ACT_V2),
        metadata=metadata(client, AI_ACT, None, date(2026, 7, 27)),
        instructions=instructions(client, DIGITAL_OMNIBUS, act_id(Celex.parse(AI_ACT))),
    )


@pytest.fixture
def mdr(client: CellarClient) -> Corroboration:
    return corroborate(
        delta(client, MDR, MDR_V1, MDR_V2),
        metadata=metadata(client, MDR, date(2017, 5, 5), date(2020, 4, 24)),
        instructions=instructions(client, MDR_POSTPONEMENT, act_id(Celex.parse(MDR))),
    )


@pytest.fixture
def reach(client: CellarClient) -> Corroboration:
    """The CLP transition. Its amending act is 3.3 MB of Formex and is deliberately unpinned,
    so the third signal is `UNAVAILABLE` here, which is not the same as dissent."""
    return corroborate(
        delta(client, REACH, REACH_2008, REACH_2009),
        metadata=metadata(client, REACH, date(2008, 10, 12), date(2009, 1, 20)),
        instructions=SignalReport.unavailable(
            Signal.INSTRUCTION_PARSE, note=f"{CLP} is not pinned: 3.3 MB of Formex"
        ),
    )


# ------------------------------------------------------------------- the flagship


def test_all_three_signals_agree_completely_on_the_flagship(ai_act: Corroboration) -> None:
    """The flagship's F1 = 1.000, now three-way and at unit granularity, annexes included."""
    for pair in ai_act.report.agreements:
        assert (pair.precision, pair.recall, pair.f1) == (1.0, 1.0, 1.0), pair
        assert pair.kind_mismatches == 0
    assert len(ai_act.report.agreements) == 3
    assert [item.count for item in ai_act.report.signals] == [45, 45, 45]


def test_nothing_on_the_flagship_ships_disputed(ai_act: Corroboration) -> None:
    assert ai_act.disputed == 0
    assert ai_act.report.disagreements == ()
    assert ai_act.report.metadata_only_units == ()
    assert len(ai_act.delta.changes) == 45


def test_every_flagship_change_carries_the_metadata_clock(ai_act: Corroboration) -> None:
    """Clock 1: `START_OF_VALIDITY` is where `in_force` comes from, on every change."""
    assert {change.in_force for change in ai_act.delta.changes} == {date(2026, 7, 27)}


def test_every_flagship_change_records_all_three_verdicts(ai_act: Corroboration) -> None:
    for change in ai_act.delta.changes:
        for _, seen in change.signals.observations:
            assert seen.status is SignalStatus.OBSERVED
        assert change.signals.observed_by == (
            Signal.STRUCTURAL_DIFF,
            Signal.CORPUS_METADATA,
            Signal.INSTRUCTION_PARSE,
        )


def test_the_flagship_insertions_are_insertions_to_all_three_signals(
    ai_act: Corroboration,
) -> None:
    """`4a`, `60a`, `75a` to `75d` and `AN XIV`, classified the same way by three sources."""
    inserted = {
        change.unit.canonical
        for change in ai_act.delta.changes
        if change.signals.corpus_metadata.change_types == ("INSERTED",)
    }
    assert inserted == {"AR 4a", "AR 60a", "AR 75a", "AR 75b", "AR 75c", "AR 75d", "AN XIV"}


# ------------------------------------------------------------------ a second act


def test_the_mdr_postponement_agrees_three_ways_as_well(mdr: Corroboration) -> None:
    """The MDR row, with the third signal added: 9 units, no dissent, one date."""
    assert [item.count for item in mdr.report.signals] == [9, 9, 9]
    for pair in mdr.report.agreements:
        assert (pair.precision, pair.recall, pair.f1) == (1.0, 1.0, 1.0), pair
    assert mdr.disputed == 0
    assert {change.in_force for change in mdr.delta.changes} == {date(2020, 4, 24)}


def test_every_mdr_change_names_the_act_that_postponed_it(mdr: Corroboration) -> None:
    """The one amender of this transition is Regulation (EU) 2020/561, structured not parsed.

    Both signals name it: the branch notice's annotations and the amending act's own
    instructions. `ActId` hashes on `(corpus, key)`, so it appears once per change.
    """
    expected = (ActId(corpus="eu", key=MDR_POSTPONEMENT),)
    assert all(change.amending_acts == expected for change in mdr.delta.changes)


def test_a_deferral_is_not_a_disagreement_with_a_replacement(mdr: Corroboration) -> None:
    """`DEFERRED` refines `MODIFIED`; the metadata's `R` is not dissenting from it."""
    deferred = [c for c in mdr.delta.changes if c.change_type.value == "DEFERRED"]
    assert len(deferred) == 6
    assert all(not change.disputed for change in deferred)
    assert all(change.signals.corpus_metadata.change_types == ("MODIFIED",) for change in deferred)


# ------------------------------------------------- the reference set being wrong


def test_the_blanket_amendment_disagrees_and_ships_the_disagreement(
    reach: Corroboration,
) -> None:
    """CELLAR annotates "throughout the text" once and does not enumerate where it lands.

    The diff finds 45 units, the annotations name 8. That is a defect in the *reference* set,
    and the corroborator's job is to publish it, not to resolve it.

    Until 2026-10-08 the annotations named 9 units and this read R 0.889 / F1 0.327: the ninth
    was `TIT XI`, a title, which is now counted as a container rather than claimed as a unit. The
    metadata names the same 8 articles and annexes either way, so recall reaching 1.000 is the
    right-hand side losing a key that could never be a unit, not the reference set improving.
    """
    pair = reach.report.agreement_of(Signal.STRUCTURAL_DIFF, Signal.CORPUS_METADATA)
    assert pair is not None
    assert (pair.left_units, pair.right_units, pair.shared) == (45, 8, 8)
    assert round(pair.precision, 3) == 0.178
    assert round(pair.recall, 3) == 1.000
    assert round(pair.f1, 3) == 0.302
    assert pair.kind_mismatches == 0


def test_nothing_is_dropped_when_the_signals_disagree(reach: Corroboration) -> None:
    """37 units only the diff saw, none only the metadata named: 37 disputed, 0 lost.

    Until 2026-10-08 this read 41 changes and 33 disputed. The one unit only the metadata named
    was `TIT XI`, a title, which no structural diff can key; it is counted in the metadata
    note now, not appended as a textless change. The five articles under it are among the 37
    the diff alone saw.
    """
    # Five of them are Articles 112 to 116, which the newer document marks as deleted.
    assert len(reach.delta.changes) == 45
    assert reach.disputed == 37
    assert len(reach.report.disagreements) == 37


def test_a_title_the_metadata_names_is_counted_not_shipped_as_a_change(
    reach: Corroboration,
) -> None:
    """`TIT XI` is a title, not an article or an annex, so it is not a unit of change.

    Until 2026-10-08 it shipped as a metadata-only change: a location, a kind, no text, and
    `disputed`, against a structural diff that can never key a title. It is counted now, in the
    metadata signal's own note, so a reader still sees that the corpus spoke about a title in
    this window; the articles under it are not resolved from it, and that is a counted gap.
    """
    assert reach.report.metadata_only_units == ()
    assert ProvisionLocation.parse("TIT XI") not in {c.unit for c in reach.delta.changes}
    metadata = next(item for item in reach.report.signals if item.signal is Signal.CORPUS_METADATA)
    assert metadata.note == (
        "1 annotations named a part, chapter, title or recital and are not counted as units"
    )


def test_an_unpinned_amending_act_is_silence_not_dissent(reach: Corroboration) -> None:
    """Only one pair is scored, because only two signals were computable."""
    assert len(reach.report.agreements) == 1
    for change in reach.delta.changes:
        assert change.signals.instruction_parse.status is SignalStatus.UNAVAILABLE


# ---------------------------------------- an instruction the window has not reached


MDR_2024_AMENDER = "32024R1860"
"""The MDR's 2024 amender. Its Article 3 defers one of its own points by name: *"Article 1,
point (1) \u2026 shall apply from 10 January 2025"*, which is the instruction that creates
Article 10a."""

MDR_2023 = "02017R0745-20230320"
MDR_2024 = "02017R0745-20240709"


def mdr_2024(client: CellarClient, *, scoped: bool) -> Corroboration:
    """The MDR's 2023 to 2024 transition, with and without the window on the third signal."""
    window = (date(2023, 3, 20), date(2024, 7, 9))
    return corroborate(
        delta(client, MDR, MDR_2023, MDR_2024),
        metadata=metadata(client, MDR, *window),
        instructions=instructions(
            client, MDR_2024_AMENDER, act_id(Celex.parse(MDR)), window=window if scoped else None
        ),
    )


def test_an_instruction_dated_past_the_window_is_not_claimed_in_it(
    client: CellarClient,
) -> None:
    """Article 10a is ordered into existence from 10 January 2025 and is not in the text of
    9 July 2024. Read whole, the amending act still names it here: a unit with no text on
    either side, which two signals had never heard of. Scoped, the transition agrees three ways
    over its five units.

    Unscoped, it was a textless change shipped `disputed` until 2026-10-08. Since then a unit
    only the instruction parse names is listed in the report by name and not appended as a
    change, so the unscoped reading holds five changes and no dispute: the same claim, published
    in the report rather than in the change list, not the window having become unnecessary.
    """
    unscoped = mdr_2024(client, scoped=False)
    assert unscoped.report.instruction_only_units == (ProvisionLocation.parse("AR 10a"),)
    assert not any(change.textless for change in unscoped.delta.changes)
    assert unscoped.disputed == 0

    scoped = mdr_2024(client, scoped=True)
    assert [item.count for item in scoped.report.signals] == [5, 5, 5]
    assert len(scoped.delta.changes) == 5
    assert scoped.disputed == 0
    assert scoped.report.disagreements == ()


def test_the_units_the_window_keeps_are_the_ones_the_diff_found(client: CellarClient) -> None:
    """Nothing but the deferred unit left. Scoping answers *when*, never *whether*: the five
    that stay are the five the other two signals name, and they are untouched by it."""
    scoped = mdr_2024(client, scoped=True)
    named = {unit.canonical for unit in scoped.report.units_of(Signal.INSTRUCTION_PARSE)}
    assert named == {"AR 34", "AR 78", "AR 120", "AR 122", "AR 123"}
    assert named == {unit.canonical for unit in scoped.report.units_of(Signal.STRUCTURAL_DIFF)}


# ------------------------------------------------------------------- determinism


def test_the_corroborated_flagship_is_byte_stable(client: CellarClient) -> None:
    computed = delta(client, AI_ACT, AI_ACT_OJ, AI_ACT_V2)
    signal = metadata(client, AI_ACT, None, date(2026, 7, 27))
    assert (
        corroborate(computed, metadata=signal).model_dump_json()
        == corroborate(computed, metadata=signal).model_dump_json()
    )
