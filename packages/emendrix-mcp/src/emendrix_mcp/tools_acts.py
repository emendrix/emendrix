"""The roster: every act the site catalogue watches, with what the root index records of each.

The root index lists only acts holding at least one recorded change; the catalogue lists every
watched act. An act the catalogue names and the index does not is a row with `recorded` false,
never left out. The default row is small on purpose, so that a client with an output limit
still receives every act's page address; the sector, the long names, the feed, the newest
in-force date, why a page address is missing and the stored index row come only when asked
for, and `domain` still filters without them. A missing page address is said in `unavailable`:
once for the whole roster without a catalogue, else once for each act the catalogue omits.
"""

from __future__ import annotations

from datetime import date
from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.freshness import Freshness, WaitingView, freshness_of, unrecorded_reason
from emendrix_record.models import ActRow, CatalogueAct
from emendrix_record.reads import PERMALINK_UNAVAILABLE, Unavailable
from emendrix_record.record import Record

__all__ = ["ActDetail", "ActSummary", "ActsResult", "list_acts"]

_FROZEN = ConfigDict(frozen=True)

NOT_GIVEN: Final = (
    "the site catalogue was not given, so acts that hold no recorded change are not listed"
)
NOT_READ: Final = (
    "the site catalogue could not be read, so acts that hold no recorded change are not listed"
)


def _fold(text: str) -> str:
    return " ".join(text.casefold().split())


class ActSummary(BaseModel):
    """One watched act: its names, its page and what the record holds for it, in brief."""

    model_config = _FROZEN

    corpus: str = Field(description="The act's corpus namespace.")
    key: str = Field(description="The act's key within its corpus.")
    label: str | None = Field(description="The catalogue's label; null without a catalogue.")
    url: str | None = Field(
        description="The act's page from the catalogue; the link to give when listing acts. "
        "Null without a catalogue entry, and `unavailable` says why."
    )
    recorded: bool = Field(
        description="True when the record holds a change for the act; false when it is "
        "watched and no change is recorded yet."
    )
    newest_version: str | None = Field(
        description="The newest event's `to_version`; null when nothing is recorded."
    )
    updated_on: date | None = Field(
        description="The latest `updated_on` over the act's events; null when nothing is recorded."
    )
    changes: int = Field(ge=0, description="Provision rows the act index lists; 0 when unrecorded.")
    disputed: int = Field(ge=0, description="Of those, rows marked disputed.")
    unrecorded_reason: str | None = Field(
        description="Why the act holds no recorded change, in words; null when `recorded` is "
        "true. What it waits for, if anything, is under its `corpus/key` in `waiting`."
    )


class ActDetail(BaseModel):
    """The rest of one act's entry, returned only when `detail` is asked for."""

    model_config = _FROZEN

    corpus: str = Field(description="The act's corpus namespace.")
    key: str = Field(description="The act's key within its corpus.")
    domain: str | None = Field(description="The catalogue's sector; null without a catalogue.")
    url_unavailable: str | None = Field(description="Why `url` is null; null when it is given.")
    newest_in_force: date | None = Field(
        description="The newest event's latest in-force date; null when unknown or unrecorded."
    )
    title: str | None = Field(
        description="The root index row's title; null when nothing is recorded."
    )
    long_name: str | None = Field(description="The catalogue's long form; null without one.")
    aliases: tuple[str, ...] = Field(description="The catalogue's other names for the act.")
    feed: str | None = Field(description="The act's Atom feed from the catalogue, when named.")
    row: ActRow | None = Field(
        description="The root index row as stored, with the act index's `index` path and "
        "`index_sha256`; null when nothing is recorded."
    )


class ActsResult(BaseModel):
    """The watched acts that match the request."""

    model_config = _FROZEN

    disclaimer: str = Field(default=DISCLAIMER, description="Not legal advice.")
    unavailable: tuple[str, ...] = Field(description="What could not be read, in words.")
    checked_through: date | None = Field(
        description="The end of the last window of EU notices the poller had read when the "
        "catalogue was built: a position in the notices, not the time of this answer. Null "
        "without a catalogue that states it."
    )
    waiting: dict[str, tuple[WaitingView, ...]] = Field(
        description="By `corpus/key`, the versions announced for the listed acts that the "
        "poller could not read yet, oldest first; only acts with any are listed."
    )
    freshness: str = Field(description="How fresh the listed acts are, in words.")
    acts: tuple[ActSummary, ...] = Field(description="Matching acts, sorted by corpus and key.")
    details: tuple[ActDetail, ...] = Field(
        default=(), description="Empty unless `detail` was asked for; in the order of `acts`."
    )


