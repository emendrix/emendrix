"""The search tools: provisions and changes by meaning and by words, one provision's text, twins.

The first three ask the search service through `search_client.py` and hand its answer over as
it came; ranking there says what is relevant to a query and never whether, which or how anything
changed. Without a configured service, or with one that does not answer, each answers with
`unavailable` set. `provision_twins` reads the twin maps the changelogs repository publishes and
nothing else. A twin is textually similar by a word ratio at or above the map's floor, and that
is all a pair says.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Annotated, Final

from mcp.server import MCPServer
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.search_client import Params, SearchClient
from emendrix_mcp.search_models import (
    AUTHENTIC,
    ChangeHit,
    ProvisionHit,
    ProvisionText,
    SearchAnswer,
)
from emendrix_mcp.tools import describe
from emendrix_record.reads import Unavailable
from emendrix_record.record import Record
from emendrix_record.twins import TwinAnswer, twin_of

__all__ = [
    "NO_SERVICE",
    "TWIN_SENTENCE",
    "ChangeSearch",
    "ProvisionSearch",
    "TwinsResult",
    "provision_text",
    "provision_twins",
    "register_search",
    "search_changes",
    "search_provisions",
]

_FROZEN = ConfigDict(frozen=True)

NO_SERVICE: Final = "search is not configured on this server"

TWIN_SENTENCE: Final = (
    "A twin is a unit of another act that is textually similar to this one by the word ratio "
    "the map's method names, at or above its floor; it is not equivalent in law, and a pair "
    "says nothing about what either provision requires or whether one should change because "
    "the other did."
)

_EXCERPTS: Final = (
    "Each result is a coordinate, an excerpt of at most 300 characters, why it matched, the "
    "page that tells its history and the authority's text. An excerpt is not the provision's "
    "text: `provision_text` returns that, one provision per call, from the result's "
    "`text_args`. A `similar` match is a similarity match, related wording and not a statement "
    "that the provision is about the query. Page with `cursor` set to `next_cursor`; "
    "`unavailable` says why there is no answer."
)

_READ_ONLY: Final = ToolAnnotations(
    read_only_hint=True, idempotent_hint=True, open_world_hint=False
)


class ProvisionSearch(BaseModel):
    """The search service's answer for provisions, or why there is none."""

    model_config = _FROZEN

    disclaimer: str = Field(default=DISCLAIMER, description="Not legal advice.")
    unavailable: tuple[str, ...] = Field(description="Why there is no answer, in words.")
    answer: SearchAnswer[ProvisionHit] | None = Field(description="The answer as served.")


class ChangeSearch(BaseModel):
    """The search service's answer for recorded changes, or why there is none."""

    model_config = _FROZEN

    disclaimer: str = Field(default=DISCLAIMER, description="Not legal advice.")
    unavailable: tuple[str, ...] = Field(description="Why there is no answer, in words.")
    answer: SearchAnswer[ChangeHit] | None = Field(description="The answer as served.")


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


def _day(value: date | None) -> str | None:
    return None if value is None else value.isoformat()


async def search_provisions(
    client: SearchClient | None,
    query: str,
    act: str | None = None,
    in_force_on: date | None = None,
    limit: int = 10,
    cursor: str | None = None,
    sector: str | None = None,
) -> ProvisionSearch:
    """Provisions for `query`, as the search service ranks them."""
    if client is None:
        return ProvisionSearch(unavailable=(NO_SERVICE,), answer=None)
    params: Params = {
        "q": query,
        "act": act,
        "in_force_on": _day(in_force_on),
        "limit": limit,
        "cursor": cursor,
        "sector": sector,
    }
    answer = await client.provisions(params)
    if isinstance(answer, Unavailable):
        return ProvisionSearch(unavailable=(answer.reason,), answer=None)
    return ProvisionSearch(unavailable=(), answer=answer)


async def search_changes(
    client: SearchClient | None,
    query: str,
    act: str | None = None,
    since: date | None = None,
    limit: int = 10,
    cursor: str | None = None,
    sector: str | None = None,
) -> ChangeSearch:
    """Recorded changes for `query`, as the search service ranks them."""
    if client is None:
        return ChangeSearch(unavailable=(NO_SERVICE,), answer=None)
    params: Params = {
        "q": query,
        "act": act,
        "since": _day(since),
        "limit": limit,
        "cursor": cursor,
        "sector": sector,
    }
    answer = await client.changes(params)
    if isinstance(answer, Unavailable):
        return ChangeSearch(unavailable=(answer.reason,), answer=None)
    return ChangeSearch(unavailable=(), answer=answer)


async def provision_text(
    client: SearchClient | None,
    act: str,
    location: str,
    version: str | None = None,
    at: date | None = None,
    offset: int = 0,
    max_chars: int = 8000,
) -> ProvisionText:
    """One provision's verbatim text, one page of it, as the search service returns it."""
    found: ProvisionText | Unavailable = Unavailable(reason=NO_SERVICE)
    if client is not None:
        params: Params = {
            "act": act,
            "location": location,
            "version": version,
            "at": _day(at),
            "offset": offset,
            "max_chars": max_chars,
        }
        found = await client.text(params)
    if not isinstance(found, Unavailable):
        return found
    return ProvisionText(
        corpus=None,
        act=act,
        location=location,
        version=None,
        version_date=None,
        asked_at=at,
        pending=False,
        heading=None,
        page=None,
        parts=(),
        authority_url="",
        page_url="",
        authentic=AUTHENTIC,
        unavailable=(found.reason,),
    )


