"""The listing tools: one act's provisions by name, one provision's history, the changes since.

Each reads the indexes and, for headings only, the payloads; none searches a provision's text.
A filter selects stored rows and a sort orders them by stored dates and keys, locations in
document order; nothing ranks, merges or classifies. Each row names its event by key, and the
result states every event its rows name once, in `events`. An act named in a request that the
record does not hold is reported in `unavailable` in words, and the rest of the answer still
stands.
"""

from __future__ import annotations

from datetime import date
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.freshness import WaitingView, freshness
from emendrix_mcp.paging import Events, NextCursor, Page, events_of, page_rows
from emendrix_mcp.tools import ChangeRow, EventRef, Links, Window, event_refs, rows_of, window
from emendrix_record.models import ActIndex, EventRow
from emendrix_record.ordering import location_key
from emendrix_record.reads import Unavailable
from emendrix_record.record import Record

__all__ = [
    "Basis",
    "ChangesResult",
    "HistoryResult",
    "ProvisionMatch",
    "ProvisionsResult",
    "changes_since",
    "find_provisions",
    "provision_history",
]

_FROZEN = ConfigDict(frozen=True)

Basis = Literal["updated_on", "detected_on", "in_force"]

LIMIT_MAX: Final = 500


def _fold(text: str) -> str:
    return " ".join(text.casefold().split())


def _matches(query: str, *names: str) -> bool:
    wanted = _fold(query)
    return any(wanted in _fold(name) for name in names)


class ProvisionMatch(BaseModel):
    """One touched provision whose name matched, with its newest row."""

    model_config = _FROZEN

    location: str = Field(description="The canonical top-level location, as the index files it.")
    heading: str | None = Field(description="The newest heading a payload stores for it, if any.")
    heading_version: str | None = Field(description="The version that heading was read from.")
    newest: ChangeRow = Field(description="The provision's newest row in the act index.")


class ProvisionsResult(BaseModel):
    """The touched provisions of one act whose canonical string or heading matched."""

    model_config = _FROZEN

    disclaimer: str = Field(default=DISCLAIMER, description="Not legal advice.")
    unavailable: tuple[str, ...] = Field(description="What could not be read, in words.")
    provisions: tuple[ProvisionMatch, ...] = Field(description="Matches, in document order.")
    events: Events


def _headings(record: Record, index: ActIndex) -> tuple[dict[str, tuple[str, str]], list[str]]:
    """The newest stored heading of each top-level location, with the version it came from."""
    headings: dict[str, tuple[str, str]] = {}
    unreadable: list[str] = []
    for event in index.events:
        read = record.payload(event.path, event.sha256)
        if isinstance(read, Unavailable):
            unreadable.append(read.reason)
            continue
        for emitted in read.payload.changes:
            change = emitted.change
            location = change.provision.location
            if change.heading and location in index.provisions and location not in headings:
                headings[location] = (change.heading, event.to_version)
    return headings, unreadable


def find_provisions(record: Record, act: str, query: str) -> ProvisionsResult:
    """Touched provisions of `act` whose canonical string or stored heading contains `query`."""
    index = record.act(act)
    if isinstance(index, Unavailable):
        return ProvisionsResult(unavailable=(index.reason,), provisions=(), events={})
    links = Links(record, index.corpus, index.key)
    headings, unreadable = _headings(record, index)
    events = {event.to_version: event for event in index.events}
    matches: list[ProvisionMatch] = []
    for location in sorted(index.provisions, key=location_key):
        filed = index.provisions[location]
        heading, version = headings.get(location, (None, None))
        if not filed or not _matches(query, location, heading or ""):
            continue
        newest = filed[0]
        matches.append(
            ProvisionMatch(
                location=location,
                heading=heading,
                heading_version=version,
                newest=ChangeRow.of(index, events[newest.version], location, newest, links),
            )
        )
    refs = event_refs(index, links)
    return ProvisionsResult(
        unavailable=tuple(unreadable),
        provisions=tuple(matches),
        events=events_of([match.newest for match in matches], refs),
    )


class ChangesResult(BaseModel):
    """Index rows on or after a date, newest first."""

    model_config = _FROZEN

    disclaimer: str = Field(default=DISCLAIMER, description="Not legal advice.")
    unavailable: tuple[str, ...] = Field(description="What could not be read, in words.")
    basis: Basis = Field(description="Which stored date was compared with `since`.")
    since: date = Field(description="The earliest date a row's basis date may carry.")
    checked_through: date | None = Field(
        description="The end of the last window of EU notices the poller had read when the "
        "catalogue was built: a position in the notices, not the time of this answer."
    )
    waiting: dict[str, tuple[WaitingView, ...]] = Field(
        description="By `corpus/key`, the versions announced for the acts asked about that the "
        "poller could not read yet; only acts with any are listed."
    )
    freshness: str = Field(description="How fresh the answer is, in words.")
    sentence: str = Field(description="What the rows, or their absence, mean, in words.")
    rows: tuple[ChangeRow, ...] = Field(
        description="This page of matching rows, newest first, each event's rows in document order."
    )
    events: Events
    next_cursor: NextCursor
    omitted: int = Field(ge=0, description="Matching rows after this page.")


