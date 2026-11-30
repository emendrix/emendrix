"""What a query names outright, read before any ranking: a provision, an act, or an identifier.

Three forms are read, and nothing else is guessed:

- an act, named by its label, an alias or its key (case ignored), followed or preceded by a
  reference `parse_location` accepts: `MDR 10(9)`, `House rules Article 2`, `Annex IV 32017R0745`.
  A reference that starts with a digit is read as an article (`10(9)` as `Article 10(9)`). A
  reference deeper than that, `MDR 10(9)(a)`, is read to the deepest prefix `parse_location`
  accepts by dropping parenthesised groups from its end, and what was dropped is kept as unread;
- an act named alone;
- a CAS or EC number, bare or after `CAS`/`EC`, that some loaded table row carries.

The longest act name that opens the query is tried first, then the longest that closes it. An act
followed by anything that is not a reference resolves to nothing, and nothing but a trailing
parenthesised group is ever dropped, so `Article 6 bis` never falls back to the act. Keyword
search does not see coordinates (`AR 10` is not a word to the `english` configuration), which is
why this runs first.
"""

from __future__ import annotations

import re
from typing import Final

from pydantic import BaseModel, ConfigDict

from emendrix_record.locations import parse_location, site_label
from emendrix_service.db import Tx
from emendrix_service.db import search_read as read
from emendrix_service.search.models import Resolved
from emendrix_service.search.query_rows import ActFilter, ActName, ChangeKey, UnitKey

__all__ = [
    "Resolution",
    "act_named",
    "identifier",
    "matches_act",
    "resolve",
    "unit_of",
    "unread_note",
]

_FROZEN = ConfigDict(frozen=True)

CAS: Final = re.compile(r"(?:cas[\s:]*)?(\d{2,7}-\d{2}-\d)", re.IGNORECASE)
EC: Final = re.compile(r"(?:ec[\s:]*)?(\d{3}-\d{3}-\d)", re.IGNORECASE)
_LAST_GROUP: Final = re.compile(r"\([^()]+\)$")


class Resolution(BaseModel):
    """What the query named, and the units and changes that answer it first."""

    model_config = _FROZEN

    resolved: Resolved
    units: tuple[UnitKey, ...] = ()
    """The units listed first, by act and unit; for a provision, its unit."""
    location: str | None = None
    """The node to show, for a provision; the unit itself otherwise."""
    changes: tuple[ChangeKey, ...] = ()
    """The changes an identifier names."""
    unread: str = ""
    """The parenthesised groups dropped from the end of a provision reference to read it."""


def unit_of(location: str) -> str:
    """The top-level unit a canonical location lies in: its first role and value."""
    return " ".join(location.split(" ")[:2])


def identifier(query: str) -> str | None:
    """`cas:<n>` or `ec:<n>` when the whole query is one such number, else `None`."""
    for scheme, pattern in (("cas", CAS), ("ec", EC)):
        found = pattern.fullmatch(query.strip())
        if found:
            return f"{scheme}:{found.group(1)}"
    return None


def _names(act: ActName) -> tuple[str, ...]:
    return tuple(name.casefold() for name in (act.label, act.act_key, *act.aliases) if name)


def _split(query: str, acts: tuple[ActName, ...]) -> tuple[ActName, str] | None:
    """The act a query opens with, or else closes with, and the rest of the query."""
    folded = query.casefold()
    opening: list[tuple[int, ActName, str]] = []
    closing: list[tuple[int, ActName, str]] = []
    for act in acts:
        for name in _names(act):
            if folded == name or folded.startswith(name + " "):
                opening.append((len(name), act, query[len(name) :].strip()))
            elif folded.endswith(" " + name):
                closing.append((len(name), act, query[: len(query) - len(name)].strip()))
    for found in (opening, closing):
        if found:
            _, act, rest = max(found, key=lambda item: item[0])
            return act, rest
    return None


def _reference(rest: str) -> tuple[str, str] | None:
    """The canonical location `rest` names, and the trailing groups dropped to read it.

    A point below a paragraph is spelled two ways in the record, so it is never mapped to one;
    the reference is read to its paragraph instead, and only a trailing `(…)` is ever dropped.
    """
    reference = f"Article {rest}" if rest[:1].isdigit() else rest
    dropped = ""
    while True:
        location = parse_location(reference)
        if location is not None:
            return location, dropped
        group = _LAST_GROUP.search(reference)
        if group is None:
            return None
        reference, dropped = reference[: group.start()], group.group() + dropped


def act_named(act: ActFilter, acts: tuple[ActName, ...]) -> ActName | None:
    """The loaded act an `ActFilter` names, if any."""
    corpus, key = act
    for found in acts:
        if found.act_key == key and corpus in (None, found.corpus):
            return found
    return None


def matches_act(resolution: Resolution, act: ActFilter | None) -> bool:
    """Whether what was named lies in the act a search is limited to; an identifier always does,
    its changes being filtered by act afterwards."""
    found = resolution.resolved
    if act is None or found.kind == "identifier":
        return True
    return found.act == act[1] and act[0] in (None, found.corpus)


def _act(act: ActName, location: str | None) -> Resolved:
    return Resolved(
        kind="act" if location is None else "provision",
        corpus=act.corpus,
        act=act.act_key,
        act_label=act.label,
        location=location,
        label=None if location is None else site_label(location),
        identifier=None,
    )


async def resolve(tx: Tx, query: str, *, act: ActFilter | None = None) -> Resolution | None:
    """What `query` names outright, or `None`; with `act`, a bare reference names a node of it."""
    query = " ".join(query.split())
    number = identifier(query)
    if number is not None:
        hits = await read.identifier_hits(tx, number)
        if not hits:
            return None
        resolved = Resolved(
            kind="identifier",
            corpus=None,
            act=None,
            act_label=None,
            location=None,
            label=None,
            identifier=number,
        )
        units = tuple(dict.fromkeys((hit.corpus, hit.act_key, hit.unit) for hit in hits))
        changes = tuple((hit.event_key, hit.location, hit.occurrence) for hit in hits)
        return Resolution(resolved=resolved, units=units, changes=changes)
    acts = await read.act_names(tx)
    split = _split(query, acts)
    if split is None and act is not None:
        named = act_named(act, acts)
        split = None if named is None else (named, query)
    if split is None:
        return None
    found, rest = split
    if not rest:
        return Resolution(resolved=_act(found, None))
    reference = _reference(rest)
    if reference is None:
        return None
    location, unread = reference
    unit = (found.corpus, found.act_key, unit_of(location))
    return Resolution(
        resolved=_act(found, location), units=(unit,), location=location, unread=unread
    )


def unread_note(resolution: Resolution | None) -> str | None:
    """The one note saying what of a provision reference was not read, when anything was not."""
    if resolution is None or not resolution.unread:
        return None
    found = resolution.resolved
    return (
        f"Read as {found.label} of {found.act_label}; “{resolution.unread}” was not "
        "read, because a point below a paragraph is written two ways in the record and is not "
        "guessed."
    )
