"""Everything one amending act changed across the watched acts, grouped by amended act.

The record files a change under the act it amended and stores the amending acts a source
attributed it to by key alone, on the row. This tool groups those stored attributions by one
instrument: per amended act the events, the touched provisions and the disputed count, and,
when asked, the rows themselves, paged. The instrument is read from the site build's
`amending.json` by its key, number, label or title, matched exactly after folding case and
whitespace; without that file only a key is read. Nothing here works out what an instrument
did: a row is listed because a source named the key on it, and for no other reason.
"""

from __future__ import annotations

from os.path import commonprefix
from typing import Annotated, Final, Literal, NamedTuple

from mcp.server import MCPServer
from pydantic import BaseModel, ConfigDict, Field

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.naming import AmendingName
from emendrix_mcp.paging import NextCursor, Page, page_rows
from emendrix_mcp.resolving import Resolved
from emendrix_mcp.rows import ChangeRow, EventRef, Links, event_refs, rows_of
from emendrix_mcp.search_client import SearchClient
from emendrix_mcp.tools import tool
from emendrix_record.amending import AmendingRow
from emendrix_record.ordering import location_key
from emendrix_record.reads import Unavailable
from emendrix_record.record import Record
from emendrix_record.site_files import AMENDING_FILE

__all__ = [
    "AMENDING_LIMIT",
    "NAMED_BY",
    "NOT_PENDING",
    "AmendedAct",
    "AmendingResult",
    "amending_act",
    "register_amending_act",
]

_FROZEN = ConfigDict(frozen=True)
_CANDIDATES: Final = 5

AMENDING_LIMIT: Final = 100
AMENDING_LIMIT_MAX: Final = 500

NAMED_BY: Final = (
    "A change is listed here when a source attributed it to this act. The amending act's own "
    "text is the complete list, and it may amend acts or provisions the record does not watch."
)
NOT_PENDING: Final = (
    "Consolidations announced but not yet readable are not attributed to an amending act, so "
    "none are listed here."
)
PURPOSE: Final = (
    "Everything one amending act changed across the watched acts, by its key (`32026R1744`), "
    "number (`Regulation (EU) 2026/1744`) or label: per amended act the versions it made, the "
    "provisions it touched and how many are disputed, and with `view` `rows` the change rows "
    "themselves, paged by `cursor`."
)

View = Literal["rows", "summary"]


class AmendedAct(BaseModel):
    """One watched act, and what the stored rows attribute to the instrument in it."""

    model_config = _FROZEN

    act: str = Field(description="The amended act, as `corpus/key`.")
    label: str | None = Field(description="The catalogue's label for it; null if unknown.")
    url: str | None = Field(description="Its page from the catalogue; null if unknown.")
    events: tuple[str, ...] = Field(
        description="The events these rows belong to, by key in `events`, newest first."
    )
    touched: int = Field(ge=0, description="Distinct top-level provisions these rows touch.")
    disputed: int = Field(ge=0, description="How many of these rows are disputed.")
    provisions: tuple[str, ...] = Field(description="Those provisions, in document order.")


class AmendingResult(BaseModel):
    """What `amending_act` returns."""

    model_config = _FROZEN

    disclaimer: str = Field(default=DISCLAIMER, description="Not legal advice.")
    unavailable: tuple[str, ...] = Field(description="What could not be read, in words.")
    instrument: AmendingName | None = Field(
        description="The amending act read from `name`; null when no act was read."
    )
    named_by: str = Field(default=NAMED_BY, description="Why a change is listed here.")
    acts: tuple[AmendedAct, ...] = Field(default=(), description="Every amended act, by key.")
    rows: tuple[ChangeRow, ...] = Field(
        default=(),
        description="This page of the rows, by amended act, newest event first, then in "
        "document order; empty with `view` `summary`.",
    )
    events: dict[str, EventRef] = Field(
        default={},
        description="Every event `acts` names, by key, with its provenance and page, once.",
    )
    amending: dict[str, AmendingName] = Field(
        default={}, description="Every other amending act this page's rows cite, once, by key."
    )
    next_cursor: NextCursor = None
    omitted: int = Field(default=0, ge=0, description="Rows after this page.")
    sentence: str = Field(description="The answer, said in words.")
    resolved: Resolved = ()


def _fold(text: str) -> str:
    return " ".join(text.casefold().split())


def _names(row: AmendingRow) -> tuple[tuple[str, str], ...]:
    pairs = (("key", row.key), ("number", row.number), ("label", row.label), ("title", row.title))
    return tuple((how, name) for how, name in pairs if name)


def _nearest(rows: tuple[AmendingRow, ...], text: str) -> str:
    if not rows:
        return f"no amending act {text!r} is named, and {AMENDING_FILE} names none"
    folded = _fold(text)

    def score(row: AmendingRow) -> tuple[int, str]:
        return -max(len(commonprefix([folded, _fold(n)])) for _, n in _names(row)), row.key

    listed = "; ".join(f"{row.short} ({row.key})" for row in sorted(rows, key=score)[:_CANDIDATES])
    return (
        f"no amending act {text!r} is named in {AMENDING_FILE} or in the record; the amending "
        f"acts whose names share the most leading characters with it (a string rule, not a "
        f"match) are: {listed}"
    )


class _Read(NamedTuple):
    key: str | None
    row: AmendingRow | None
    note: str | None
    refused: str | None


