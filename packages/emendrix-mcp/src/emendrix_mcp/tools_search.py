"""The search tools: provisions and changes by meaning and by words, and twins.

The two searches, and `provision_text` (answered in `tools_history.py`, registered here), ask the
search service through `search_client.py` and hand its answer over as it came; ranking there says
what is relevant to a query and never whether, which or how anything changed. Without a
configured service, or with one that does not answer, each answers with `unavailable` set. An
`act` filter is read by any of the act's names first and passed on as `corpus/key`.
`provision_twins` reads the twin maps the changelogs repository publishes and nothing else. A
twin is textually similar by a word ratio at or above the map's floor, and that is all a pair
says.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Annotated, Final

from mcp.server import MCPServer
from pydantic import BaseModel, ConfigDict, Field

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.resolving import (
    ACT_HELP,
    LOCATION_HELP,
    ActRead,
    Resolved,
    notes,
    pass_on,
    resolve_location,
)
from emendrix_mcp.search_client import Params, SearchClient
from emendrix_mcp.search_models import ChangeHit, ProvisionHit, SearchAnswer
from emendrix_mcp.tools import NO_SERVICE, tool
from emendrix_mcp.tools_history import TextResult, provision_text
from emendrix_record.reads import Unavailable
from emendrix_record.record import Record
from emendrix_record.twins import TwinAnswer, twin_of

__all__ = [
    "NO_SERVICE",
    "TWIN_SENTENCE",
    "ChangeSearch",
    "ProvisionSearch",
    "TwinsResult",
    "provision_twins",
    "register_search",
    "search_changes",
    "search_provisions",
]

_FROZEN = ConfigDict(frozen=True)

TWIN_SENTENCE: Final = (
    "A twin is a unit of another act that is textually similar to this one by the word ratio "
    "the map's method names, at or above its floor; it is not equivalent in law, and a pair "
    "says nothing about what either provision requires or whether one should change because "
    "the other did."
)

_EXCERPTS: Final = (
    "Each result is a coordinate, an excerpt of at most 300 characters, why it matched, the "
    "page that tells its history and the authority's text. An excerpt is not the provision's "
    "text. Each result's `text_args` are the arguments `provision_text` takes. A `similar` "
    "match is a similarity match, related wording and not a statement that the provision is "
    "about the query. A page's `next_cursor` is the value `cursor` takes; `unavailable` says "
    "why there is no answer."
)


class ProvisionSearch(BaseModel):
    """The search service's answer for provisions, or why there is none."""

    model_config = _FROZEN

    disclaimer: str = Field(default=DISCLAIMER, description="Not legal advice.")
    unavailable: tuple[str, ...] = Field(description="Why there is no answer, in words.")
    answer: SearchAnswer[ProvisionHit] | None = Field(description="The answer as served.")
    resolved: Resolved = ()


class ChangeSearch(BaseModel):
    """The search service's answer for recorded changes, or why there is none."""

    model_config = _FROZEN

    disclaimer: str = Field(default=DISCLAIMER, description="Not legal advice.")
    unavailable: tuple[str, ...] = Field(description="Why there is no answer, in words.")
    answer: SearchAnswer[ChangeHit] | None = Field(description="The answer as served.")
    resolved: Resolved = ()


class TwinsResult(BaseModel):
    """Every published twin of one unit, or why there is none."""

    model_config = _FROZEN

    disclaimer: str = Field(default=DISCLAIMER, description="Not legal advice.")
    unavailable: tuple[str, ...] = Field(description="Why there is no twin, in words.")
    meaning: str = Field(default=TWIN_SENTENCE, description="What a twin is, and is not.")
    answer: TwinAnswer | None = Field(
        description="Each map that pairs the unit, with the twin, the ratio, the method and its "
        "floor, and the differing passages as published."
    )
    resolved: Resolved = ()


def _day(value: date | None) -> str | None:
    return None if value is None else value.isoformat()


def _filter(record: Record, act: str | None) -> ActRead | None:
    return None if act is None else pass_on(record, act)


async def search_provisions(
    client: SearchClient | None,
    record: Record,
    query: str,
    act: str | None = None,
    in_force_on: date | None = None,
    limit: int = 10,
    cursor: str | None = None,
    sector: str | None = None,
) -> ProvisionSearch:
    """Provisions for `query`, as the search service ranks them."""
    read = _filter(record, act)
    resolved = notes(read)
    if read is not None and read.unavailable:
        return ProvisionSearch(unavailable=read.unavailable, answer=None, resolved=resolved)
    if client is None:
        return ProvisionSearch(unavailable=(NO_SERVICE,), answer=None, resolved=resolved)
    params: Params = {
        "q": query,
        "act": None if read is None else read.name,
        "in_force_on": _day(in_force_on),
        "limit": limit,
        "cursor": cursor,
        "sector": sector,
    }
    answer = await client.provisions(params)
    if isinstance(answer, Unavailable):
        return ProvisionSearch(unavailable=(answer.reason,), answer=None, resolved=resolved)
    return ProvisionSearch(unavailable=(), answer=answer, resolved=resolved)


async def search_changes(
    client: SearchClient | None,
    record: Record,
    query: str,
    act: str | None = None,
    since: date | None = None,
    limit: int = 10,
    cursor: str | None = None,
    sector: str | None = None,
) -> ChangeSearch:
    """Recorded changes for `query`, as the search service ranks them."""
    read = _filter(record, act)
    resolved = notes(read)
    if read is not None and read.unavailable:
        return ChangeSearch(unavailable=read.unavailable, answer=None, resolved=resolved)
    if client is None:
        return ChangeSearch(unavailable=(NO_SERVICE,), answer=None, resolved=resolved)
    params: Params = {
        "q": query,
        "act": None if read is None else read.name,
        "since": _day(since),
        "limit": limit,
        "cursor": cursor,
        "sector": sector,
    }
    answer = await client.changes(params)
    if isinstance(answer, Unavailable):
        return ChangeSearch(unavailable=(answer.reason,), answer=None, resolved=resolved)
    return ChangeSearch(unavailable=(), answer=answer, resolved=resolved)


