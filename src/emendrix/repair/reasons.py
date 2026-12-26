"""The rewording repair: one retired reason for an unknown application date, replaced.

Entries published before 2026-12-26 say of every inserted provision that the law states its
application date in prose. This puts the sentence the diff writes today in its place. The answer
stays `unknown`: no date is read here, and no text, verdict or explanation moves.

Core types and the committed document. No corpus, no clock, no network, no model.
"""

from __future__ import annotations

from typing import Final

from emendrix.core import ApplicabilityUnknown
from emendrix.diff import INSERTED_REASON
from emendrix.graph.report import EmittedChange
from emendrix.repair.entry import RepairResult, RepairTarget, delta_of, moved, rebuild

__all__ = ["KIND", "RETIRED", "needs", "repair"]

KIND: Final = "reasons"
"""What this repair is called, on the command line and in the record it writes."""

RETIRED: Final = "an inserted provision states its own application date only in prose"
"""Retired because it claimed something about texts that nobody had read for it."""


def _selected(item: EmittedChange) -> bool:
    """The retired sentence exactly, so no other reason can be taken for it."""
    applies = item.change.applies_from
    return isinstance(applies, ApplicabilityUnknown) and applies.reason == RETIRED


def _reworded(item: EmittedChange) -> EmittedChange:
    unknown = ApplicabilityUnknown(reason=INSERTED_REASON)
    change = item.change.model_copy(update={"applies_from": unknown})
    return item.model_copy(update={"change": change})


def needs(target: RepairTarget) -> bool:
    return any(_selected(item) for item in target.entry.changes)


def repair(target: RepairTarget) -> RepairResult:
    """One entry with the retired reason replaced wherever it stands."""
    entry = target.entry
    count = sum(_selected(item) for item in entry.changes)
    changes = tuple(_reworded(item) if _selected(item) else item for item in entry.changes)
    rebuilt = rebuild(
        entry, delta=delta_of(entry), corroboration=entry.corroboration, changes=changes
    )
    return RepairResult(
        target=target,
        addressed=count,
        repaired=count,
        entry=rebuilt if moved(entry, rebuilt) else None,
    )