def _read(rows: tuple[AmendingRow, ...] | None, text: str) -> _Read:
    """The instrument `text` names: a key exactly, else one name of one row after folding."""
    given = text.strip()
    if rows is None:
        return _Read(given, None, None, None)
    exact = [row for row in rows if row.key == given]
    if exact:
        return _Read(given, exact[0], None, None)
    folded = _fold(text)
    hits: dict[str, tuple[AmendingRow, str]] = {}
    for row in rows:
        for how, name in _names(row):
            if _fold(name) == folded:
                hits.setdefault(row.key, (row, how))
    if len(hits) > 1:
        named = ", ".join(f"{row.short} ({row.key})" for row, _ in hits.values())
        refused = f"{text!r} names more than one amending act ({named}); give its key"
        return _Read(None, None, None, refused)
    if hits:
        ((row, how),) = hits.values()
        note = f"amending act {text!r} read as {row.key}, by its {how}"
        return _Read(row.key, row, note, None)
    return _Read(given, None, None, _nearest(rows, text))


def _group(name: str, rows: list[ChangeRow], links: Links) -> AmendedAct:
    listing = links.listing
    provisions = sorted({row.location for row in rows}, key=location_key)
    return AmendedAct(
        act=name,
        label=None if listing is None else listing.label or None,
        url=None if listing is None else listing.url or None,
        events=tuple(dict.fromkeys(row.event for row in rows)),
        touched=len(provisions),
        disputed=sum(row.row.disputed for row in rows),
        provisions=tuple(provisions),
    )


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def _sentence(short: str, acts: tuple[AmendedAct, ...]) -> str:
    if not acts:
        return f"No recorded change in the watched acts names {short}. {NOT_PENDING}"
    events = sum(len(act.events) for act in acts)
    return (
        f"{short} changed {_count(len(acts), 'watched act')} in {_count(events, 'version')}. "
        f"{NOT_PENDING}"
    )


def _refused(reason: str, unavailable: tuple[str, ...], text: str) -> AmendingResult:
    said = f"No amending act was read from {text!r}."
    return AmendingResult(unavailable=(*unavailable, reason), instrument=None, sentence=said)


def _watched(record: Record, row: AmendingRow | None) -> list[str] | Unavailable:
    if row is not None:
        return sorted(row.amends)
    root = record.root()
    if isinstance(root, Unavailable):
        return root
    return sorted(f"{act.corpus}/{act.key}" for act in root.acts)


def amending_act(
    record: Record,
    name: str,
    view: View = "rows",
    limit: int = AMENDING_LIMIT,
    cursor: str | None = None,
) -> AmendingResult:
    """The rows every watched act stores as attributed to the amending act `name`, grouped."""
    read_file = record.amending()
    known = None if isinstance(read_file, Unavailable) else read_file.acts
    unread = (read_file.reason,) if isinstance(read_file, Unavailable) else ()
    named = _read(known, name)
    if not named.key:
        return _refused(named.refused or f"no amending act {name!r} is named", unread, name)
    key = named.key
    targets = _watched(record, named.row)
    if isinstance(targets, Unavailable):
        return _refused(targets.reason, unread, name)
    unavailable = list(unread)
    rows: list[ChangeRow] = []
    acts: list[AmendedAct] = []
    refs: dict[str, EventRef] = {}
    for target in targets:
        index = record.act(target)
        if isinstance(index, Unavailable):
            unavailable.append(index.reason)
            continue
        links = Links(record, index.corpus, index.key)
        mine = [row for row in rows_of(index, links) if key in row.row.amending_acts]
        if not mine:
            continue
        acts.append(_group(target, mine, links))
        every = event_refs(index, links)
        refs.update({event: every[event] for event in acts[-1].events})
        rows.extend(mine)
    if named.refused is not None and not rows:
        return _refused(named.refused, (), name)
    by_key = {} if known is None else {row.key: row for row in known}
    short = key if named.row is None else named.row.short
    paged = page_rows(rows if view == "rows" else [], limit, cursor, AMENDING_LIMIT_MAX)
    if isinstance(paged, str):
        unavailable.append(paged)
        paged = Page(rows=(), next_cursor=None, omitted=0)
    others = dict.fromkeys(
        each for row in paged.rows for each in row.row.amending_acts if each != key
    )
    return AmendingResult(
        unavailable=tuple(unavailable),
        instrument=AmendingName.of(key, named.row),
        acts=tuple(acts),
        rows=paged.rows,
        events=refs,
        amending={each: AmendingName.of(each, by_key.get(each)) for each in others},
        next_cursor=paged.next_cursor,
        omitted=paged.omitted,
        sentence=_sentence(short, tuple(acts)),
        resolved=() if named.note is None else (named.note,),
    )


def register_amending_act(server: MCPServer, record: Record, search: SearchClient | None) -> None:
    """Register `amending_act` on `server`; it asks no search service, whatever `search` is."""

    @tool(server, "amending_act", PURPOSE)
    def amending_act_tool(
        name: Annotated[str, Field(description="Its key, official number, label or title.")],
        view: Annotated[View, Field(description="`rows`, or `summary` for the groups.")] = "rows",
        limit: Annotated[
            int,
            Field(description=f"At most this many rows, 1 to 500; {AMENDING_LIMIT} by default."),
        ] = AMENDING_LIMIT,
        cursor: Annotated[
            str | None,
            Field(description="The opaque `next_cursor` of the previous page; none for the first."),
        ] = None,
    ) -> AmendingResult:
        return amending_act(record, name, view, limit, cursor)