def provision_twins(
    record: Record, changelogs: Path | None, act: str, location: str
) -> TwinsResult:
    """The units of other acts the published twin maps pair with `location` of `act`."""
    if changelogs is None:
        return TwinsResult(unavailable=("no twin maps are configured on this server",), answer=None)
    if "/" in act:
        corpus, key = act.split("/", 1)
    else:
        row = record.act_row(act)
        if isinstance(row, Unavailable):
            return TwinsResult(unavailable=(row.reason,), answer=None)
        corpus, key = row.corpus, row.key
    found = twin_of(changelogs, corpus, key, location)
    if isinstance(found, Unavailable):
        return TwinsResult(unavailable=(found.reason,), answer=None)
    return TwinsResult(unavailable=(), answer=found)


_ACT = Annotated[str, Field(description="The act's key, or `corpus/key`.")]
_LOCATION = Annotated[str, Field(description="A canonical location such as `AR 50` or `AN I`.")]
_LIMIT = Annotated[int, Field(description="Results per page, 1 to 25.")]
_CURSOR = Annotated[str | None, Field(description="The `next_cursor` of the previous page.")]
_SECTOR = Annotated[str | None, Field(description="An act `domain` as `list_acts` spells it.")]


def register_search(
    server: MCPServer, record: Record, client: SearchClient | None, changelogs: Path | None
) -> None:
    """Register the four search tools on `server`, after the record's own."""

    @server.tool(
        name="search_provisions",
        annotations=_READ_ONLY,
        description=describe(
            "Search the stored text of every provision of the held acts by meaning and by "
            "words; a query naming an act and a provision, or a CAS or EC number, is answered "
            f"first. Searches the version in force on `in_force_on`, else the current one. "
            f"{_EXCERPTS}"
        ),
    )
    async def search_provisions_tool(
        query: Annotated[str, Field(description="Words, a phrase, or an act and a provision.")],
        act: Annotated[str | None, Field(description="One act's key; all when omitted.")] = None,
        in_force_on: Annotated[
            date | None, Field(description="Search the version in force on this date.")
        ] = None,
        limit: _LIMIT = 10,
        cursor: _CURSOR = None,
        sector: _SECTOR = None,
    ) -> ProvisionSearch:
        return await search_provisions(client, query, act, in_force_on, limit, cursor, sector)

    @server.tool(
        name="search_changes",
        annotations=_READ_ONLY,
        description=describe(
            "Search the recorded changes by meaning and by words, over each change's heading, "
            "its stored sentences and the text it left; `since` keeps changes in force on or "
            "after a date. Each result carries `disputed`, `heading` and `change_type` as "
            "stored, and its excerpt is the changed provision's own words (its former words "
            f"for a deletion), never a stored sentence. {_EXCERPTS}"
        ),
    )
    async def search_changes_tool(
        query: Annotated[str, Field(description="Words or a phrase.")],
        act: Annotated[str | None, Field(description="One act's key; all when omitted.")] = None,
        since: Annotated[
            date | None, Field(description="The earliest in-force date, YYYY-MM-DD.")
        ] = None,
        limit: _LIMIT = 10,
        cursor: _CURSOR = None,
        sector: _SECTOR = None,
    ) -> ChangeSearch:
        return await search_changes(client, query, act, since, limit, cursor, sector)

    @server.tool(
        name="provision_text",
        annotations=_READ_ONLY,
        description=describe(
            "One provision's verbatim text, one provision per call: the version asked for, "
            "else the one in force on `at`, else the current one. The page is cut at "
            "`max_chars` (1 to 50000) with a marker '[… N characters omitted, continue with "
            "offset=M]' and paged by `offset`; `parts` names the locations below it, so a large "
            "annex is read a part per call. `pending` is true when an amendment is announced "
            "and not yet consolidated. Consolidated text is documentation; only the Official "
            "Journal is authentic. `unavailable` says why there is no text."
        ),
    )
    async def provision_text_tool(
        act: _ACT,
        location: _LOCATION,
        version: Annotated[str | None, Field(description="A stored version, as given.")] = None,
        at: Annotated[date | None, Field(description="The version in force on this date.")] = None,
        offset: Annotated[int, Field(description="Where the page starts.")] = 0,
        max_chars: Annotated[int, Field(description="Characters per page, 1 to 50000.")] = 8000,
    ) -> ProvisionText:
        return await provision_text(client, act, location, version, at, offset, max_chars)

    @server.tool(
        name="provision_twins",
        annotations=_READ_ONLY,
        description=describe(
            "The twin of one top-level provision in a sister act, from the twin maps the record "
            "publishes: the unit there that is textually similar, not equivalent, with the word "
            "ratio, whether the texts are identical or differ in numbering only, the method and "
            "its floor, the aligned parts and the differing passages as already published. "
            f"{TWIN_SENTENCE} `unavailable` says why there is none."
        ),
    )
    def provision_twins_tool(act: _ACT, location: _LOCATION) -> TwinsResult:
        return provision_twins(record, changelogs, act, location)
