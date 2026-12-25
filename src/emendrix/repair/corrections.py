"""The label saying a change was only a correction, put on entries published before it existed.

The two published versions are read for their edit marks, never for their text: no text is
re-parsed, no signal is asked for and no explanation moves. The label is set, changed or
withdrawn to what the loop would write today, and an entry it already matches is not written.

Core types and the committed document. The reader of the marks is handed in.
"""

from __future__ import annotations

from emendrix.core import CorrectionSource, Delta, with_corrections
from emendrix.output import ChangelogEntry
from emendrix.repair.entry import RepairResult, RepairTarget, moved, rebuild

__all__ = ["KIND", "keep_corrections", "needs", "repair"]

KIND = "corrections"
"""What this repair is called, on the command line and in the record it writes."""


def needs(target: RepairTarget) -> bool:
    """Every entry with a change that carries text on both sides; nothing else can be one."""
    changes = (item.change for item in target.entry.changes)
    return any(change.before is not None and change.after is not None for change in changes)


def repair(target: RepairTarget, *, source: CorrectionSource) -> RepairResult:
    """One entry with every `corrected_by` as its two versions mark it today."""
    entry = target.entry
    found = source.corrections_for(entry.act, entry.from_version, entry.to_version)
    delta = with_corrections(_shipped(entry), found)
    changes = tuple(
        item.model_copy(update={"change": change})
        for item, change in zip(entry.changes, delta.changes, strict=True)
    )
    rebuilt = rebuild(entry, delta=delta, corroboration=entry.corroboration, changes=changes)
    addressed = len(entry.changes)
    if not moved(entry, rebuilt):
        return RepairResult(target=target, addressed=addressed)
    detail = tuple(
        f"{new.unit.canonical}: {', '.join(new.corrected_by) or 'no longer a correction'}"
        for item, new in zip(entry.changes, delta.changes, strict=True)
        if item.change.corrected_by != new.corrected_by
    )
    return RepairResult(
        target=target, addressed=addressed, repaired=len(detail), entry=rebuilt, detail=detail
    )


def keep_corrections(entry: ChangelogEntry, delta: Delta) -> Delta:
    """`delta` with the labels `entry` was published with, for a repair that rebuilds changes.

    A change that a signal now puts down to an amending act loses its label, by the rule that
    sets one.
    """
    kept = {item.change.unit: item.change.corrected_by for item in entry.changes}
    return with_corrections(delta, kept)


def _shipped(entry: ChangelogEntry) -> Delta:
    return Delta(
        act=entry.act,
        from_version=entry.from_version,
        to_version=entry.to_version,
        changes=tuple(item.change for item in entry.changes),
        unchanged_units=entry.summary.unchanged_units,
    )