def _entry(
    corpus: str,
    key: str,
    row: ActRow | None,
    listing: CatalogueAct | None,
    why: str,
    fresh: Freshness,
) -> tuple[ActSummary, ActDetail]:
    waiting = fresh.waiting.get(f"{corpus}/{key}", ())
    summary = ActSummary(
        corpus=corpus,
        key=key,
        label=None if listing is None else listing.label,
        url=None if listing is None else listing.url,
        recorded=row is not None,
        newest_version=None if row is None else row.newest_version,
        updated_on=None if row is None else row.updated_on,
        changes=0 if row is None else row.changes,
        disputed=0 if row is None else row.disputed,
        unrecorded_reason=None
        if row is not None
        else unrecorded_reason(waiting, fresh.checked_through),
    )
    detail = ActDetail(
        corpus=corpus,
        key=key,
        domain=None if listing is None else listing.domain,
        url_unavailable=why if listing is None else None,
        newest_in_force=None if row is None else row.newest_in_force,
        title=None if row is None else row.title,
        long_name=None if listing is None else listing.long_name,
        aliases=() if listing is None else listing.aliases,
        feed=None if listing is None else listing.feed,
        row=row,
    )
    return summary, detail


def _names(entry: tuple[ActSummary, ActDetail]) -> tuple[str, ...]:
    summary, detail = entry
    return (
        summary.key,
        f"{summary.corpus}/{summary.key}",
        detail.title or "",
        summary.label or "",
        detail.long_name or "",
        *detail.aliases,
    )


def list_acts(
    record: Record, query: str | None = None, domain: str | None = None, detail: bool = False
) -> ActsResult:
    """Every watched act, filtered by a name and by the catalogue's sector."""
    root = record.root()
    catalogue = record.catalogue()
    fresh = freshness_of(catalogue, None)
    if isinstance(root, Unavailable):
        return ActsResult(
            unavailable=(root.reason,),
            checked_through=fresh.checked_through,
            waiting={},
            freshness=fresh.sentence,
            acts=(),
        )
    rows = {(row.corpus, row.key): row for row in root.acts}
    unavailable: list[str] = []
    listings: dict[tuple[str, str], CatalogueAct] = {}
    if isinstance(catalogue, Unavailable):
        unavailable.append(NOT_GIVEN if catalogue.reason == PERMALINK_UNAVAILABLE else NOT_READ)
    else:
        listings = {(act.corpus, act.key): act for act in catalogue.acts}

    def why(corpus: str, key: str) -> str:
        if isinstance(catalogue, Unavailable):
            return catalogue.reason
        return f"permalink unavailable: the catalogue lists no {corpus}/{key}"

    entries = [
        _entry(
            corpus,
            key,
            rows.get((corpus, key)),
            listings.get((corpus, key)),
            why(corpus, key),
            fresh,
        )
        for corpus, key in sorted(rows.keys() | listings.keys())
    ]
    if query:
        wanted = _fold(query)
        entries = [e for e in entries if any(wanted in _fold(name) for name in _names(e))]
    if domain:
        unavailable.extend(
            f"{summary.corpus}/{summary.key} has no sector here: {more.url_unavailable}"
            for summary, more in entries
            if more.domain is None
        )
        entries = [
            (summary, more)
            for summary, more in entries
            if more.domain is not None and _fold(more.domain) == _fold(domain)
        ]
    if not isinstance(catalogue, Unavailable):
        unavailable.extend(more.url_unavailable for _, more in entries if more.url_unavailable)
    listed = freshness_of(catalogue, [f"{summary.corpus}/{summary.key}" for summary, _ in entries])
    return ActsResult(
        unavailable=tuple(unavailable),
        checked_through=listed.checked_through,
        waiting=listed.waiting,
        freshness=listed.sentence,
        acts=tuple(summary for summary, _ in entries),
        details=tuple(more for _, more in entries) if detail else (),
    )
