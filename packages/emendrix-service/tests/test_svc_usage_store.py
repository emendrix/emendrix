"""`search.usage`: counts are only ever added to, the table refuses what it was never meant to
hold, the purge keeps the days it should, the page's two readings, and the reader role's grants."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Literal

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, ProgrammingError

from emendrix_service.clock import FixedClock
from emendrix_service.db import Db
from emendrix_service.db.tables_search import UsageCount
from emendrix_service.db.usage_log import add_counts, by_tool, purge_usage, weekly
from emendrix_service.search.index import USAGE_RETENTION_DAYS, index_once
from emendrix_service.settings import ServiceSettings
from emendrix_service.usage.models import ToolUsage, UsageRow, Week
from tests.conftest import NOW
from tests.search_store import configured
from tests.test_svc_search_role import as_reader as as_reader
from tests.test_svc_search_role import reader_login as reader_login

pytestmark = pytest.mark.anyio

MONDAY = date(2026, 11, 30)

Outcome = Literal["answered", "empty", "error", "limited"]


def row(
    name: str = "list_acts",
    count: int = 1,
    *,
    day: date = MONDAY,
    kind: Literal["tool", "client", "request"] = "tool",
    outcome: Outcome = "answered",
) -> UsageRow:
    return UsageRow(day=day, surface="mcp", kind=kind, name=name, outcome=outcome, count=count)


async def stored(db: Db) -> dict[tuple[date, str, str, str], int]:
    async with db.transaction() as tx:
        rows = await tx.execute(select(UsageCount))
        return {(u.day, u.kind, u.name, u.outcome): u.count for u in rows.scalars()}


async def test_svc_usage_two_batches_with_one_key_store_the_sum(db: Db) -> None:
    async with db.transaction() as tx:
        assert await add_counts(tx, [row(count=3), row("get_change", 1)]) == 2
    async with db.transaction() as tx:
        assert await add_counts(tx, [row(count=4), row(count=2)]) == 1
    assert await stored(db) == {
        (MONDAY, "tool", "list_acts", "answered"): 9,
        (MONDAY, "tool", "get_change", "answered"): 1,
    }


async def test_svc_usage_an_empty_batch_writes_nothing(db: Db) -> None:
    async with db.transaction() as tx:
        assert await add_counts(tx, []) == 0
    assert await stored(db) == {}


@pytest.mark.parametrize(
    ("columns", "constraint"),
    [
        ({"outcome": "refused"}, "ck_usage_outcome"),
        ({"name": "x" * 41}, "ck_usage_name"),
        ({"name": ""}, "ck_usage_name"),
        ({"kind": "session"}, "ck_usage_kind"),
        ({"surface": "mail"}, "ck_usage_surface"),
        ({"count": 0}, "ck_usage_count"),
    ],
)
async def test_svc_usage_the_table_refuses_what_it_was_not_meant_to_hold(
    db: Db, columns: dict[str, object], constraint: str
) -> None:
    values: dict[str, object] = {
        "day": MONDAY,
        "surface": "mcp",
        "kind": "tool",
        "name": "list_acts",
        "outcome": "answered",
        "count": 1,
        **columns,
    }
    with pytest.raises(IntegrityError, match=constraint):
        async with db.transaction() as tx:
            tx.add(UsageCount(**values))


async def test_svc_usage_the_purge_drops_only_days_before_the_cut(db: Db) -> None:
    cut = MONDAY
    async with db.transaction() as tx:
        await add_counts(
            tx, [row(day=cut - timedelta(days=1)), row(day=cut), row(day=cut, count=2)]
        )
    async with db.transaction() as tx:
        assert await purge_usage(tx, cut) == 1
    assert await stored(db) == {(cut, "tool", "list_acts", "answered"): 3}


async def test_svc_usage_weekly_sums_tool_calls_by_outcome_and_counts_client_names(db: Db) -> None:
    sunday = MONDAY - timedelta(days=1)
    async with db.transaction() as tx:
        await add_counts(
            tx,
            [
                row(count=5),
                row("get_change", 2, day=MONDAY + timedelta(days=3)),
                row(count=1, outcome="empty"),
                row(count=4, outcome="limited"),
                row("claude-code", 2, kind="client"),
                row("cursor", 1, kind="client", day=MONDAY + timedelta(days=6)),
                row("other", 1, kind="client"),
                row(count=6, day=sunday),
                row(count=9, day=MONDAY - timedelta(weeks=10)),
            ],
        )
    async with db.transaction() as tx:
        weeks = await weekly(tx, MONDAY - timedelta(weeks=1))
    assert weeks == (
        Week(starting=MONDAY - timedelta(weeks=1), answered=6),
        Week(starting=MONDAY, answered=7, empty=1, limited=4, clients=3),
    )
    assert weeks[1].calls == 12


async def test_svc_usage_weekly_counts_refused_requests_apart_from_tool_calls_and_clients(
    db: Db,
) -> None:
    async with db.transaction() as tx:
        await add_counts(
            tx,
            [
                row(count=2),
                row(count=1, outcome="limited"),
                row("claude-code", 1, kind="client"),
                row("ping", 5, kind="request", outcome="limited"),
                row("initialize", 2, kind="request", outcome="limited"),
                row(
                    "tools.list",
                    3,
                    kind="request",
                    outcome="limited",
                    day=MONDAY - timedelta(days=1),
                ),
            ],
        )
    async with db.transaction() as tx:
        weeks = await weekly(tx, MONDAY - timedelta(weeks=1))
    assert weeks == (
        Week(starting=MONDAY - timedelta(weeks=1), refused_requests=3),
        Week(starting=MONDAY, answered=2, limited=1, refused_requests=7, clients=1),
    )
    assert [week.calls for week in weeks] == [0, 3]
    async with db.transaction() as tx:
        assert await by_tool(tx, MONDAY - timedelta(weeks=1)) == (
            ToolUsage(name="list_acts", answered=2, limited=1),
        )


async def test_svc_usage_by_tool_counts_each_outcome_most_called_first(db: Db) -> None:
    async with db.transaction() as tx:
        await add_counts(
            tx,
            [
                row("list_acts", 2),
                row("list_acts", 1, outcome="error"),
                row("get_change", 5, outcome="empty"),
                row("changes_since", 3),
                row("cursor", 50, kind="client"),
                row("get_change", 7, day=MONDAY - timedelta(days=1)),
            ],
        )
    async with db.transaction() as tx:
        tools = await by_tool(tx, MONDAY)
    assert tools == (
        ToolUsage(name="get_change", empty=5),
        ToolUsage(name="changes_since", answered=3),
        ToolUsage(name="list_acts", answered=2, error=1),
    )


async def test_svc_usage_the_reader_role_may_add_counts_and_not_delete_them(
    db: Db, as_reader: Db
) -> None:
    async with as_reader.transaction() as tx:
        await add_counts(tx, [row(count=2)])
    async with as_reader.transaction() as tx:
        await add_counts(tx, [row(count=3)])
    assert await stored(db) == {(MONDAY, "tool", "list_acts", "answered"): 5}
    with pytest.raises(ProgrammingError, match="permission denied"):
        async with as_reader.transaction() as tx:
            await purge_usage(tx, MONDAY + timedelta(days=1))


async def test_svc_usage_the_index_run_purges_counts_past_400_days_and_reports_them(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    today = NOW.date()
    kept, gone = today - timedelta(days=USAGE_RETENTION_DAYS), today - timedelta(days=401)
    async with db.transaction() as tx:
        await add_counts(tx, [row(day=gone), row(day=kept), row(day=today)])
    counts = await index_once(configured(settings, tmp_path), db, FixedClock(NOW), None)
    assert (counts.status, counts.purged_usage) == ("complete", 1)
    assert set(await stored(db)) == {
        (kept, "tool", "list_acts", "answered"),
        (today, "tool", "list_acts", "answered"),
    }
