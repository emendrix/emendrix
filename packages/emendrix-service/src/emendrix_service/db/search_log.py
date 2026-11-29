"""The search process's one write, the anonymous query log, and what it asks before serving.

A logged row is a day, a surface, a kind, the normalised query and a result count: no address,
no account, no header value but the surface. The process may connect as a login role in
`emendrix_search_reader`, which cannot read `notify`, where the migration ledger lives; so its
readiness asks what that role can answer: that every table it reads is there and readable, and
that the log takes rows.
"""

from __future__ import annotations

from datetime import date
from typing import Final

from pydantic import BaseModel, ConfigDict
from sqlalchemy import bindparam, func, insert, select, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.types import String

from emendrix_service.db.engine import Db, Tx
from emendrix_service.db.ready import NOT_ANSWERING, ReadyCheck
from emendrix_service.db.tables import Base
from emendrix_service.db.tables_search import LoggedQuery

__all__ = [
    "LOG_TABLE",
    "READ_SCHEMAS",
    "AskedCount",
    "QueryCount",
    "QuerySummary",
    "log_query",
    "query_summary",
    "search_ready_checks",
    "top_queries",
    "unreadable_tables",
]

LOG_TABLE: Final = "search.queries"

READ_SCHEMAS: Final = frozenset({"content", "search"})
"""The schemas the search process reads; it touches nothing else."""

_UNREADABLE: Final = text(
    "SELECT wanted.name FROM unnest(:names) AS wanted(name) "
    "LEFT JOIN (pg_class AS c JOIN pg_namespace AS n ON n.oid = c.relnamespace) "
    "ON n.nspname || '.' || c.relname = wanted.name "
    "WHERE c.oid IS NULL OR NOT has_schema_privilege(n.oid, 'USAGE') "
    "OR NOT has_table_privilege(c.oid, 'SELECT') "
    "OR (wanted.name = :log AND NOT has_table_privilege(c.oid, 'INSERT')) "
    "ORDER BY wanted.name"
).bindparams(bindparam("names", type_=ARRAY(String)))


async def log_query(tx: Tx, day: date, surface: str, kind: str, query: str, results: int) -> None:
    """Append one answered query to the log."""
    await tx.execute(
        insert(LoggedQuery).values(
            day=day, surface=surface, kind=kind, query=query, results=results
        )
    )


class AskedCount(BaseModel):
    """How many rows one surface logged for one kind of search."""

    model_config = ConfigDict(frozen=True)

    surface: str
    kind: str
    asked: int


class QuerySummary(BaseModel):
    """The log since a day: rows by surface and kind, and how many distinct query texts."""

    model_config = ConfigDict(frozen=True)

    counts: tuple[AskedCount, ...]
    distinct: int


class QueryCount(BaseModel):
    """One normalised query of one kind: the rows it was logged in and the most it ever found."""

    model_config = ConfigDict(frozen=True)

    query: str
    kind: str
    asked: int
    found: int


async def query_summary(tx: Tx, since: date) -> QuerySummary:
    """Rows logged on or after `since`, counted by surface and kind, in that order."""
    asked = func.count().label("asked")
    rows = await tx.execute(
        select(LoggedQuery.surface, LoggedQuery.kind, asked)
        .where(LoggedQuery.day >= since)
        .group_by(LoggedQuery.surface, LoggedQuery.kind)
        .order_by(LoggedQuery.surface, LoggedQuery.kind)
    )
    counts = tuple(AskedCount(surface=s, kind=k, asked=n) for s, k, n in rows)
    distinct = await tx.scalar(
        select(func.count(func.distinct(LoggedQuery.query))).where(LoggedQuery.day >= since)
    )
    return QuerySummary(counts=counts, distinct=distinct or 0)


async def top_queries(
    tx: Tx, since: date, *, limit: int, empty_only: bool
) -> tuple[QueryCount, ...]:
    """The most logged queries on or after `since`, by rows then text (byte order, whatever the
    database's collation) then kind; with `empty_only`, only those that never found anything."""
    asked = func.count().label("asked")
    found = func.max(LoggedQuery.results).label("found")
    statement = (
        select(LoggedQuery.query, LoggedQuery.kind, asked, found)
        .where(LoggedQuery.day >= since)
        .group_by(LoggedQuery.query, LoggedQuery.kind)
        .order_by(asked.desc(), LoggedQuery.query.collate("C"), LoggedQuery.kind)
        .limit(limit)
    )
    if empty_only:
        statement = statement.having(func.max(LoggedQuery.results) == 0)
    rows = await tx.execute(statement)
    return tuple(QueryCount(query=q, kind=k, asked=n, found=f) for q, k, n, f in rows)


async def unreadable_tables(tx: Tx) -> tuple[str, ...]:
    """Each table the search process needs and cannot use: missing, unreadable, or the log
    refusing an insert. Empty when it can serve."""
    names = sorted(
        table.fullname for table in Base.metadata.sorted_tables if table.schema in READ_SCHEMAS
    )
    rows = await tx.execute(_UNREADABLE, {"names": names, "log": LOG_TABLE})
    return tuple(rows.scalars())


def search_ready_checks(db: Db) -> list[ReadyCheck]:
    """The search process's database checks, in order: reachable, then usable."""

    async def answers() -> str | None:
        return None if await db.answers() else NOT_ANSWERING

    async def usable() -> str | None:
        try:
            async with db.transaction() as tx:
                missing = await unreadable_tables(tx)
        except (SQLAlchemyError, OSError):
            return NOT_ANSWERING
        if not missing:
            return None
        return f"the search process cannot use {', '.join(missing)}; run emendrix-service migrate"

    return [answers, usable]
