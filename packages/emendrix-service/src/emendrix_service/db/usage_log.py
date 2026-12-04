"""The usage counts: added by the intake, read by the page, purged by the index run.

A count is only ever added to: a second batch naming a stored key adds its count to the stored
one. A batch naming one key twice is summed before it is written, because one upsert statement
may not touch the same row twice.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from datetime import date

from sqlalchemy import BigInteger, ColumnElement, Date, and_, cast, delete, func, select
from sqlalchemy.dialects.postgresql import insert

from emendrix_service.db.engine import Tx
from emendrix_service.db.tables_search import UsageCount
from emendrix_service.usage.models import ToolUsage, UsageRow, Week

__all__ = ["add_counts", "by_tool", "purge_usage", "weekly"]

_Key = tuple[date, str, str, str, str]


async def add_counts(tx: Tx, rows: Iterable[UsageRow]) -> int:
    """Add every row's count to its stored key; the number of distinct keys written."""
    summed: Counter[_Key] = Counter()
    for row in rows:
        summed[(row.day, row.surface, row.kind, row.name, row.outcome)] += row.count
    if not summed:
        return 0
    values = [
        {"day": d, "surface": s, "kind": k, "name": n, "outcome": o, "count": count}
        for (d, s, k, n, o), count in sorted(summed.items())
    ]
    statement = insert(UsageCount).values(values)
    await tx.execute(
        statement.on_conflict_do_update(
            index_elements=["day", "surface", "kind", "name", "outcome"],
            set_={"count": UsageCount.count + statement.excluded["count"]},
        )
    )
    return len(values)


async def purge_usage(tx: Tx, before: date) -> int:
    """Delete every count of a day before `before`; the number of rows deleted."""
    result = await tx.execute(
        delete(UsageCount).where(UsageCount.day < before).returning(UsageCount.day)
    )
    return len(result.all())


def _summed(outcome: str, kind: str = "tool") -> ColumnElement[int]:
    """The week's counts of one kind and outcome, as a `bigint` where Postgres sums to `numeric`."""
    wanted = and_(UsageCount.kind == kind, UsageCount.outcome == outcome)
    return func.coalesce(cast(func.sum(UsageCount.count).filter(wanted), BigInteger), 0)


async def weekly(tx: Tx, since: date) -> tuple[Week, ...]:
    """Each ISO week holding a count of a day on or after `since`, oldest first."""
    week = cast(func.date_trunc("week", UsageCount.day), Date).label("week")
    clients = func.count(func.distinct(UsageCount.name)).filter(UsageCount.kind == "client")
    rows = await tx.execute(
        select(
            week,
            _summed("answered"),
            _summed("empty"),
            _summed("error"),
            _summed("limited"),
            _summed("limited", kind="request"),
            clients,
        )
        .where(UsageCount.day >= since)
        .group_by(week)
        .order_by(week)
    )
    return tuple(
        Week(starting=s, answered=a, empty=e, error=r, limited=lim, refused_requests=q, clients=c)
        for s, a, e, r, lim, q, c in rows
    )


async def by_tool(tx: Tx, since: date) -> tuple[ToolUsage, ...]:
    """Each tool's calls on or after `since` by outcome, most called first, then by name."""
    total = cast(func.sum(UsageCount.count), BigInteger)
    rows = await tx.execute(
        select(UsageCount.name, UsageCount.outcome, total)
        .where(UsageCount.kind == "tool", UsageCount.day >= since)
        .group_by(UsageCount.name, UsageCount.outcome)
    )
    tools: dict[str, dict[str, int]] = {}
    for name, outcome, count in rows:
        tools.setdefault(name, {})[outcome] = count
    found = (ToolUsage(name=name, **outcomes) for name, outcomes in tools.items())
    return tuple(sorted(found, key=lambda tool: (-tool.calls, tool.name)))
