"""Many provisions at once: which have a recorded change since a date or since a watermark.

Each item is read, and each act's index read once however many items name it, by
`digest_items.py`. A row answers an item when it passes the date test and `location_rule`
matches it (an item naming only an act matches every row); nothing ranks, guesses or reads
text. With no such row an item is `pending` when its act has a consolidation waiting, else
`no_change_recorded`, and for a provision the search service is asked whether the newest stored
version has it, because the index lists only touched provisions. The answer pages over items,
and its `watermark` covers every event of every act the items name, so the next call that
passes it back starts after everything this one could see.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Annotated, Final, Literal

from mcp.server import MCPServer
from pydantic import BaseModel, ConfigDict, Field

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.digest_items import (
    ActRows,
    Exists,
    Item,
    ItemRead,
    existences,
    read_acts,
    read_item,
)
from emendrix_mcp.freshness import PENDING, Freshness, WaitingView, freshness
from emendrix_mcp.naming import Amending, amending_of
from emendrix_mcp.paging import Events, NextCursor, events_of, page_rows
from emendrix_mcp.resolving import Resolved
from emendrix_mcp.rows import ChangeRow, EventRef
from emendrix_mcp.search_client import SearchClient
from emendrix_mcp.tools import tool
from emendrix_mcp.tools_read import Basis
from emendrix_mcp.watermark import encode_watermark, position
from emendrix_record.matching import location_rule
from emendrix_record.record import Record

__all__ = ["DigestResult", "ItemAnswer", "ItemStatus", "changes_to", "register_changes_to"]

_FROZEN = ConfigDict(frozen=True)

ItemStatus = Literal["changed", "pending", "no_change_recorded", "not_watched", "unread"]
Rule = Literal["act", "at", "inside", "container"]

ITEMS_MAX: Final = 500
ROWS_PER_ITEM: Final = 5


class ItemAnswer(BaseModel):
    """One item, answered by one status, with its matching rows newest first."""

    model_config = _FROZEN

    item: str = Field(description="The item as given.")
    status: ItemStatus = Field(description="What the record says of the item.")
    sentence: str = Field(description="The status, said in words.")
    act: str | None = Field(description="`corpus/key` of the act read; null when none was.")
    location: str | None = Field(description="The canonical provision read; null for an act.")
    unread: str = Field(description="What of the item was not read; '' when all of it was.")
    rule: Rule | None = Field(default=None, description="How the newest row matched the item.")
    rows: tuple[ChangeRow, ...] = Field(
        default=(), description=f"The newest {ROWS_PER_ITEM} matching rows, newest first."
    )
    rows_omitted: int = Field(default=0, ge=0, description="Older matching rows not listed.")
    exists: Exists | None = Field(default=None, description="Is it in the newest stored version?")
    candidates: tuple[str, ...] = Field(
        default=(), description="When `exists` is `no`, the nearest stored locations."
    )
    resolved: Resolved = ()


class DigestResult(BaseModel):
    """Every item answered in the order given, a page at a time, and where to start next."""

    model_config = _FROZEN

    disclaimer: str = Field(default=DISCLAIMER, description="Not legal advice.")
    unavailable: tuple[str, ...] = Field(description="What could not be read, in words.")
    since: date | None = Field(description="The earliest date compared; null for a watermark.")
    basis: Basis = Field(description="Which stored date was compared.")
    checked_through: date | None = Field(
        description="How far the poller had read the EU's notices, not the time of this answer."
    )
    waiting: dict[str, tuple[WaitingView, ...]] = Field(
        description="By `corpus/key`, announced versions of the acts named not yet readable."
    )
    freshness: str = Field(description="How fresh the answer is, in words.")
    items: tuple[ItemAnswer, ...] = Field(description="This page of items, in the order given.")
    events: Events
    amending: Amending = {}
    watermark: str | None = Field(
        description="Pass it back unchanged as `since_watermark` to see only what is newer; "
        "the same on every page, so keep it once the last page is read; null when the acts "
        "named have no event."
    )
    next_cursor: NextCursor
    omitted: int = Field(ge=0, description="Items after this page.")
    resolved: Resolved = ()


def _blank(read: ItemRead, status: ItemStatus, sentence: str) -> ItemAnswer:
    return ItemAnswer(
        item=read.asked,
        status=status,
        sentence=sentence,
        act=None if read.act is None else read.act.name,
        location=read.location,
        unread=read.unread,
        resolved=read.resolved,
    )


def _target(read: ItemRead) -> str:
    name = "" if read.act is None else read.act.name
    return name if read.location is None else f"{read.location} of {name}"


def _none(read: ItemRead, window: str) -> str:
    return f"No recorded change to {_target(read)} is in the window ({window})"


def _changed(read: ItemRead, act: ActRows, window: str) -> ItemAnswer | None:
    rows, rule = act.rows, "act"
    if read.location is not None:
        watched = read.location
        ruled = [
            (row, location_rule(row.location, row.row.changed_within, watched)) for row in rows
        ]
        rows = tuple(row for row, how in ruled if how is not None)
        rule = next((how for _, how in ruled if how is not None), "act")
    if not rows:
        return None
    counted = "1 recorded change" if len(rows) == 1 else f"{len(rows)} recorded changes"
    sentence = f"{counted} to {_target(read)} in the window ({window}), newest first."
    if len(rows) > ROWS_PER_ITEM:
        sentence += f" The newest {ROWS_PER_ITEM} are listed; `provision_history` gives each."
    shown, omitted = rows[:ROWS_PER_ITEM], len(rows) - min(len(rows), ROWS_PER_ITEM)
    update = {"rule": rule, "rows": shown, "rows_omitted": omitted}
    return _blank(read, "changed", sentence).model_copy(update=update)


def _pending(read: ItemRead, waiting: Sequence[WaitingView], window: str) -> ItemAnswer | None:
    versions = [
        "a version not yet named" if view.version is None else f"version {view.version}"
        for view in waiting
        if view.state == PENDING
    ]
    if not versions:
        return None
    named = f"{', '.join(versions)} {'awaits' if len(versions) == 1 else 'await'}"
    said = f"{_none(read, window)}; {named} consolidation, and whether it touches "
    said += f"{_target(read)} is not yet known."
    return _blank(read, "pending", said)


def _answer(read: ItemRead, act: ActRows | str | None, fresh: Freshness, window: str) -> ItemAnswer:
    if read.status_if_unread == "not_watched":
        said = f"{read.asked!r} names no act the record or the catalogue watches: {read.why}"
        return _blank(read, "not_watched", said)
    if read.status_if_unread is not None or not isinstance(act, ActRows) or read.act is None:
        why = act if isinstance(act, str) else read.why
        return _blank(read, "unread", f"{read.asked!r} could not be read: {why}")
    waiting = fresh.waiting.get(read.act.name, ())
    found = _changed(read, act, window) or _pending(read, waiting, window)
    if found is not None:
        return found
    said = f"{_none(read, window)}; it says nothing about any change outside it."
    return _blank(read, "no_change_recorded", said)


async def _checked(
    client: SearchClient | None,
    answers: list[ItemAnswer],
    reads: Sequence[ItemRead],
    acts: dict[str, ActRows | str],
) -> list[ItemAnswer]:
    """`answers` with `exists` on every `no_change_recorded` provision."""
    wanted = [
        (n, act)
        for n, answer in enumerate(answers)
        if answer.status == "no_change_recorded" and answer.location is not None
        for act in [acts.get(answer.act or "")]
        if isinstance(act, ActRows)
    ]
    results = await existences(client, [(reads[n], act) for n, act in wanted])
    done = list(answers)
    for (n, _), (exists, near, why) in zip(wanted, results, strict=True):
        update = {"exists": exists, "candidates": near, "sentence": f"{done[n].sentence} {why}"}
        done[n] = done[n].model_copy(update=update)
    return done


async def changes_to(
    record: Record,
    search: SearchClient | None,
    items: Sequence[Item],
    since: date | None = None,
    since_watermark: str | None = None,
    basis: Basis = "updated_on",
    include_disputed: bool = True,
    limit: int = 100,
    cursor: str | None = None,
) -> DigestResult:
    """Each item answered by its recorded changes since a date or a watermark, a page at a time."""
    mark = position(since, since_watermark, basis == "updated_on")
    if len(items) > ITEMS_MAX:
        mark = f"{len(items)} items were given and at most {ITEMS_MAX} are read in one call"
    reads = [] if isinstance(mark, str) else [read_item(record, item) for item in items]
    names = tuple(dict.fromkeys(read.act.name for read in reads if read.act is not None))
    fresh = freshness(record, names)

    def result(
        unavailable: Sequence[str],
        answers: Sequence[ItemAnswer] = (),
        refs: dict[str, EventRef] | None = None,
        watermark: str | None = None,
        next_cursor: str | None = None,
        omitted: int = 0,
    ) -> DigestResult:
        rows = [row for answer in answers for row in answer.rows]
        amending, unnamed = amending_of(record, rows)
        return DigestResult(
            unavailable=(*unavailable, *unnamed),
            since=since,
            basis=basis,
            checked_through=fresh.checked_through,
            waiting=fresh.waiting,
            freshness=fresh.sentence,
            items=tuple(answers),
            events=events_of(rows, refs or {}),
            amending=amending,
            watermark=watermark,
            next_cursor=next_cursor,
            omitted=omitted,
        )

    if isinstance(mark, str):
        return result((mark,))
    read = read_acts(record, names, since, mark, basis, include_disputed)
    paged = page_rows(reads, limit, cursor, ITEMS_MAX)
    if isinstance(paged, str):
        return result((*read.unavailable, paged))
    window = "newer than the watermark" if since is None else f"`{basis}` on or after {since}"
    answers = [
        _answer(item, read.acts.get(item.act.name) if item.act else None, fresh, window)
        for item in paged.rows
    ]
    answers = await _checked(search, answers, paged.rows, read.acts)
    watermark = encode_watermark(read.seen)
    return result(read.unavailable, answers, read.refs, watermark, paged.next_cursor, paged.omitted)


PURPOSE: Final = (
    "Check up to 500 provisions or acts at once, given as `{act, location}` or as written "
    "(`MDR Article 10(9)`), for recorded changes since a date or since a `watermark` an earlier "
    "answer returned. Each item is answered `changed` (with its rows), `pending`, "
    "`no_change_recorded` (with whether the provision exists), `not_watched` or `unread`, in "
    "the order given, paged by `cursor`. Store the returned `watermark` and pass it back as "
    "`since_watermark` to see only what is newer."
)


def register_changes_to(server: MCPServer, record: Record, search: SearchClient | None) -> None:
    """Register `changes_to` on `server`."""

    @tool(server, "changes_to", PURPOSE)
    async def changes_to_tool(
        items: Annotated[
            list[Item],
            Field(description="Up to 500 items: citations as written, or `{act, location}`."),
        ],
        since: Annotated[
            date | None, Field(description="The earliest date, YYYY-MM-DD; or `since_watermark`.")
        ] = None,
        since_watermark: Annotated[
            str | None, Field(description="A `watermark` an earlier answer returned, unchanged.")
        ] = None,
        basis: Annotated[Basis, Field(description="Which stored date to compare.")] = "updated_on",
        include_disputed: Annotated[bool, Field(description="Keep disputed rows.")] = True,
        limit: Annotated[int, Field(description="At most this many items, 1 to 500.")] = 100,
        cursor: Annotated[
            str | None, Field(description="The opaque `next_cursor` of the previous page.")
        ] = None,
    ) -> DigestResult:
        return await changes_to(
            record, search, items, since, since_watermark, basis, include_disputed, limit, cursor
        )
