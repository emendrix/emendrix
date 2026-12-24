"""What corroboration measured: per-signal unit sets, pairwise agreement, disagreements.

The report is the object the eval harness scores and the changelog surfaces, and it exists so
that a claim about agreement between the signals is a number somebody can check rather than a
sentence. Everything in it is at the unit of change, the top-level provision, because that is
the granularity the two location vocabularies agree on and the one the headline metric is
stated at.

The pairwise scores are computed next door in `agreement.py`, and nothing here or there calls a
signal correct. Where the structural diff names 40 units and the corpus metadata names 9,
it is the metadata that is incomplete, and the report's job is to publish the disagreement
rather than to resolve it. Both counts are asserted in
`tests/corroborate/test_eu_corroboration.py`.

Core types only, no corpus anywhere: this runs unchanged on the toy corpus.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from emendrix.core import (
    ActId,
    ChangeType,
    Delta,
    ProvisionLocation,
    Signal,
    SignalReport,
    SignalStatus,
    VersionId,
)
from emendrix.corroborate.agreement import (
    SignalAgreement,
    SignalUnits,
    agreement,
    agreements_of,
)

__all__ = [
    "CorroborationReport",
    "Disagreement",
    "SignalAgreement",
    "SignalUnits",
    "agreement",
    "report_of",
]


class Disagreement(BaseModel):
    """One unit the signals do not agree about, and what the disagreement is.

    Never a defect of the diff by construction: it is a defect of *something*, and which one
    is a finding for the eval harness to argue, not for this module to assume.
    """

    model_config = ConfigDict(frozen=True)

    unit: ProvisionLocation
    reason: str
    observed_by: tuple[Signal, ...] = ()
    absent_from: tuple[Signal, ...] = ()
    kinds: tuple[tuple[Signal, tuple[ChangeType, ...]], ...] = ()


class CorroborationReport(BaseModel):
    """The measured result of merging three signals over one pair of versions."""

    model_config = ConfigDict(frozen=True)

    act: ActId
    from_version: VersionId
    to_version: VersionId
    signals: tuple[SignalUnits, ...] = ()
    agreements: tuple[SignalAgreement, ...] = ()
    disagreements: tuple[Disagreement, ...] = ()
    metadata_only_units: tuple[ProvisionLocation, ...] = Field(
        default=(),
        description="Units the structural diff did not name, shipped as textless changes "
        "because the corpus metadata named them.",
    )
    instruction_only_units: tuple[ProvisionLocation, ...] = Field(
        default=(),
        description="Units only the instruction parse named; published here and not appended "
        "as changes, because one signal that carries no text naming a unit no other signal "
        "names is not evidence of a change in this consolidation.",
    )
    group_only_units: tuple[ProvisionLocation, ...] = Field(
        default=(),
        description="Units a signal names only as members of a group, that the structural diff "
        "did not name; published here and never appended as changes, because a group confirms a "
        "change and is not evidence of one in each member.",
    )

    @property
    def disputed_units(self) -> int:
        return len(self.disagreements)

    def units_of(self, signal: Signal) -> tuple[ProvisionLocation, ...]:
        return next((item.units for item in self.signals if item.signal is signal), ())

    def agreement_of(self, left: Signal, right: Signal) -> SignalAgreement | None:
        return next(
            (item for item in self.agreements if item.left is left and item.right is right), None
        )


def report_of(
    delta: Delta,
    others: tuple[SignalReport, ...],
    kinds: dict[Signal, dict[str, frozenset[ChangeType]]],
    *,
    instruction_only: tuple[ProvisionLocation, ...] = (),
) -> CorroborationReport:
    """Measure an already-merged delta: who saw what, how far they agree, and where they do not.

    Read off `Change.signals`, so the report cannot drift from what the delta actually ships.
    `instruction_only` is the one thing the delta cannot say, because those units are not in it.
    """
    diff_units = SignalUnits(
        signal=Signal.STRUCTURAL_DIFF,
        units=tuple(
            sorted(
                {
                    change.unit.canonical: change.unit
                    for change in delta.changes
                    if change.signals.structural_diff.observed
                }.values(),
                key=lambda unit: unit.sort_key,
            )
        ),
    )
    sets = (diff_units, *(SignalUnits.of(report) for report in others))
    return CorroborationReport(
        act=delta.act,
        from_version=delta.from_version,
        to_version=delta.to_version,
        signals=sets,
        agreements=tuple(agreements_of(sets, delta, kinds)),
        disagreements=tuple(_disagreements(delta)),
        metadata_only_units=tuple(
            change.unit
            for change in delta.changes
            if change.signals.structural_diff.status is SignalStatus.ABSENT
        ),
        instruction_only_units=instruction_only,
        group_only_units=_group_only(others, diff_units),
    )


def _group_only(
    others: tuple[SignalReport, ...], diff_units: SignalUnits
) -> tuple[ProvisionLocation, ...]:
    found = {unit.canonical for unit in diff_units.units}
    listed = {
        unit.canonical: unit
        for report in others
        if report.available
        for unit in report.grouped_units
        if unit.canonical not in found
    }
    return tuple(sorted(listed.values(), key=lambda unit: unit.sort_key))


def _disagreements(delta: Delta) -> list[Disagreement]:
    found: list[Disagreement] = []
    for change in delta.changes:
        if not change.disputed:
            continue
        observations = change.signals.observations
        observed = tuple(signal for signal, seen in observations if seen.observed)
        absent = tuple(
            signal for signal, seen in observations if seen.status is SignalStatus.ABSENT
        )
        kinds = tuple(
            (signal, seen.change_types) for signal, seen in observations if seen.change_types
        )
        found.append(
            Disagreement(
                unit=change.unit,
                reason=_reason(observed, absent),
                observed_by=observed,
                absent_from=absent,
                kinds=kinds,
            )
        )
    return found


def _reason(observed: tuple[Signal, ...], absent: tuple[Signal, ...]) -> str:
    if absent:
        seen = ", ".join(signal.value for signal in observed) or "no signal"
        missed = ", ".join(signal.value for signal in absent)
        return f"seen by {seen}, not by {missed}"
    return "signals disagree on the kind of change"
