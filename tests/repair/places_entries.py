"""Entries as they were published before places were resolved, and as the loop writes them today.

Both halves of a pair are built through the shipped machinery from the documents pinned for the
place cases. The older half carries the signals the public record held on 2026-12-24, before its
places were read:

- **A range claimed as one unit.** CRR's `AR 495i-495v` was a claim like any other, and a textless
  row beside the fourteen articles it names.
- **Role `A` read as an insertion**, and an article inside a longer code counted as its division.
- **A division counted and not resolved**, and a Latin suffix claimed as its host article.
- **An instruction parse that read less** of four of the amending acts.

Every change with text carries prose, so a test can ask whether it survives.
"""

from __future__ import annotations

from signal_entries import entry_of

from emendrix.core import (
    ChangeType,
    Delta,
    ProvisionLocation,
    SignalClaim,
    SignalReport,
    VersionId,
)
from emendrix.diff import compute_delta
from emendrix.eu.cellar import CellarClient
from emendrix.eu.formex import parse_act
from emendrix.eu.identifiers import Celex, act_id
from emendrix.eu.signals import EuSignalSource
from emendrix.gate import GateOutcome
from emendrix.graph.report import EmittedChange, EmittedSentence
from emendrix.output import ChangelogEntry
from emendrix.repair import delta_of, rebuild
from eu_pins import package
from places_pins import ACCREDITATION, CRR, PLANT_HEALTH, RATING_AGENCIES

__all__ = ["CRR_RANGE", "PROSE", "delta_between", "place_pair", "with_prose"]

CRR_RANGE = "AR 495i-495v"
"""The one range of articles the metadata of the watched acts writes, as it writes it."""

PROSE = "This sentence was published with the change."

_READ_BEFORE = {
    CRR: (("AR 495i", "AR 001"),),
    ACCREDITATION: (("AN III", "AR 039"),),
    PLANT_HEALTH: (("AR 47 PA 2 PTA (b)", "AR 165"),),
}
"""All the parse claimed for three amending acts, each a modification, with its source."""

_UNREAD_BEFORE = {
    "AR 001 (9)": {f"AR {number}" for number in range(16, 22)},
    "AR 001 (11)": {
        *(f"AR 23{letter}" for letter in "abcde"),
        *(f"AR {number}" for number in ("24", "25", "25a", "26", "27")),
    },
}
"""`32011R0513`'s two range instructions: the articles after the first went unclaimed."""


def place_pair(
    client: CellarClient, celex: str, before: str, after: str
) -> tuple[ChangelogEntry, ChangelogEntry]:
    """One pinned transition as published before places were read, and as the loop writes it."""
    source = EuSignalSource(client)
    pair = (act_id(Celex.parse(celex)), VersionId(before), VersionId(after))
    today = source.signals_for(*pair)
    assert today.metadata is not None and today.instructions is not None
    delta = delta_between(client, celex, before, after)
    older = entry_of(
        delta,
        _older_metadata(celex, source.unresolved_metadata(*pair), today.metadata),
        _older_instructions(celex, today.instructions),
    )
    return with_prose(older), with_prose(entry_of(delta, today.metadata, today.instructions))


def delta_between(client: CellarClient, celex: str, before: str, after: str) -> Delta:
    return compute_delta(
        parse_act(package(client, celex, before)).tree,
        parse_act(package(client, celex, after)).tree,
    )


def with_prose(entry: ChangelogEntry) -> ChangelogEntry:
    """The entry with a sentence on every change that has text to write one about."""
    changes = tuple(
        item
        if item.change.textless
        else EmittedChange(
            change=item.change,
            outcome=GateOutcome.PASSED,
            sentences=(EmittedSentence(text=f"{PROSE} {item.change.unit.canonical}"),),
        )
        for item in entry.changes
    )
    return rebuild(entry, delta=delta_of(entry), corroboration=entry.corroboration, changes=changes)


# ------------------------------------------------------------------ the pieces


def _older_metadata(celex: str, unresolved: SignalReport, today: SignalReport) -> SignalReport:
    if celex == CRR:
        first = next(claim for claim in today.claims if claim.unit.canonical == "AR 495i")
        ranged = first.model_copy(update={"location": ProvisionLocation.parse(CRR_RANGE)})
        note = (unresolved.note or "").split(";")[0]
        return today.model_copy(update={"claims": (ranged,), "note": note})
    claims = tuple(
        claim.model_copy(update={"change_type": ChangeType.INSERTED}) if _role_a(claim) else claim
        for claim in unresolved.claims
        if not (_role_a(claim) and claim.location.depth == 1)
    )
    return unresolved.model_copy(update={"claims": claims})


def _role_a(claim: SignalClaim) -> bool:
    return (claim.source or "").endswith(" A")


def _older_instructions(celex: str, today: SignalReport) -> SignalReport:
    if celex in _READ_BEFORE:
        amender = today.claims[0].amending_act
        claims = tuple(
            SignalClaim(
                location=ProvisionLocation.parse(location),
                change_type=ChangeType.MODIFIED,
                source=source,
                amending_act=amender,
            )
            for location, source in _READ_BEFORE[celex]
        )
        return today.model_copy(update={"claims": claims})
    if celex != RATING_AGENCIES:
        return today
    kept = tuple(
        claim
        for claim in today.claims
        if claim.location.canonical not in _UNREAD_BEFORE.get(claim.source or "", set())
    )
    assert len(today.claims) - len(kept) == sum(map(len, _UNREAD_BEFORE.values()))
    return today.model_copy(update={"claims": kept})
