"""Both second opinions asked for again, for entries published under an older reading of them.

A signal can name more than one unit at a time: a range, a division of the act, a unit in an
older spelling. What such a name covers is read from the act's own structure, and the committed
claims leave out every name that was not itself a unit, so the payload alone cannot be brought up
to date. Neither can it say which instructions of the amending act went unread. This repair asks
the loop's own signal source again and merges over the entry's stored changes, so no text is
re-read and every explanation is carried over.

**An entry is touched only where the source still says what it said at publication.** The source's
document is a listing that grows, and a repair must not bring in what was added to it since. The
published claims are held against the source's reading *before* anything is resolved, because that
is the reading they were written from. A claim only the resolved reading holds is accepted too,
which is what an entry written or repaired since then carries. The instruction signal is not held
against publication, because correcting how it was read is part of what this repair is for.

**A signal that took no part at publication is not added.** Adding one is not correcting one.

Core types and the committed document. The source and the normaliser are handed in.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from emendrix.core import ActId, Change, SignalClaim, SignalReport, VersionId
from emendrix.corroborate.sources import SignalSource
from emendrix.output import ChangelogEntry
from emendrix.repair.corroborate import instructions_of, remerge, signals_of
from emendrix.repair.entry import RepairResult, RepairTarget, changes_by_unit
from emendrix.repair.signals import Normaliser

__all__ = ["KIND", "PlacesReport", "PlacesSource", "needs", "repair", "report_of"]

KIND = "places"
"""What this repair is called, on the command line and in the record it writes."""


class PlacesSource(SignalSource, Protocol):
    """The loop's signal source, which can also say what it reads before resolving anything."""

    def unresolved_metadata(
        self, act: ActId, from_version: VersionId, to_version: VersionId
    ) -> SignalReport: ...


class PlacesReport(BaseModel):
    """What one pass did to the rows, and what it must not do, each named for an operator."""

    model_config = ConfigDict(frozen=True)

    added: tuple[str, ...] = ()
    dropped: tuple[str, ...] = ()
    moved_since: tuple[str, ...] = ()
    unsafe: tuple[str, ...] = ()


def needs(target: RepairTarget) -> bool:
    """Every entry the metadata took part in; a diff-only entry has nothing to correct."""
    return signals_of(target.entry) is not None


def repair(target: RepairTarget, *, source: PlacesSource, normalise: Normaliser) -> RepairResult:
    """One entry merged again under the source's reading today, where the source still agrees.

    An entry is rewritten only where a signal, a verdict or a row moves. A note worded
    differently is not one of those, and neither is the same claims in another order.
    """
    entry = target.entry
    pair = (entry.act, entry.from_version, entry.to_version)
    fresh = source.signals_for(*pair)
    stored = normalise(signals_of(entry))
    if why := _moved_since(stored, source.unresolved_metadata(*pair), fresh.metadata):
        addressed = len(entry.changes)
        return RepairResult(target=target, addressed=addressed, remaining=addressed, detail=(why,))
    committed = instructions_of(entry)
    took_part = committed is not None and committed.available
    result = remerge(
        target,
        metadata=fresh.metadata,
        instructions=fresh.instructions if took_part else committed,
    )
    if result.entry is None or _reading(entry) != _reading(result.entry):
        return result
    return RepairResult(target=target, addressed=result.addressed)


def report_of(results: Iterable[RepairResult]) -> PlacesReport:
    """The rows a pass adds and drops, the entries it skipped, and every reason not to write."""
    added: list[str] = []
    dropped: list[str] = []
    skipped: list[str] = []
    unsafe: list[str] = []
    for result in results:
        before = result.target.entry
        name = f"{before.act.key} {before.to_version}"
        if result.entry is None:
            skipped.extend(f"{name}: {why}" for why in result.detail)
            continue
        left, right = changes_by_unit(before), changes_by_unit(result.entry)
        added.extend(f"{name} {key[0]}" for key in right if key not in left)
        for key, item in left.items():
            row, now = f"{name} {key[0]}", right.get(key)
            if now is None:
                dropped.append(row)
                if not item.change.textless or item.sentences:
                    unsafe.append(f"{row}: the dropped row carries text or prose")
            elif now.change.disputed and not item.change.disputed:
                unsafe.append(f"{row}: undisputed would become disputed")
    return PlacesReport(
        added=tuple(added),
        dropped=tuple(dropped),
        moved_since=tuple(skipped),
        unsafe=tuple(unsafe),
    )


# ------------------------------------------------------------------ the pieces


def _moved_since(
    stored: SignalReport | None, unresolved: SignalReport, resolved: SignalReport | None
) -> str | None:
    """How the source differs from what it said at publication, or `None` where it does not.

    The kind of a claim is not compared: how a source's role is read can be corrected.
    """
    if stored is None or resolved is None:
        return "the source has no such signal today"
    was, now = _window(stored), _window(unresolved)
    if was != now:
        return f"published over {was!r}, the source says {now!r} today"
    held = {_key(claim) for report in (unresolved, resolved) for claim in report.claims}
    gone = [claim for claim in stored.claims if _key(claim) not in held]
    if gone:
        return f"{len(gone)} published claims are not in the source today"
    return None


def _window(report: SignalReport) -> str:
    """The note's first clause: how much the source held, over which dates."""
    return (report.note or "").split(";")[0]


def _key(claim: SignalClaim) -> tuple[str, date | None, str | None]:
    return claim.location.canonical, claim.in_force, claim.source


def _reading(entry: ChangelogEntry) -> tuple[object, ...]:
    """The signals, verdicts and rows of an entry, with every sentence about them left out.

    Claims are compared in no order, because a source may list the same ones in another.
    """
    signals = tuple(
        None
        if report is None
        else (report.available, _unordered(report.claims), _unordered(report.groups))
        for report in (signals_of(entry), instructions_of(entry))
    )
    return signals, tuple(_verdicts(item.change) for item in entry.changes)


def _verdicts(change: Change) -> tuple[object, ...]:
    seen = tuple((item.status, item.change_types) for _, item in change.signals.observations)
    acts = _unordered(change.amending_acts)
    return change.provision, change.change_type, change.in_force, acts, seen


def _unordered(items: Iterable[BaseModel]) -> tuple[str, ...]:
    return tuple(sorted(item.model_dump_json() for item in items))
