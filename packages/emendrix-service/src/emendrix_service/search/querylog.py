"""The anonymous query log: what was asked, through which surface, and how many results came.

A row is the query normalised (compatibility forms folded, case folded, whitespace collapsed,
cut at 200 characters), the day, the surface, the kind and the result count: the page's
results, or 0 when nothing matched the query's words. Nothing else is kept: no address, no
account, no header value but the surface, which is a hint anyone may send and only labels the
row. Writing it is the last thing a search does, and a log that refuses a row is logged and
passed over, so a search never fails because its log did.
"""

from __future__ import annotations

import logging
import unicodedata
from typing import Final, Literal

from fastapi import Request

from emendrix_service.clock import Clock
from emendrix_service.db import Db, search_log
from emendrix_service.search.models import ChangeHit, ProvisionHit, SearchAnswer

__all__ = [
    "LOGGED_CHARS",
    "SURFACE_HEADER",
    "Kind",
    "Surface",
    "logged_results",
    "normalise",
    "record",
    "surface",
]

LOGGED_CHARS: Final = 200
SURFACE_HEADER: Final = "x-emendrix-surface"

Surface = Literal["site", "api", "mcp"]
Kind = Literal["provisions", "changes"]

logger = logging.getLogger(__name__)


def normalise(query: str) -> str:
    """`query` as the log keeps it."""
    folded = unicodedata.normalize("NFKC", query).casefold()
    return " ".join(folded.split())[:LOGGED_CHARS].strip()


def logged_results(answer: SearchAnswer[ProvisionHit] | SearchAnswer[ChangeHit]) -> int:
    """The count a row keeps: 0 when nothing matched the words, else the page's results."""
    return 0 if answer.nothing_matched else len(answer.results)


def surface(request: Request) -> Surface:
    """`mcp` when the request says it came from the MCP server, else `api`.

    The page names its own surface, `site`, rather than asking the request.
    """
    return "mcp" if request.headers.get(SURFACE_HEADER, "").strip().lower() == "mcp" else "api"


async def record(
    db: Db, clock: Clock, *, surface: Surface, kind: Kind, query: str, results: int
) -> None:
    """Log one answered query; a failure is logged by its type alone and swallowed."""
    try:
        async with db.transaction() as tx:
            await search_log.log_query(
                tx, clock.now().date(), surface, kind, normalise(query), results
            )
    except Exception as error:
        logger.warning("the query log refused a row: %s", type(error).__name__)
