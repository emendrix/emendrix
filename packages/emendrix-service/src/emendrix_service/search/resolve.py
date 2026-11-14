"""What a query names outright, read before any ranking: a provision, an act, or an identifier.

Three forms are read, and nothing else is guessed:

- an act, named by its label, an alias or its key (case ignored), followed or preceded by a
  reference `parse_location` accepts: `MDR 10(9)`, `House rules Article 2`, `Annex IV 32017R0745`.
  A reference that starts with a digit is read as an article (`10(9)` as `Article 10(9)`);
- an act named alone;
- a CAS or EC number, bare or after `CAS`/`EC`, that some loaded table row carries.

The longest act name that opens the query is tried first, then the longest that closes it. An act
followed by anything that is not a reference resolves to nothing, so `Article 6(1)(a)`, which
`parse_location` refuses, never falls back to the act. Keyword search does not see coordinates
(`AR 10` is not a word to the `english` configuration), which is why this runs first.
"""

from __future__ import annotations

import re
from typing import Final

from pydantic import BaseModel, ConfigDict

from emendrix_record.locations import human, parse_location
from emendrix_service.db import Tx
from emendrix_service.db import search_read as read
from emendrix_service.search.models import Resolved
from emendrix_service.search.query_rows import ActFilter, ActName, ChangeKey, UnitKey

__all__ = ["Resolution", "act_named", "identifier", "matches_act", "resolve", "unit_of"]

_FROZEN = ConfigDict(frozen=True)

CAS: Final = re.compile(r"(?:cas[\s:]*)?(\d{2,7}-\d{2}-\d)", re.IGNORECASE)
EC: Final = re.compile(r"(?:ec[\s:]*)?(\d{3}-\d{3}-\d)", re.IGNORECASE)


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


def _reference(rest: str) -> str | None:
    return parse_location(f"Article {rest}" if rest[:1].isdigit() else rest)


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
        label=None if location is None else human(location),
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
    location = _reference(rest)
    if location is None:
        return None
    unit = (found.corpus, found.act_key, unit_of(location))
    return Resolution(resolved=_act(found, location), units=(unit,), location=location)
