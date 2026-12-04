"""The dates the amended texts name, and the few application dates read deterministically.

`applies_from` is a date only when the pipeline read it from the act's own application provision;
`dates_added` and `dates_removed` are set differences over the source's date markup. Each named
date is its own row: nothing here pairs an added date with a removed one or says what a date does.
A row whose `applies_from` is `unchanged` is in neither list and is not counted as unknown.
"""

from __future__ import annotations

import datetime
from datetime import date
from typing import Annotated, Final, Literal

from mcp.server import MCPServer
from pydantic import BaseModel, ConfigDict, Field

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.freshness import freshness
from emendrix_mcp.paging import Events, NextCursor, Page, page_rows
from emendrix_mcp.resolving import ACT_HELP, Resolved, notes, resolve_act
from emendrix_mcp.rows import ChangeRow, EventRef, Links, event_refs, rows_of
from emendrix_mcp.search_client import SearchClient
from emendrix_mcp.tools import tool
from emendrix_record.locations import site_label
from emendrix_record.models import ActIndex
from emendrix_record.ordering import location_key
from emendrix_record.reads import Unavailable
from emendrix_record.record import Record

__all__ = [
    "MEANING",
    "PURPOSE",
    "AppliesFrom",
    "DatesResult",
    "Direction",
    "Kind",
    "NamedDate",
    "register_text_dates",
    "text_dates",
]

_FROZEN = ConfigDict(frozen=True)

Kind = Literal["applies_from", "named", "both"]
Direction = Literal["added_to_text", "removed_from_text"]

LIMIT_MAX: Final = 1000
UNKNOWN: Final = "unknown"
_WORDS: Final = {"added_to_text": "added to", "removed_from_text": "removed from"}

PURPOSE: Final = (
    "List the dates the watched acts' amended texts name, from stored change rows, by date "
    "range and act: dates added to or removed from a provision's text, and the few changes "
    "whose application date was read from the act's own application provision. Paged by "
    "`cursor`."
)
MEANING: Final = (
    "`applies_from` lists the changes whose application date was read from a date change in "
    "the act's own application provision. `named` lists dates a provision's text names after a "
    "change and did not before (`added_to_text`), or named before and does not after "
    "(`removed_from_text`), as the source's date markup reads it; it says nothing about what a "
    "date does, and an added and a removed date on one provision are listed side by side, not "
    "as one replacing the other."
)


class _Dated(BaseModel):
    model_config = _FROZEN

    date: datetime.date = Field(
        description="The stored date: `applies_from`, or the date the text names."
    )
    act: str = Field(description="The act, as `corpus/key`.")
    location: str = Field(description="The canonical top-level location the row is filed under.")
    event: str = Field(description="The key of the row's event in the result's `events` map.")
    provision_url: str | None = Field(description="The provision's page; null if unknown.")


class AppliesFrom(_Dated):
    """One change whose stored `applies_from` is a date."""


class NamedDate(_Dated):
    """One date a change added to or removed from one provision's text."""

    direction: Direction = Field(description="Whether the change added it to or removed it.")
    sentence: str = Field(description="The row, said in words.")


class DatesResult(BaseModel):
    """What `text_dates` returns."""

    model_config = _FROZEN

    disclaimer: str = Field(default=DISCLAIMER, description="Not legal advice.")
    unavailable: tuple[str, ...] = Field(description="What could not be read, in words.")
    meaning: str = Field(description="What the two lists are and are not, in words.")
    sentence: str = Field(description="What this answer holds, or why it holds nothing.")
    applies_from: tuple[AppliesFrom, ...] = Field(
        description="Every change in range whose `applies_from` is a date, in date order."
    )
    named: tuple[NamedDate, ...] = Field(
        description="This page of named dates, by date, then act, then document order."
    )
    unknown_count: int = Field(ge=0, description="Changes asked about with `applies_from` unknown.")
    unknown_sentence: str = Field(description="What `unknown_count` means, in words.")
    events: Events
    next_cursor: NextCursor
    omitted: int = Field(ge=0, description="Named dates after this page.")
    checked_through: date | None = Field(
        description="How far the poller had read the EU's notices, not the time of this answer."
    )
    freshness: str = Field(description="How fresh the answer is, in words.")
    resolved: Resolved = ()


def _iso(value: str) -> date | None:
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _within(day: date, start: date | None, end: date | None) -> bool:
    return (start is None or day >= start) and (end is None or day <= end)


def _range(start: date | None, end: date | None) -> str:
    if start is not None and end is not None:
        return f"from {start} to {end}"
    if start is not None:
        return f"on or after {start}"
    return "in the record" if end is None else f"on or before {end}"


def _unknown_sentence(count: int) -> str:
    said = "1 change" if count == 1 else f"{count} changes"
    verb = "carries" if count == 1 else "carry"
    return (
        f"{said} to the acts asked about {verb} `applies_from: unknown`: no application date "
        "could be read deterministically, which never means that no date applies."
    )


def _summary(kind: Kind, span: str, named: int, applies: int, fresh: str) -> str:
    if not named and not applies:
        said = f"No recorded change to the acts asked about holds a date {span}"
        return f"{said} in the lists asked for. {fresh}"
    parts = []
    if kind != "applies_from":
        parts.append(f"{named} named date{'' if named == 1 else 's'} {span}")
    if kind != "named":
        parts.append(f"{applies} `applies_from` date{'' if applies == 1 else 's'} {span}")
    return f"The recorded changes to the acts asked about hold {' and '.join(parts)}."