def _basis(basis: Basis, event: EventRow, row: ChangeRow) -> date | None:
    if basis == "in_force":
        return row.row.in_force
    return event.detected_on if basis == "detected_on" else event.updated_on


def _sentence(basis: Basis, since: date, total: int, empty_page: bool) -> str:
    if total == 0:
        return f"No recorded change to the acts asked about has `{basis}` on or after {since}."
    if empty_page:
        return f"This page is past the last of {total} matching rows; start again with no cursor."
    counted = "1 recorded change has" if total == 1 else f"{total} recorded changes have"
    return f"{counted} `{basis}` on or after {since}, newest first."


def changes_since(
    record: Record,
    since: date,
    acts: tuple[str, ...] | None = None,
    basis: Basis = "updated_on",
    include_disputed: bool = True,
    limit: int = 50,
    cursor: str | None = None,
) -> ChangesResult:
    """Every row whose `basis` date is on or after `since`, newest first, a page at a time."""
    fresh = freshness(record, acts)
    refs: dict[str, EventRef] = {}

    def answer(
        unavailable: tuple[str, ...], sentence: str, paged: Page[ChangeRow] | None = None
    ) -> ChangesResult:
        rows = () if paged is None else paged.rows
        return ChangesResult(
            unavailable=unavailable,
            basis=basis,
            since=since,
            checked_through=fresh.checked_through,
            waiting=fresh.waiting,
            freshness=fresh.sentence,
            sentence=sentence,
            rows=rows,
            events=events_of(rows, refs),
            next_cursor=None if paged is None else paged.next_cursor,
            omitted=0 if paged is None else paged.omitted,
        )

    names: tuple[str, ...]
    unavailable: list[str] = []
    if acts is None:
        root = record.root()
        if isinstance(root, Unavailable):
            said = f"Nothing could be read, so nothing is said about changes since {since}."
            return answer((root.reason,), said)
        names = tuple(f"{row.corpus}/{row.key}" for row in root.acts)
    else:
        names = acts
    picked: list[tuple[tuple[int, str, str, int], ChangeRow]] = []
    for name in names:
        index = record.act(name)
        if isinstance(index, Unavailable):
            unavailable.append(index.reason)
            continue
        links = Links(record, index.corpus, index.key)
        positions = {event.to_version: n for n, event in enumerate(index.events)}
        events = {event.to_version: event for event in index.events}
        refs.update(event_refs(index, links))
        for row in rows_of(index, links):
            version = row.row.version
            when = _basis(basis, events[version], row)
            if when is None or when < since or (row.row.disputed and not include_disputed):
                continue
            picked.append(((-when.toordinal(), index.corpus, index.key, positions[version]), row))
    picked.sort(key=lambda pair: pair[0])
    paged = page_rows([row for _, row in picked], limit, cursor, LIMIT_MAX)
    if isinstance(paged, str):
        return answer((*unavailable, paged), paged)
    sentence = _sentence(basis, since, len(picked), not paged.rows)
    if not picked:
        sentence = f"{sentence} {fresh.sentence}"
    return answer(tuple(unavailable), sentence, paged)


_TOP_LEVEL: Final = (
    "History is filed by top-level provision (`AR 5`, `AN I`), so a sub-provision or a "
    "location the index does not name returns nothing here."
)


class HistoryResult(BaseModel):
    """Every row of one provision, newest first, and the window they are complete for."""

    model_config = _FROZEN

    disclaimer: str = Field(default=DISCLAIMER, description="Not legal advice.")
    unavailable: tuple[str, ...] = Field(description="What could not be read, in words.")
    location: str = Field(description="The canonical top-level location asked for.")
    window: Window | None = Field(description="What the record covers; null if unreadable.")
    rows: tuple[ChangeRow, ...] = Field(description="The provision's rows, newest first.")
    events: Events
    sentence: str = Field(description="What the rows, or their absence, mean, in words.")


def _no_history(act: str, location: str, reason: str) -> HistoryResult:
    return HistoryResult(
        unavailable=(reason,),
        location=location,
        window=None,
        rows=(),
        events={},
        sentence=f"Nothing could be read for {act!r}, so nothing is said about {location}.",
    )


def provision_history(record: Record, act: str, location: str) -> HistoryResult:
    """Every recorded change to one top-level provision of one act, newest first."""
    act_row = record.act_row(act)
    if isinstance(act_row, Unavailable):
        return _no_history(act, location, act_row.reason)
    index = record.act(act)
    if isinstance(index, Unavailable):
        return _no_history(act, location, index.reason)
    links = Links(record, index.corpus, index.key)
    rows = tuple(row for row in rows_of(index, links) if row.location == location)
    span = window(act_row, index)
    name = f"{location} of {index.corpus}/{index.key}"
    sentence = (
        f"These are the recorded changes to {name}, newest first, complete for the window."
        if rows
        else f"No recorded change to {name} in the window: {span.sentence}"
    )
    if location not in index.provisions:
        sentence += f" {_TOP_LEVEL}"
    return HistoryResult(
        unavailable=(),
        location=location,
        window=span,
        rows=rows,
        events=events_of(rows, event_refs(index, links)),
        sentence=sentence,
    )
