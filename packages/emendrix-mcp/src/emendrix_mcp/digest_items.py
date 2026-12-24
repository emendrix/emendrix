"""The items of a dependency check, read as acts and provisions, and the acts they name.

An item is a citation as written (`House rules Article 2`, `toy/house-rules AR 2`) or an
`{act, location}` object. A citation is read by `resolving.read_citation`; an object by
`resolve_act` and `resolve_location`. Reading an item is a string rule over stored names and
the reference grammar, and an item is never guessed:

- an act the record names, with or without a provision that reads, is read;
- a provision with no act, or text that names no provision the grammar reads, is `unread`;
- a citation that names no watched act is `not_watched` when, split at an `Article`, `Art`,
  `Annex`, `AR` or `AN` word (or at ` of ` after one that opens it), its provision part reads,
  or when it holds no such word and does not open with a part of an act the grammar does not
  read (`Recital`, `Point`, …); otherwise it is `unread`.

Each act named is read once, its rows kept when they pass the date test. Whether a provision
exists is asked of the search service only, since the act index lists touched provisions alone.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from emendrix_mcp.basis import Basis, admitted
from emendrix_mcp.history_checks import candidates, guard
from emendrix_mcp.resolving import (
    FORMS,
    ActRead,
    notes,
    read_citation,
    resolve_act,
    resolve_location,
)
from emendrix_mcp.rows import ChangeRow, EventRef, Links, event_refs
from emendrix_mcp.search_client import SearchClient
from emendrix_mcp.watermark import Watermark
from emendrix_record.models import ActIndex
from emendrix_record.reads import Unavailable
from emendrix_record.record import Record

__all__ = [
    "ActRows",
    "ActsRead",
    "Exists",
    "Item",
    "ItemObject",
    "ItemRead",
    "existences",
    "read_acts",
    "read_item",
]

_PROVISION_WORD: Final = re.compile(r"(?:^|\s)(?:(?i:article|art\.?|annex)|AR|AN)(?=\s|\d|$)")
_OTHER_PART: Final = re.compile(
    r"(?i)^(?:recitals?|points?|paragraphs?|subparagraphs?|entry|entries|sections?|chapters?"
    r"|titles?|parts?|items?|footnotes?)\b"
)
_UNREAD_REASON: Final = (
    "a point below a paragraph is written two ways in the record and is not guessed"
)
_OF: Final = re.compile(r"(?i)\s+of(?:\s+the)?\s+")


class ItemObject(BaseModel):
    """An item given as an act and, optionally, a provision of it."""

    model_config = ConfigDict(frozen=True)

    act: str = Field(description="The act's key, `corpus/key`, label, long name or alias.")
    location: str | None = Field(
        default=None, description=f"A provision, as {FORMS}; without it, the whole act is checked."
    )


Item = str | ItemObject


@dataclass(frozen=True)
class ItemRead:
    """How one item was read: the act, the canonical location, and why it was not, if not."""

    asked: str
    act: ActRead | None
    location: str | None
    unread: str
    status_if_unread: Literal["not_watched", "unread"] | None
    why: str
    resolved: tuple[str, ...]


def _asked(item: Item) -> str:
    if isinstance(item, str):
        return item
    return item.act if item.location is None else f"{item.act} {item.location}"


def _refused(asked: str, status: Literal["not_watched", "unread"], why: str) -> ItemRead:
    return ItemRead(asked, None, None, "", status, why, ())


def _object(record: Record, item: ItemObject) -> ItemRead:
    asked = _asked(item)
    act = resolve_act(record, item.act)
    if act.key is None:
        why = "; ".join(act.unavailable)
        ambiguous = why.startswith(f"{item.act!r} names more than one act")
        return _refused(asked, "unread" if ambiguous else "not_watched", why)
    if item.location is None:
        return ItemRead(asked, act, None, "", None, "", notes(act))
    place = resolve_location(item.location)
    if place.location is None:
        return ItemRead(asked, act, None, "", "unread", "; ".join(place.unavailable), notes(act))
    return ItemRead(asked, act, place.location, place.unread, None, "", notes(act, place))


def _unknown_act(record: Record, text: str) -> str | None:
    """The nearest-names sentence when `text` names a provision of an act the record lacks."""
    if _PROVISION_WORD.search(text) is None:
        if _OTHER_PART.match(text):
            return None
        return "; ".join(resolve_act(record, text).unavailable)
    for found in _PROVISION_WORD.finditer(text):
        head, tail = text[: found.start()].strip(), text[found.start() :].strip()
        if not head:
            split = _OF.split(tail, maxsplit=1)
            if len(split) != 2:
                continue
            tail, head = split
        if resolve_location(tail).location is not None:
            return "; ".join(resolve_act(record, head).unavailable)
    return None


def _citation(record: Record, asked: str, text: str) -> ItemRead:
    read = read_citation(record, text)
    if read.act is None:
        if read.status == "location_only":
            why = "it names a provision but no act; name the act too"
            return _refused(asked, "unread", why)
        unknown = _unknown_act(record, text)
        if unknown:
            return _refused(asked, "not_watched", unknown)
        why = "it names no watched act and no provision this server reads; name one as "
        return _refused(asked, "unread", f"{why}{FORMS}, with its act")
    act, location, unread = read.act, read.location, read.unread
    if read.status == "not_a_reference" or (location is None and unread):
        why = f"{unread!r} is not a provision reference this server reads; name one as {FORMS}"
        return ItemRead(asked, act, None, unread, "unread", why, notes(act))
    resolved = notes(act)
    if location is not None and text not in (f"{act.name} {location}", f"{act.key} {location}"):
        note = f"{asked!r} read as {location} of {act.name}"
        if unread:
            note += f"; “{unread}” was not read, because {_UNREAD_REASON}"
        resolved = (*resolved, note)
    return ItemRead(asked, act, location, unread, None, "", resolved)


def read_item(record: Record, item: Item) -> ItemRead:
    """`item` read as an act and, if it names one, a canonical provision."""
    if isinstance(item, ItemObject):
        return _object(record, item)
    return _citation(record, item, " ".join(item.split()))


@dataclass(frozen=True)
class ActRows:
    """One act's rows that pass the date test, newest first; no index when none is stored."""

    index: ActIndex | None
    links: Links
    rows: tuple[ChangeRow, ...]


