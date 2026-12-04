"""The listing tools: one act's provisions by name, and the changes since a date or a watermark.

Each reads the indexes and, for headings only, the payloads; none searches a provision's text.
A filter selects stored rows and a sort orders them by stored dates and keys, locations in
document order; nothing ranks, merges or classifies. Each row names its event by key, and the
result states every event its rows name once, in `events`. An act is read by any of its names
(`resolving.py`) and `resolved` says how; one the record does not hold is reported in
`unavailable` in words, and the rest of the answer still stands.
"""

from __future__ import annotations

from datetime import date
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.freshness import WaitingView, freshness
from emendrix_mcp.naming import Amending, amending_of
from emendrix_mcp.paging import Events, NextCursor, Page, events_of, page_rows
from emendrix_mcp.resolving import Resolved, notes, resolve_act
from emendrix_mcp.rows import ChangeRow, EventRef, Links, event_refs, rows_of
from emendrix_mcp.watermark import Watermark, encode_watermark, position
from emendrix_record.models import ActIndex, EventRow
from emendrix_record.ordering import location_key
from emendrix_record.reads import Unavailable
from emendrix_record.record import Record

__all__ = [
    "Basis",
    "ChangesResult",
    "ProvisionMatch",
    "ProvisionsResult",
    "changes_since",
    "find_provisions",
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
    amending: Amending = {}
    resolved: Resolved = ()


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
    read = resolve_act(record, act)
    resolved = notes(read)
    index = record.act(read.name) if read.key is not None else None
    if not isinstance(index, ActIndex):
        why = read.unavailable if index is None else (index.reason,)
        return ProvisionsResult(unavailable=why, provisions=(), events={}, resolved=resolved)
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
    shown = [match.newest for match in matches]
    amending, unnamed = amending_of(record, shown)
    return ProvisionsResult(
        unavailable=(*unreadable, *unnamed),
        provisions=tuple(matches),
        events=events_of(shown, event_refs(index, links)),
        amending=amending,
        resolved=resolved,
    )


class ChangesResult(BaseModel):
    """Index rows on or after a date, or newer than a watermark, newest first."""

    model_config = _FROZEN

    disclaimer: str = Field(default=DISCLAIMER, description="Not legal advice.")
    unavailable: tuple[str, ...] = Field(description="What could not be read, in words.")
    basis: Basis = Field(description="Which stored date was compared with `since`.")
    since: date | None = Field(
        description="The earliest date a row's basis date may carry; null for a watermark."
    )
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
    amending: Amending = {}
    next_cursor: NextCursor
    omitted: int = Field(ge=0, description="Matching rows after this page.")
    watermark: str | None = Field(
        default=None,
        description="Pass it back unchanged as `since_watermark` to see only what is newer; the "
        "same on every page; null when nothing could be read or the acts have no event.",
    )
    resolved: Resolved = ()


def _basis(basis: Basis, event: EventRow, row: ChangeRow) -> date | None:
    if basis == "in_force":
        return row.row.in_force
    return event.detected_on if basis == "detected_on" else event.updated_on


def _after(
    when: date, event: EventRow, row: ChangeRow, since: date | None, mark: Watermark | None
) -> bool:
    if mark is not None:
        return mark.admits(event.updated_on, row.event)
    return since is not None and when >= since


def _sentence(window: str, total: int, empty_page: bool) -> str:
    if total == 0:
        return f"No recorded change to the acts asked about has {window}."
    if empty_page:
        return f"This page is past the last of {total} matching rows; start again with no cursor."
    counted = "1 recorded change has" if total == 1 else f"{total} recorded changes have"
    return f"{counted} {window}, newest first."


def changes_since(
    record: Record,
    since: date | None,
    acts: tuple[str, ...] | None = None,
    basis: Basis = "updated_on",
    include_disputed: bool = True,
    limit: int = 50,
    cursor: str | None = None,
    since_watermark: str | None = None,
) -> ChangesResult:
    """Every row whose `basis` date is on or after `since`, or whose event is newer than
    `since_watermark`, newest first, a page at a time. Exactly one of the two is read."""
    mark = position(since, since_watermark, basis == "updated_on")
    window = (
        f"`{basis}` on or after {since}"
        if since is not None
        else "an event newer than the watermark"
    )
    unavailable: list[str] = []
    reads = [resolve_act(record, act) for act in acts or ()]
    resolved = notes(*reads)
    for read in reads:
        unavailable.extend(read.unavailable)
    chosen = None if acts is None else tuple(read.name for read in reads if read.key is not None)
    fresh = freshness(record, chosen)
    refs: dict[str, EventRef] = {}

    def answer(
        unavailable: tuple[str, ...],
        sentence: str,
        paged: Page[ChangeRow] | None = None,
        watermark: str | None = None,
    ) -> ChangesResult:
        rows = () if paged is None else paged.rows
        amending, unnamed = amending_of(record, rows)
        return ChangesResult(
            unavailable=(*unavailable, *unnamed),
            basis=basis,
            since=since,
            checked_through=fresh.checked_through,
            waiting=fresh.waiting,
            freshness=fresh.sentence,
            sentence=sentence,
            rows=rows,
            events=events_of(rows, refs),
            amending=amending,
            next_cursor=None if paged is None else paged.next_cursor,
            omitted=0 if paged is None else paged.omitted,
            watermark=watermark,
            resolved=resolved,
        )

    if isinstance(mark, str):
        return answer((*unavailable, mark), f"Nothing was read: {mark}.")

    names: tuple[str, ...]
    if chosen is None:
        root = record.root()
        if isinstance(root, Unavailable):
            said = "Nothing could be read, so nothing is said about any change."
            return answer((root.reason,), said)
        names = tuple(f"{row.corpus}/{row.key}" for row in root.acts)
    else:
        names = chosen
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
            if when is None or not _after(when, events[version], row, since, mark):
                continue
            if row.row.disputed and not include_disputed:
                continue
            picked.append(((-when.toordinal(), index.corpus, index.key, positions[version]), row))
    picked.sort(key=lambda pair: pair[0])
    paged = page_rows([row for _, row in picked], limit, cursor, LIMIT_MAX)
    if isinstance(paged, str):
        return answer((*unavailable, paged), paged)
    sentence = _sentence(window, len(picked), not paged.rows)
    if not picked:
        sentence = f"{sentence} {fresh.sentence}"
    held = [] if mark is None else [(mark.day, key) for key in mark.keys]
    seen = [(ref.updated_on, key) for key, ref in refs.items()]
    return answer(tuple(unavailable), sentence, paged, encode_watermark(held + seen))
