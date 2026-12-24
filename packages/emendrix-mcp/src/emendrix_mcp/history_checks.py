"""What a provision's history is checked against when it has no row: existence and neighbours.

`guard` asks the search service, with one text lookup of `max_chars=1`, whether the newest
stored version of an act has a provision, and answers one of four states with the version read
and the reason; it never raises. `related` lists the touched units numbered like the one asked,
related by numbering only, and `candidates` the stored locations nearest a missing one in
document order: both are string rules over stored locations, never a match on meaning.
"""

from __future__ import annotations

import re
from bisect import bisect_left
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from emendrix_mcp.rows import Links
from emendrix_mcp.search_client import SearchClient
from emendrix_mcp.tools import NO_SERVICE
from emendrix_record.models import ActIndex
from emendrix_record.ordering import location_key
from emendrix_record.reads import Unavailable

__all__ = ["HistoryState", "RelatedUnit", "candidates", "guard", "related"]

_FROZEN = ConfigDict(frozen=True)

HistoryState = Literal["changed", "unchanged", "deleted", "not_a_provision", "unchecked"]

_CANDIDATES: Final = 5
_STEM: Final = re.compile(r"(\d+|[IVXLCDM]+)([a-z]*)")


class RelatedUnit(BaseModel):
    """A unit numbered like the one asked, with its newest recorded change."""

    model_config = _FROZEN

    location: str = Field(description="The unit's canonical location, as the index files it.")
    newest_version: str = Field(description="The version its newest recorded change produced.")
    change_type: str = Field(description="That change's type, as stored.")
    provision_url: str | None = Field(description="The unit's page from the catalogue.")


def related(index: ActIndex, links: Links, unit: str) -> tuple[RelatedUnit, ...]:
    """The touched units of the same role whose number is `unit`'s, lettered or not."""
    role, _, value = unit.partition(" ")
    asked = _STEM.fullmatch(value)
    if asked is None:
        return ()
    found: list[RelatedUnit] = []
    for location in sorted(index.provisions, key=location_key):
        other_role, _, other = location.partition(" ")
        stem = _STEM.fullmatch(other)
        filed = index.provisions[location]
        if location == unit or other_role != role or stem is None or not filed:
            continue
        if stem.group(1) == asked.group(1):
            newest = filed[0]
            found.append(
                RelatedUnit(
                    location=location,
                    newest_version=newest.version,
                    change_type=newest.change_type,
                    provision_url=links.provision(location)[0],
                )
            )
    return tuple(found)


def candidates(index: ActIndex, links: Links, location: str) -> tuple[str, ...]:
    """The stored locations nearest `location` in document order, on either side."""
    stored = set(index.provisions) | set(links.listing.provisions if links.listing else ())
    pool = sorted(stored - {location}, key=location_key)
    at = bisect_left([location_key(each) for each in pool], location_key(location))
    left, right = at - 1, at
    chosen: list[str] = []
    while len(chosen) < _CANDIDATES and (left >= 0 or right < len(pool)):
        if right < len(pool) and (left < 0 or right - at <= at - 1 - left):
            chosen.append(pool[right])
            right += 1
        else:
            chosen.append(pool[left])
            left -= 1
    return tuple(sorted(chosen, key=location_key))


async def guard(
    client: SearchClient | None, act: str, location: str
) -> tuple[HistoryState, str | None, str]:
    """`(state, version, why)`: whether the newest stored version of `act` has `location`.

    `state` is `unchanged` when it has, `deleted` when that version's source marks the
    provision's unit as deleted, `not_a_provision` when the service read a version that has not,
    and `unchecked` when no service answered for the act. `why` is '' when it has, and for a
    deletion the service's own sentence, which carries no full stop.
    """
    if client is None:
        return "unchecked", None, NO_SERVICE
    found = await client.text({"act": act, "location": location, "max_chars": 1})
    if isinstance(found, Unavailable):
        return "unchecked", None, found.reason
    if found.page is not None:
        return "unchanged", found.version, ""
    why = "; ".join(found.unavailable) or "the search service returned no text"
    if found.deleted is not None:
        return "deleted", found.deleted.absent_from, why
    if found.corpus is not None and found.version is not None:
        return "not_a_provision", found.version, why
    return "unchecked", None, why