@dataclass(frozen=True)
class ActsRead:
    """Every act the items name, read once, and every event seen, for the next watermark."""

    acts: dict[str, ActRows | str]
    refs: dict[str, EventRef]
    seen: tuple[tuple[date, str], ...]
    unavailable: tuple[str, ...]


def read_acts(
    record: Record,
    names: Sequence[str],
    since: date | None,
    mark: Watermark | None,
    basis: Basis,
    include_disputed: bool,
) -> ActsRead:
    """Each act's index read once; an act the catalogue watches with no record has no rows."""
    acts: dict[str, ActRows | str] = {}
    refs: dict[str, EventRef] = {}
    seen = [] if mark is None else [(mark.day, key) for key in mark.keys]
    unavailable: list[str] = []
    for name in names:
        corpus, _, key = name.partition("/")
        links = Links(record, corpus, key)
        index = record.act(name)
        if isinstance(index, Unavailable):
            if isinstance(record.act_row(name), Unavailable):
                acts[name] = ActRows(None, links, ())
            else:
                acts[name] = index.reason
                unavailable.append(index.reason)
            continue
        given = event_refs(index, links)
        refs.update(given)
        seen.extend((ref.updated_on, event) for event, ref in given.items())
        kept = admitted(index, links, since, mark, basis, include_disputed)
        kept.sort(key=lambda each: (-each[0].toordinal(), each[1]))
        acts[name] = ActRows(index, links, tuple(row for _, _, row in kept))
    return ActsRead(acts, refs, tuple(seen), tuple(unavailable))


Exists = Literal["yes", "no", "unchecked"]
Checked = tuple[Exists, tuple[str, ...], str]

CHECKS_MAX: Final = 100
CHECKS_AT_ONCE: Final = 8
NOT_CHECKED: Final = "Existence was not checked past the first 100 items."


async def _existence(
    client: SearchClient | None, read: ItemRead, act: ActRows, gate: asyncio.Semaphore
) -> Checked:
    """Whether the newest stored version has the item's provision, as the search service says."""
    act_name = "" if read.act is None else read.act.name
    location = read.location or ""
    async with gate:
        state, version, why = await guard(client, act_name, location)
    if state == "unchanged":
        return "yes", (), f"The newest stored version ({version}) has {location}."
    if state == "deleted":
        return "no", (), f"{why}."
    if state == "not_a_provision":
        near = () if act.index is None else candidates(act.index, act.links, location)
        said = f"The newest stored version ({version}) has no provision {location}"
        return "no", near, f"{said}; `candidates` lists the nearest stored locations."
    return "unchecked", (), f"Whether {location} exists was not checked: {why}."


async def existences(
    client: SearchClient | None, wanted: Sequence[tuple[ItemRead, ActRows]]
) -> list[Checked]:
    """`(exists, candidates, sentence)` for each item, at most 8 asked at once and 100 in all."""
    gate = asyncio.Semaphore(CHECKS_AT_ONCE)
    found = await asyncio.gather(
        *(_existence(client, read, act, gate) for read, act in wanted[:CHECKS_MAX])
    )
    unchecked: Checked = ("unchecked", (), NOT_CHECKED)
    return [*found, *[unchecked] * (len(wanted) - len(found))]
