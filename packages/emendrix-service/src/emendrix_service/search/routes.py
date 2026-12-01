"""The search API under `/search/v1/`: provisions, changes, and one provision's text.

Each route reads its parameters (`search/routes_params.py`), answers with the query engine's own
model as JSON, and only then logs the query. A lookup of text is not a query and is not logged.
The rate limit is a dependency of the whole router: 60 requests a minute per client address,
counted before anything else is read, shared with the page through `within_limit`. No answer
depends on who asked, which is what lets a cache in front keep one for five minutes; a refusal
for too many requests does, and is never cached.
"""

from __future__ import annotations

from typing import Final

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from emendrix_service.auth.ratelimit import SlidingWindow
from emendrix_service.clock import Clock
from emendrix_service.search import querylog
from emendrix_service.search.models import CHANGE_ORDERS
from emendrix_service.search.query import DEFAULT_LIMIT, MAX_LIMIT, search_provisions
from emendrix_service.search.query_changes import search_changes
from emendrix_service.search.routes_params import (
    SECTOR_CHARS,
    Refused,
    bounded,
    choice,
    iso_date,
    optional,
    optional_short,
    required,
    required_query,
)
from emendrix_service.search.text import DEFAULT_CHARS, MAX_CHARS_LIMIT, provision_text
from emendrix_service.web.client import client_ip

__all__ = [
    "API_PREFIX",
    "PER_MINUTE",
    "TOO_MANY",
    "WINDOW_SECONDS",
    "changes",
    "provisions",
    "rate_limit",
    "router",
    "search_window",
    "text",
    "within_limit",
]

API_PREFIX: Final = "/search/v1"
PER_MINUTE: Final = 60
WINDOW_SECONDS: Final = 60.0
TOO_MANY: Final = "too many requests from this address; wait a minute and ask again"


def search_window(clock: Clock) -> SlidingWindow:
    """The window one search app counts every client address in."""
    return SlidingWindow(PER_MINUTE, WINDOW_SECONDS, clock)


def within_limit(request: Request) -> bool:
    """Count this request against its client address; whether it is within the limit."""
    window: SlidingWindow = request.app.state.search_window
    return window.hit(client_ip(request, request.app.state.settings))


async def rate_limit(request: Request) -> None:
    """Refuse with `429` and `Retry-After` once an address has asked too often this minute."""
    if not within_limit(request):
        raise Refused(429, TOO_MANY, {"Retry-After": str(int(WINDOW_SECONDS))})


router = APIRouter(prefix=API_PREFIX, dependencies=[Depends(rate_limit)])


@router.get("/provisions")
async def provisions(
    request: Request,
    q: str | None = None,
    act: str | None = None,
    in_force_on: str | None = None,
    sector: str | None = None,
    limit: str | None = None,
    cursor: str | None = None,
) -> JSONResponse:
    """Provisions for `q`, in the version in force on `in_force_on` (default the current one)."""
    query = required_query(q)
    on = iso_date("in_force_on", in_force_on)
    domain = optional_short("sector", sector, SECTOR_CHARS)
    size = bounded("limit", limit, 1, MAX_LIMIT, DEFAULT_LIMIT)
    offset = bounded("cursor", cursor, 0, None, 0)
    state = request.app.state
    answer = await search_provisions(
        state.db,
        state.embedder,
        state.settings.site_url,
        query,
        act=optional(act),
        in_force_on=on,
        sector=domain,
        limit=size,
        offset=offset,
    )
    await querylog.record(
        state.db,
        state.clock,
        surface=querylog.surface(request),
        kind="provisions",
        query=query,
        results=querylog.logged_results(answer),
    )
    return JSONResponse(answer.model_dump(mode="json"))


@router.get("/changes")
async def changes(
    request: Request,
    q: str | None = None,
    act: str | None = None,
    since: str | None = None,
    sector: str | None = None,
    limit: str | None = None,
    cursor: str | None = None,
    order: str | None = None,
) -> JSONResponse:
    """Recorded changes for `q`, those in force on or after `since` when it is given."""
    query = required_query(q)
    after = iso_date("since", since)
    domain = optional_short("sector", sector, SECTOR_CHARS)
    size = bounded("limit", limit, 1, MAX_LIMIT, DEFAULT_LIMIT)
    offset = bounded("cursor", cursor, 0, None, 0)
    listed = choice("order", order, CHANGE_ORDERS)
    state = request.app.state
    answer = await search_changes(
        state.db,
        state.embedder,
        state.settings.site_url,
        query,
        act=optional(act),
        since=after,
        sector=domain,
        limit=size,
        offset=offset,
        order=listed,
    )
    await querylog.record(
        state.db,
        state.clock,
        surface=querylog.surface(request),
        kind="changes",
        query=query,
        results=querylog.logged_results(answer),
    )
    return JSONResponse(answer.model_dump(mode="json"))


@router.get("/text")
async def text(
    request: Request,
    act: str | None = None,
    location: str | None = None,
    version: str | None = None,
    at: str | None = None,
    offset: str | None = None,
    max_chars: str | None = None,
) -> JSONResponse:
    """One provision's verbatim text, one page of it; never more than one provision."""
    named = required("act", act)
    where = required("location", location)
    on = iso_date("at", at)
    start = bounded("offset", offset, 0, None, 0)
    size = bounded("max_chars", max_chars, 1, MAX_CHARS_LIMIT, DEFAULT_CHARS)
    state = request.app.state
    found = await provision_text(
        state.db,
        state.settings.site_url,
        act=named,
        location=where,
        version=optional(version),
        at=on,
        offset=start,
        max_chars=size,
    )
    return JSONResponse(found.model_dump(mode="json"))
