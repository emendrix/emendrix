"""One act, one event in full, and the disputes grouped by reason.

An event is answered from its index row and its payload's `corroboration`, both as stored: the
counts are the payload's own, and the units only one signal names are listed by name, never
as changes. The disputed rows are grouped by the `dispute_reason` code the index stores, each
group carrying the sentence the site prints beside that code. An event's rows and the disputed
rows are answered a page at a time, and every result that lists rows states each event they
name once, in `events`. An act is read by any of its names, and `resolved` says how.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.paging import Events, NextCursor, events_of, page_rows
from emendrix_mcp.resolving import Resolved, notes, resolve_act
from emendrix_mcp.rows import (
    ChangeRow,
    EventRef,
    Links,
    Window,
    event_key,
    event_refs,
    reason_sentence,
    rows_of,
    window,
)
from emendrix_record.models import EventRow
from emendrix_record.payload import Corroboration
from emendrix_record.reads import Unavailable
from emendrix_record.reasons import REASON_SENTENCES
from emendrix_record.record import Record

__all__ = [
    "EVENT_LIMIT",
    "EVENT_LIMIT_MAX",
    "ActDetail",
    "DisputeGroup",
    "DisputesResult",
    "EventDetail",
    "EventResult",
    "EventView",
    "describe_act",
    "get_event",
    "list_disputed",
]

_FROZEN = ConfigDict(frozen=True)

DISPUTED_LIMIT_MAX: Final = 2000
EVENT_LIMIT_MAX: Final = 500
EVENT_LIMIT: Final = 25


class EventView(BaseModel):
    """One event's index row as stored, with its page."""

    model_config = _FROZEN

    event: EventRow = Field(
        description="The act index's event row as stored: versions, dates, `path`, `sha256`, "
        "counts, repairs, `metadata_only_units` and `instruction_only_units`."
    )
    url: str | None = Field(description="The event's page from the catalogue; null if unknown.")
    url_unavailable: str | None = Field(description="Why `url` is null; null when it is given.")

    @classmethod
    def of(cls, event: EventRow, links: Links) -> EventView:
        url, why = links.event(event)
        return cls(event=event, url=url, url_unavailable=why)


class ActDetail(BaseModel):
    """One act's events newest first, the provisions it touched, and its window."""

    model_config = _FROZEN

    disclaimer: str = Field(default=DISCLAIMER, description="Not legal advice.")
    unavailable: tuple[str, ...] = Field(description="What could not be read, in words.")
    corpus: str | None = Field(description="The act's corpus namespace; null if unreadable.")
    key: str | None = Field(description="The act's key; null if unreadable.")
    title: str | None = Field(description="The act index's title for the act.")
    index: str | None = Field(description="The act index's path in the changelogs repository.")
    index_sha256: str | None = Field(description="That file's hash, as the root index states.")
    window: Window | None = Field(description="What the record covers for the act.")
    events: tuple[EventView, ...] = Field(description="Every event, newest first.")
    provisions: tuple[str, ...] = Field(description="Every touched top-level location.")


def _no_act(reason: str) -> ActDetail:
    return ActDetail(
        unavailable=(reason,),
        corpus=None,
        key=None,
        title=None,
        index=None,
        index_sha256=None,
        window=None,
        events=(),
        provisions=(),
    )


def describe_act(record: Record, act: str) -> ActDetail:
    """One act as its indexes state it."""
    row = record.act_row(act)
    if isinstance(row, Unavailable):
        return _no_act(row.reason)
    index = record.act(act)
    if isinstance(index, Unavailable):
        return _no_act(index.reason)
    links = Links(record, index.corpus, index.key)
    return ActDetail(
        unavailable=(),
        corpus=index.corpus,
        key=index.key,
        title=index.title,
        index=row.index,
        index_sha256=row.index_sha256,
        window=window(row, index),
        events=tuple(EventView.of(event, links) for event in index.events),
        provisions=tuple(index.provisions),
    )


class EventDetail(BaseModel):
    """One event: its index row, its payload's corroboration, and its rows."""

    model_config = _FROZEN

    view: EventView = Field(description="The event's index row as stored, with its page.")
    sha256: str | None = Field(description="Hex sha256 of the payload bytes read now.")
    matches_index: bool | None = Field(
        description="False when the payload's bytes differ from what the index states: the "
        "repository is being rewritten. Null when the payload could not be read."
    )
    corroboration: Corroboration | None = Field(
        description="The payload's corroboration as stored: each signal's units, the pairwise "
        "agreements, the disagreements and the units only one signal names; null when the "
        "payload records none or could not be read."
    )
    rows: tuple[ChangeRow, ...] = Field(description="This page of its rows, in document order.")


class EventResult(BaseModel):
    """What `get_event` returns."""

    model_config = _FROZEN

    disclaimer: str = Field(default=DISCLAIMER, description="Not legal advice.")
    unavailable: tuple[str, ...] = Field(description="What could not be read, in words.")
    event: EventDetail | None = Field(description="The event; null when it could not be read.")
    events: Events
    next_cursor: NextCursor
    omitted: int = Field(default=0, ge=0, description="The event's rows after this page.")
    resolved: Resolved = ()


