"""What the anonymous query log holds over a window, for the operator to read and nobody else.

The report counts rows by surface and kind, lists the most asked queries and those that found
nothing, and says how many of the most asked name something outright: a query counts as a
look-up only when `resolve` itself resolves it against the loaded record, never by its shape.
Query text is reader input, so the report is printed and never logged, committed or published.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Final

from pydantic import BaseModel, ConfigDict

from emendrix_service.db import Db, search_log
from emendrix_service.db.search_log import AskedCount, QueryCount
from emendrix_service.search.querylog import LOGGED_CHARS
from emendrix_service.search.resolve import resolve

__all__ = ["CAVEATS", "Lookups", "QueryReport", "query_report", "render"]

CAVEATS: Final = (
    "a paged search is logged once per page, and the log cannot tell a first page from a next "
    "one, so a query read over three pages counts three times",
    f"queries are normalised (NFKC, case folded, whitespace collapsed) and cut at "
    f"{LOGGED_CHARS} characters",
    "a look-up is counted on the logged text, which is case folded, so a canonical location "
    "typed as `AR 10` is logged as `ar 10` and not read as one",
    "nothing here is published: query text is reader input, so this report is never committed",
)


class Lookups(BaseModel):
    """How the distinct most asked queries resolve: what each names outright, if anything."""

    model_config = ConfigDict(frozen=True)

    read: int
    """Distinct query texts among the most asked, each handed to `resolve`."""
    distinct: int
    """Distinct query texts in the whole window; `read` is fewer when `--top` cut the list."""
    provision: int
    act: int
    identifier: int
    nothing: int


class QueryReport(BaseModel):
    """The log from `since` to `until`, both included."""

    model_config = ConfigDict(frozen=True)

    since: date
    until: date
    days: int
    limit: int
    """The most queries either list holds."""
    caveats: tuple[str, ...] = CAVEATS
    total: int
    counts: tuple[AskedCount, ...]
    top: tuple[QueryCount, ...]
    empty: tuple[QueryCount, ...]
    lookups: Lookups


async def query_report(db: Db, until: date, *, days: int, top: int) -> QueryReport:
    """The report over the `days` days ending on `until`, listing at most `top` queries a list."""
    since = until - timedelta(days=days - 1)
    async with db.transaction() as tx:
        summary = await search_log.query_summary(tx, since)
        most = await search_log.top_queries(tx, since, limit=top, empty_only=False)
        empty = await search_log.top_queries(tx, since, limit=top, empty_only=True)
        named = {"provision": 0, "act": 0, "identifier": 0}
        texts = tuple(dict.fromkeys(row.query for row in most))
        for query in texts:
            found = await resolve(tx, query)
            if found is not None:
                named[found.resolved.kind] += 1
    lookups = Lookups(
        read=len(texts),
        distinct=summary.distinct,
        nothing=len(texts) - sum(named.values()),
        **named,
    )
    return QueryReport(
        since=since,
        until=until,
        days=days,
        limit=top,
        total=sum(row.asked for row in summary.counts),
        counts=summary.counts,
        top=most,
        empty=empty,
        lookups=lookups,
    )


def _rows(rows: tuple[QueryCount, ...]) -> list[str]:
    if not rows:
        return ["  none"]
    width = max(len(str(row.asked)) for row in rows)
    return [
        f"  {row.asked:>{width}}  {row.kind:<10}  found {row.found:<3}  {row.query}" for row in rows
    ]


def render(report: QueryReport) -> str:
    """The report as plain lines, ending with a newline."""
    found = report.lookups
    cut = (
        f"all {found.distinct} distinct queries in the window were read"
        if found.read == found.distinct
        else f"only the {found.read} most asked of {found.distinct} distinct queries were read"
    )
    lines = [
        f"Search query log, {report.since} to {report.until} ({report.days} days)",
        *(f"- {caveat}" for caveat in report.caveats),
        "",
        f"Asked: {report.total} rows, {found.distinct} distinct queries",
        *(f"  {row.surface:<5} {row.kind:<10} {row.asked}" for row in report.counts),
        "",
        f"Most asked (at most {report.limit}, by rows, then text; found is the most results one "
        "page of it served):",
        *_rows(report.top),
        "",
        f"Found nothing (at most {report.limit}, by rows, then text):",
        *_rows(report.empty),
        "",
        f"Look-ups among the most asked: {found.provision} name a provision, {found.act} an act, "
        f"{found.identifier} a CAS or EC number, {found.nothing} nothing outright; {cut}",
    ]
    return "\n".join(lines) + "\n"
