"""How fresh an answer is: how far the poller had read, and what is announced and waiting.

Both facts are the catalogue's, as the site build wrote them. `checked_through` is the end of
the last window of EU notices the poller read: a position in the notices, not the moment the
poller ran and not the moment the answer was given, so every sentence here says "had read the
EU's notices through" a date and never that anything is up to date. A waiting entry is a
consolidation the poller was told about and could not read yet, with the date it first saw it.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from emendrix_record.models import Catalogue, CatalogueAct, CatalogueWaiting
from emendrix_record.reads import PERMALINK_UNAVAILABLE, Unavailable
from emendrix_record.record import Record

__all__ = [
    "PENDING",
    "UNOFFERED",
    "Freshness",
    "WaitingView",
    "freshness",
    "freshness_of",
    "unrecorded_reason",
]

PENDING: Final = "consolidation_pending"
UNOFFERED: Final = "english_unavailable"


class WaitingView(BaseModel):
    """One announced version the poller could not read yet, as the catalogue states it."""

    model_config = ConfigDict(frozen=True)

    state: str = Field(
        description="`consolidation_pending`, or `english_unavailable` when no English text is "
        "offered."
    )
    version: str | None = Field(description="The version announced; null when not yet known.")
    first_seen: date | None = Field(description="When the poller first saw it; null if unknown.")


@dataclass(frozen=True)
class Freshness:
    """The poller's position, the waiting entries of the acts asked about, and a sentence."""

    checked_through: date | None
    waiting: dict[str, tuple[WaitingView, ...]]
    sentence: str


def _since(first_seen: date | None) -> str:
    return "since an unknown date" if first_seen is None else f"since {first_seen}"


def _view(entry: CatalogueWaiting) -> WaitingView:
    return WaitingView(state=entry.state, version=entry.version, first_seen=entry.first_seen)


def unrecorded_reason(waiting: Sequence[WaitingView], checked_through: date | None) -> str:
    """Why a watched act holds no recorded change, from what the catalogue says of it."""
    for state, said in (
        (UNOFFERED, "English text is not offered for its newest version"),
        (PENDING, "an amendment awaits consolidation"),
    ):
        found = [entry for entry in waiting if entry.state == state]
        if found:
            return f"{said} ({_since(found[0].first_seen)})"
    if checked_through is None:
        return (
            "watched, and no change recorded yet; the catalogue does not say how far the poller "
            "had read the EU's notices"
        )
    return f"watched, and no change recorded through {checked_through}"


def _counted(state: str, count: int) -> str:
    one = count == 1
    plural = "" if one else "s"
    if state == PENDING:
        verb = "awaits" if one else "await"
        return f"{count} announced amendment{plural} to the acts asked about {verb} consolidation"
    if state == UNOFFERED:
        verb = "is" if one else "are"
        named = f"{count} announced version{plural} of the acts asked about"
        return f"{named} {verb} not offered in English"
    return f"{count} announced version{plural} of the acts asked about wait as `{state}`"


def _picked(acts: Sequence[CatalogueAct], names: Sequence[str] | None) -> list[CatalogueAct]:
    if names is None:
        return list(acts)
    wanted = set(names)
    return [act for act in acts if act.key in wanted or f"{act.corpus}/{act.key}" in wanted]


def freshness(record: Record, names: Sequence[str] | None = None) -> Freshness:
    """The catalogue's freshness for the acts `names` (keys or `corpus/key`), or for all."""
    return freshness_of(record.catalogue(), names)


def freshness_of(catalogue: Catalogue | Unavailable, names: Sequence[str] | None) -> Freshness:
    """`freshness` over a catalogue already read."""
    if isinstance(catalogue, Unavailable):
        why = (
            "no site catalogue was given to this server"
            if catalogue.reason == PERMALINK_UNAVAILABLE
            else "the site catalogue could not be read"
        )
        return Freshness(
            checked_through=None,
            waiting={},
            sentence=f"How far the poller had read the EU's notices is not known here: {why}, "
            "so this answer does not say how fresh the record is.",
        )
    waiting = {
        f"{act.corpus}/{act.key}": tuple(_view(entry) for entry in act.waiting)
        for act in _picked(catalogue.acts, names)
        if act.waiting
    }
    head = (
        "The catalogue does not say how far the poller had read the EU's notices"
        if catalogue.checked_through is None
        else f"The poller had read the EU's notices through {catalogue.checked_through}"
    )
    states = Counter(view.state for views in waiting.values() for view in views)
    counts = [_counted(state, states[state]) for state in sorted(states)]
    tail = "; ".join(counts) or "no announced amendment to the acts asked about is waiting"
    return Freshness(
        checked_through=catalogue.checked_through, waiting=waiting, sentence=f"{head}; {tail}."
    )