def _no_event(reason: str, resolved: tuple[str, ...] = ()) -> EventResult:
    return EventResult(
        unavailable=(reason,), event=None, events={}, next_cursor=None, resolved=resolved
    )


def get_event(
    record: Record, act: str, version: str, limit: int = EVENT_LIMIT, cursor: str | None = None
) -> EventResult:
    """The event of `act` that produced `version`, named by version or by entry key, paged."""
    named = resolve_act(record, act)
    resolved = notes(named)
    if named.key is None:
        return _no_event(named.unavailable[0], resolved)
    index = record.act(named.name)
    if isinstance(index, Unavailable):
        return _no_event(index.reason, resolved)
    event = Record.event(index, version)
    if isinstance(event, Unavailable):
        return _no_event(event.reason, resolved)
    links = Links(record, index.corpus, index.key)
    name = event_key(index.corpus, index.key, event.to_version)
    paged = page_rows(
        [row for row in rows_of(index, links) if row.event == name], limit, cursor, EVENT_LIMIT_MAX
    )
    if isinstance(paged, str):
        return _no_event(paged, resolved)
    read = record.payload(event.path, event.sha256)
    stored = None if isinstance(read, Unavailable) else read
    detail = EventDetail(
        view=EventView.of(event, links),
        sha256=None if stored is None else stored.sha256,
        matches_index=None if stored is None else stored.matches_index,
        corroboration=None if stored is None else stored.payload.corroboration,
        rows=paged.rows,
    )
    return EventResult(
        unavailable=(read.reason,) if isinstance(read, Unavailable) else (),
        event=detail,
        events=events_of(paged.rows, event_refs(index, links)),
        next_cursor=paged.next_cursor,
        omitted=paged.omitted,
        resolved=resolved,
    )


class DisputeGroup(BaseModel):
    """The disputed rows that share one `dispute_reason` code."""

    model_config = _FROZEN

    reason: str | None = Field(description="The stored `dispute_reason` code.")
    sentence: str | None = Field(description="What that code means, as the site prints it.")
    rows: tuple[ChangeRow, ...] = Field(description="The rows, by act, newest event first.")


class DisputesResult(BaseModel):
    """Disputed rows grouped by reason."""

    model_config = _FROZEN

    disclaimer: str = Field(default=DISCLAIMER, description="Not legal advice.")
    unavailable: tuple[str, ...] = Field(description="What could not be read, in words.")
    groups: tuple[DisputeGroup, ...] = Field(
        description="This page's rows, one group per reason code, by code."
    )
    events: Events
    next_cursor: NextCursor
    omitted: int = Field(ge=0, description="Disputed rows after this page.")
    resolved: Resolved = ()


def _no_disputes(*reasons: str, resolved: tuple[str, ...] = ()) -> DisputesResult:
    return DisputesResult(
        unavailable=reasons, groups=(), events={}, next_cursor=None, omitted=0, resolved=resolved
    )


def list_disputed(
    record: Record,
    act: str | None = None,
    reason: str | None = None,
    limit: int = 200,
    cursor: str | None = None,
) -> DisputesResult:
    """Every disputed row, optionally of one act or one reason, grouped by `dispute_reason`."""
    if reason is not None and reason not in REASON_SENTENCES:
        codes = ", ".join(sorted(REASON_SENTENCES))
        return _no_disputes(f"no dispute_reason {reason!r} is published; the codes are {codes}")
    names: list[str]
    read = None if act is None else resolve_act(record, act)
    resolved = notes(read)
    if read is not None:
        if read.key is None:
            return _no_disputes(*read.unavailable, resolved=resolved)
        names = [read.name]
    else:
        root = record.root()
        if isinstance(root, Unavailable):
            return _no_disputes(root.reason)
        names = [f"{row.corpus}/{row.key}" for row in root.acts]
    unavailable: list[str] = []
    disputed: list[ChangeRow] = []
    refs: dict[str, EventRef] = {}
    for name in names:
        index = record.act(name)
        if isinstance(index, Unavailable):
            unavailable.append(index.reason)
            continue
        links = Links(record, index.corpus, index.key)
        refs.update(event_refs(index, links))
        disputed.extend(
            row
            for row in rows_of(index, links)
            if row.row.disputed and (reason is None or row.row.dispute_reason == reason)
        )
    paged = page_rows(disputed, limit, cursor, DISPUTED_LIMIT_MAX)
    if isinstance(paged, str):
        return _no_disputes(*unavailable, paged, resolved=resolved)
    kept = paged.rows
    codes_seen = sorted({row.row.dispute_reason for row in kept}, key=lambda code: code or "")
    groups = tuple(
        DisputeGroup(
            reason=code,
            sentence=reason_sentence(code),
            rows=tuple(row for row in kept if row.row.dispute_reason == code),
        )
        for code in codes_seen
    )
    return DisputesResult(
        unavailable=tuple(unavailable),
        groups=groups,
        events=events_of(kept, refs),
        next_cursor=paged.next_cursor,
        omitted=paged.omitted,
        resolved=resolved,
    )