def provision_twins(
    record: Record, changelogs: Path | None, act: str, location: str
) -> TwinsResult:
    """The units of other acts the published twin maps pair with `location` of `act`, read as
    its top-level unit."""
    read = pass_on(record, act)
    place = resolve_location(location)
    resolved = notes(read, place)
    if place.unit is not None and place.unit != place.location:
        resolved += (f"{place.location} lies in {place.unit}; twins pair top-level units",)
    if changelogs is None:
        why: tuple[str, ...] = ("no twin maps are configured on this server",)
    elif "/" not in read.name:
        why = read.unavailable or (f"the record holds no act {act!r}",)
    else:
        why = place.unavailable
    if why or place.unit is None or changelogs is None:
        return TwinsResult(unavailable=why, answer=None, resolved=resolved)
    corpus, key = read.name.split("/", 1)
    found = twin_of(changelogs, corpus, key, place.unit)
    if isinstance(found, Unavailable):
        return TwinsResult(unavailable=(found.reason,), answer=None, resolved=resolved)
    return TwinsResult(unavailable=(), answer=found, resolved=resolved)


_ACT = Annotated[str, Field(description=ACT_HELP)]
_LOCATION = Annotated[str, Field(description=LOCATION_HELP)]
_FILTER = Annotated[str | None, Field(description=f"One act; all when omitted. {ACT_HELP}")]
_LIMIT = Annotated[int, Field(description="Results per page, 1 to 25.")]
_CURSOR = Annotated[str | None, Field(description="The `next_cursor` of the previous page.")]
_SECTOR = Annotated[str | None, Field(description="An act `domain` as the catalogue spells it.")]


def register_search(
    server: MCPServer, record: Record, client: SearchClient | None, changelogs: Path | None
) -> None:
    """Register the four search tools on `server`, after the record's own."""

    @tool(
        server,
        "search_provisions",
        "Search the stored text of every provision of the held acts by meaning and by "
        "words; a query naming an act and a provision, or a CAS or EC number, is answered "
        f"first. Searches the version in force on `in_force_on`, else the current one. "
        f"{_EXCERPTS}",
    )
    async def search_provisions_tool(
        query: Annotated[str, Field(description="Words, a phrase, or an act and a provision.")],
        act: _FILTER = None,
        in_force_on: Annotated[
            date | None, Field(description="Search the version in force on this date.")
        ] = None,
        limit: _LIMIT = 10,
        cursor: _CURSOR = None,
        sector: _SECTOR = None,
    ) -> ProvisionSearch:
        return await search_provisions(
            client, record, query, act, in_force_on, limit, cursor, sector
        )

    @tool(
        server,
        "search_changes",
        "Search the recorded changes by meaning and by words, over each change's heading, "
        "its stored sentences and the text it left; `since` keeps changes in force on or "
        "after a date. Each result carries `disputed`, `heading` and `change_type` as "
        "stored, and its excerpt is the changed provision's own words (its former words "
        f"for a deletion), never a stored sentence. {_EXCERPTS}",
    )
    async def search_changes_tool(
        query: Annotated[str, Field(description="Words or a phrase.")],
        act: _FILTER = None,
        since: Annotated[
            date | None, Field(description="The earliest in-force date, YYYY-MM-DD.")
        ] = None,
        limit: _LIMIT = 10,
        cursor: _CURSOR = None,
        sector: _SECTOR = None,
    ) -> ChangeSearch:
        return await search_changes(client, record, query, act, since, limit, cursor, sector)

    @tool(
        server,
        "provision_text",
        "One provision's verbatim text, one provision per call: the version asked for, "
        "else the one in force on `at`, else the current one. The page is cut at "
        "`max_chars` (1 to 50000) with a marker '[… N characters omitted, continue with "
        "offset=M]' and paged by `offset`; `parts` names the locations below it, so a large "
        "annex is read a part per call. `pending` is true when an amendment is announced "
        "and not yet consolidated. Consolidated text is documentation; only the Official "
        "Journal is authentic. `unavailable` says why there is no text, `deleted` if deleted.",
    )
    async def provision_text_tool(
        act: _ACT,
        location: _LOCATION,
        version: Annotated[str | None, Field(description="A stored version, as given.")] = None,
        at: Annotated[date | None, Field(description="The version in force on this date.")] = None,
        offset: Annotated[int, Field(description="Where the page starts.")] = 0,
        max_chars: Annotated[int, Field(description="Characters per page, 1 to 50000.")] = 8000,
    ) -> TextResult:
        return await provision_text(client, record, act, location, version, at, offset, max_chars)

    @tool(
        server,
        "provision_twins",
        "The twin of one top-level provision in a sister act, from the twin maps the record "
        "publishes: the unit there that is textually similar, not equivalent, with the word "
        "ratio, whether the texts are identical or differ in numbering only, the method and "
        "its floor, the aligned parts and the differing passages as already published. "
        f"{TWIN_SENTENCE} `unavailable` says why there is none.",
    )
    def provision_twins_tool(act: _ACT, location: _LOCATION) -> TwinsResult:
        return provision_twins(record, changelogs, act, location)
