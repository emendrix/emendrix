"""How far two signals agree on which units changed, scored pairwise at the unit of change.

**Precision and recall are directional and say so.** `precision` is of `left` against `right`:
of the units the left signal named, the share the right signal also named. Nothing here calls
either signal correct.

**A group cannot raise a score.** A unit one of the two signals names only through a group is
left out of both sides of the pairing and counted apart.

Core types only, no corpus anywhere: this runs unchanged on the toy corpus.
"""

from __future__ import annotations

from itertools import combinations
from typing import Self

from pydantic import BaseModel, ConfigDict, Field

from emendrix.core import (
    Change,
    ChangeType,
    Delta,
    GroupClaim,
    ProvisionLocation,
    Signal,
    SignalClaim,
    SignalReport,
    comparable_kind,
)

__all__ = ["SignalAgreement", "SignalUnits", "agreement", "agreements_of", "pairs"]


class SignalUnits(BaseModel):
    """One signal's verdict: the top-level units it named, and the claims behind them.

    `units` is the comparison surface, deduplicated to top level, and it is what every
    agreement figure is computed over. `claims` is what the signal actually said, at the depth
    it said it, kept because a corpus that annotates `AR 5 PA 1 ALN 1 PTA (bb)` is saying
    something the unit-level comparison throws away. The structural diff carries no claims: it
    produces the changes themselves, so a copy here would be a second delta. `groups` is what the
    signal named only as a group; its members are not in `units` unless a claim names them too.
    """

    model_config = ConfigDict(frozen=True)

    signal: Signal
    available: bool = True
    units: tuple[ProvisionLocation, ...] = ()
    note: str | None = None
    claims: tuple[SignalClaim, ...] = Field(
        default=(),
        description="What this signal claimed, at the depth it claimed it. Empty for the diff.",
    )
    groups: tuple[GroupClaim, ...] = Field(
        default=(),
        description="Named groups of units this signal says changed, each with its members. A "
        "group confirms a changed member and is never a claim about each one.",
    )

    @property
    def count(self) -> int:
        return len(self.units)

    @property
    def group_only(self) -> frozenset[str]:
        """Canonical units some group holds and no claim names."""
        held = {member.canonical for group in self.groups for member in group.members}
        return frozenset(held - {unit.canonical for unit in self.units})

    @classmethod
    def of(cls, report: SignalReport) -> Self:
        return cls(
            signal=report.signal,
            available=report.available,
            units=report.units,
            note=report.note,
            claims=report.claims,
            groups=report.groups,
        )


class SignalAgreement(BaseModel):
    """How far two signals agree on which units changed. Directional: see the module docstring."""

    model_config = ConfigDict(frozen=True)

    left: Signal
    right: Signal
    left_units: int = Field(ge=0)
    right_units: int = Field(ge=0)
    shared: int = Field(ge=0)
    precision: float = Field(ge=0.0, le=1.0, description="Share of `left`'s units `right` names.")
    recall: float = Field(ge=0.0, le=1.0, description="Share of `right`'s units `left` names.")
    f1: float = Field(ge=0.0, le=1.0)
    kind_mismatches: int = Field(
        default=0, ge=0, description="Shared units the two signals classify differently."
    )
    group_confirmed: int = Field(
        default=0,
        ge=0,
        description="Units left out of every other figure here, because one of the two signals "
        "names them only through a group.",
    )


def agreement(
    left: SignalUnits, right: SignalUnits, *, kind_mismatches: int = 0
) -> SignalAgreement:
    """Pairwise precision, recall and F1 of `left` against `right`, at unit granularity.

    Two empty sets agree perfectly, because a version pair where nothing changed is not a
    failure, and one empty set against a non-empty one scores zero, which is the honest reading.

    A unit either signal names only through a group is taken out of both sides and counted in
    `group_confirmed`: a group agrees with whatever it holds, so scoring it would inflate both.
    """
    left_named = {unit.canonical for unit in left.units}
    right_named = {unit.canonical for unit in right.units}
    grouped = left.group_only | right.group_only
    left_units, right_units = left_named - grouped, right_named - grouped
    shared = len(left_units & right_units)
    precision = 1.0 if not left_units else shared / len(left_units)
    recall = 1.0 if not right_units else shared / len(right_units)
    total = precision + recall
    return SignalAgreement(
        left=left.signal,
        right=right.signal,
        left_units=len(left_units),
        right_units=len(right_units),
        shared=shared,
        precision=precision,
        recall=recall,
        f1=0.0 if total == 0 else 2 * precision * recall / total,
        kind_mismatches=kind_mismatches,
        group_confirmed=len((left_named | right_named) & grouped),
    )


def pairs(available: tuple[SignalUnits, ...]) -> list[tuple[SignalUnits, SignalUnits]]:
    """Every ordered pair of available signals, in the fixed order `Signal` declares."""
    return [
        (left, right)
        for left, right in combinations(available, 2)
        if left.available and right.available
    ]


def agreements_of(
    sets: tuple[SignalUnits, ...],
    delta: Delta,
    kinds: dict[Signal, dict[str, frozenset[ChangeType]]],
) -> list[SignalAgreement]:
    """Every pair of available signals scored, with the kinds they differ on counted."""
    found: list[SignalAgreement] = []
    for left, right in pairs(sets):
        grouped = left.group_only | right.group_only
        mismatches = sum(
            1
            for change in delta.changes
            if change.unit.canonical not in grouped
            and _both_observed(change, left.signal, right.signal)
            and not _kinds(change, left.signal, kinds) & _kinds(change, right.signal, kinds)
        )
        found.append(agreement(left, right, kind_mismatches=mismatches))
    return found


def _kinds(
    change: Change, signal: Signal, kinds: dict[Signal, dict[str, frozenset[ChangeType]]]
) -> frozenset[ChangeType]:
    if signal is Signal.STRUCTURAL_DIFF:
        return frozenset({comparable_kind(change.change_type)})
    return kinds[signal].get(change.unit.canonical) or frozenset()


def _both_observed(change: Change, left: Signal, right: Signal) -> bool:
    verdicts = dict(change.signals.observations)
    return all(verdicts[signal].observed for signal in (left, right))