def _in_document_order(index: ActIndex, links: Links) -> list[ChangeRow]:
    """An act's rows in document order, each location's events oldest first (a stable sort)."""
    oldest = {event.to_version: n for n, event in enumerate(reversed(index.events))}
    return sorted(
        rows_of(index, links), key=lambda row: (location_key(row.location), oldest[row.row.version])
    )


def _named(
    row: ChangeRow, act: str, act_label: str, start: date | None, end: date | None
) -> list[NamedDate]:
    pairs: tuple[tuple[Direction, tuple[date, ...]], ...] = (
        ("added_to_text", row.row.dates_added),
        ("removed_from_text", row.row.dates_removed),
    )
    return [
        NamedDate(
            date=day,
            direction=direction,
            act=act,
            location=row.location,
            event=row.event,
            provision_url=row.provision_url,
            sentence=f"{day} {_WORDS[direction]} the text of {site_label(row.location)} of "
            f"{act_label}, by version {row.row.version}.",
        )
        for direction, days in pairs
        for day in days
        if _within(day, start, end)
    ]


def text_dates(
    record: Record,
    acts: tuple[str, ...] | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    kind: Kind = "both",
    limit: int = 100,
    cursor: str | None = None,
) -> DatesResult:
    """The named and `applies_from` dates of the chosen acts in a range, both ends inclusive."""
    reads = [resolve_act(record, act) for act in acts or ()]
    unavailable = [reason for read in reads for reason in read.unavailable]
    read_names = dict.fromkeys(read.name for read in reads if read.key is not None)
    chosen = None if acts is None else tuple(read_names)
    fresh = freshness(record, chosen)
    span = _range(from_date, to_date)
    if from_date is not None and to_date is not None and from_date > to_date:
        unavailable.append(
            f"from_date {from_date} is after to_date {to_date}, so no date lies {span}"
        )
    names = chosen
    if names is None:
        root = record.root()
        if isinstance(root, Unavailable):
            unavailable.append(root.reason)
        names = (
            () if isinstance(root, Unavailable) else tuple(f"{r.corpus}/{r.key}" for r in root.acts)
        )
    named: list[tuple[tuple[date, str, int, int], NamedDate]] = []
    applies: list[tuple[tuple[date, str, int], AppliesFrom]] = []
    unknown = 0
    refs: dict[str, EventRef] = {}
    for name in names:
        index = record.act(name)
        if isinstance(index, Unavailable):
            unavailable.append(index.reason)
            continue
        links = Links(record, index.corpus, index.key)
        act = f"{index.corpus}/{index.key}"
        act_label = links.listing.label if links.listing is not None else index.title
        refs.update(event_refs(index, links))
        for rank, row in enumerate(_in_document_order(index, links)):
            stored = row.row.applies_from
            unknown += stored == UNKNOWN
            day = _iso(stored)
            if kind != "named" and day is not None and _within(day, from_date, to_date):
                found = AppliesFrom(
                    date=day,
                    act=act,
                    location=row.location,
                    event=row.event,
                    provision_url=row.provision_url,
                )
                applies.append(((day, act, rank), found))
            if kind != "applies_from":
                for one in _named(row, act, act_label, from_date, to_date):
                    side = 0 if one.direction == "added_to_text" else 1
                    named.append(((one.date, act, rank, side), one))
    named.sort(key=lambda pair: pair[0])
    applies.sort(key=lambda pair: pair[0])
    shown_applies = tuple(found for _, found in applies)
    paged = page_rows([one for _, one in named], limit, cursor, LIMIT_MAX)
    if isinstance(paged, str):
        unavailable.append(paged)
        paged = Page(rows=(), next_cursor=None, omitted=0)
    return DatesResult(
        unavailable=tuple(unavailable),
        meaning=MEANING,
        sentence=_summary(kind, span, len(named), len(applies), fresh.sentence),
        applies_from=shown_applies,
        named=paged.rows,
        unknown_count=unknown,
        unknown_sentence=_unknown_sentence(unknown),
        events={
            key: refs[key]
            for key in [*(a.event for a in shown_applies), *(n.event for n in paged.rows)]
        },
        next_cursor=paged.next_cursor,
        omitted=paged.omitted,
        checked_through=fresh.checked_through,
        freshness=fresh.sentence,
        resolved=notes(*reads),
    )


_ACTS = Annotated[list[str] | None, Field(description=f"Acts; all when omitted. {ACT_HELP}")]
_FROM = Annotated[date | None, Field(description="The earliest date listed, YYYY-MM-DD.")]
_TO = Annotated[date | None, Field(description="The latest date listed, YYYY-MM-DD.")]
_KIND = Annotated[Kind, Field(description="`applies_from`, `named`, or `both` lists.")]
_LIMIT = Annotated[int, Field(description=f"Named dates per page, 1 to {LIMIT_MAX}.")]
_CURSOR = Annotated[
    str | None,
    Field(description="The opaque `next_cursor` of the previous page; none for the first."),
]


def register_text_dates(server: MCPServer, record: Record, search: SearchClient | None) -> None:
    """Register `text_dates` on `server`; it reads the record only, so `search` is unused."""
    del search

    @tool(server, "text_dates", PURPOSE)
    def text_dates_tool(
        acts: _ACTS = None,
        from_date: _FROM = None,
        to_date: _TO = None,
        kind: _KIND = "both",
        limit: _LIMIT = 100,
        cursor: _CURSOR = None,
    ) -> DatesResult:
        return text_dates(
            record, None if acts is None else tuple(acts), from_date, to_date, kind, limit, cursor
        )
