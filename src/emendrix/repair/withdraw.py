"""The withdrawing repair: prose the explain stage would not ask for today, taken back.

An explanation written from texts whose edit reached past the character cap describes part of a
change as if it were all of it. The stage refuses such a call now (`explain/capping.py`), and this
puts entries published before that into the state the stage would write today: no sentences, the
stated reason, both verbatim texts. The selection is that same refusal, so the two cannot differ.

A person who has read an explanation against its two texts and found it false can name it too.
The name is the operator's and is handed in: no list of verdicts lives in this code.

`explain` and `gate` on the entry are untouched, because the calls they count were made. The
evidence digest stays for the same reason, so no later pass reads the withdrawal as a moved text.

Core types and the committed document. No corpus, no clock, no network, no model.
"""

from __future__ import annotations

from collections.abc import Collection
from typing import Final

from emendrix.explain import cap_refusal
from emendrix.gate import GateOutcome
from emendrix.graph.report import EmittedChange
from emendrix.output import ChangelogEntry
from emendrix.repair.entry import RepairResult, RepairTarget, delta_of, moved, rebuild

__all__ = ["KIND", "WITHDRAWN", "Named", "needs", "repair", "unmatched"]

KIND: Final = "withdraw"
"""What this repair is called, on the command line and in the record it writes."""

WITHDRAWN: Final = (
    "the explanation published here did not match the two texts and was withdrawn; the verbatim "
    "before and after texts are unaffected"
)
"""The reader-facing reason for an explanation a person found false and named."""

_WITHDRAWN_KIND: Final = "withdrawn"
_PAST_CAP_KIND: Final = "no_evidence_past_cap"

Named = tuple[str, str]
"""One change an operator named: the version it was published for, and its location."""


def _reason(entry: ChangelogEntry, item: EmittedChange, named: Collection[Named], cap: int) -> str:
    """Why this explanation goes, or an empty string. Prose only: a stated reason is left alone."""
    if not item.sentences and item.applicability_note is None:
        return ""
    refused = cap_refusal(item.change, cap)
    if refused:
        return refused
    return WITHDRAWN if _name(entry, item) in named else ""


def needs(target: RepairTarget, *, named: Collection[Named], cap: int) -> bool:
    return any(_reason(target.entry, item, named, cap) for item in target.entry.changes)


def repair(target: RepairTarget, *, named: Collection[Named], cap: int) -> RepairResult:
    """One entry with every explanation the rule or the operator selects taken back."""
    entry = target.entry
    changes = list(entry.changes)
    detail: list[str] = []
    for index, item in enumerate(changes):
        reason = _reason(entry, item, named, cap)
        if not reason:
            continue
        by_name = reason == WITHDRAWN
        changes[index] = item.model_copy(
            update={
                "outcome": GateOutcome.UNEXPLAINED,
                "sentences": (),
                "applicability_note": None,
                "unexplained": reason,
                "unexplained_kind": _WITHDRAWN_KIND if by_name else _PAST_CAP_KIND,
            }
        )
        detail.append(
            f"{item.change.location.canonical}: {'named' if by_name else 'edit past the cap'}"
        )
    if not detail:
        return RepairResult(target=target)
    rebuilt = rebuild(
        entry, delta=delta_of(entry), corroboration=entry.corroboration, changes=tuple(changes)
    )
    return RepairResult(
        target=target,
        addressed=len(detail),
        repaired=len(detail),
        entry=rebuilt if moved(entry, rebuilt) else None,
        detail=tuple(detail),
    )


def unmatched(targets: Collection[RepairTarget], named: Collection[Named]) -> tuple[Named, ...]:
    """The names no published change answers to, so a mistyped one is never a silent skip."""
    held = {_name(target.entry, item) for target in targets for item in target.entry.changes}
    return tuple(sorted(set(named) - held))


def _name(entry: ChangelogEntry, item: EmittedChange) -> Named:
    return str(entry.to_version), item.change.location.canonical
