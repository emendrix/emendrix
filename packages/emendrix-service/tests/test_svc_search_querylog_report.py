"""The query log report: counts by surface and kind, the most asked and the empty, ordered by
rows then text, a window that leaves older rows out, look-ups counted only when `resolve`
resolves them, and a command that prints its caveats and parses as JSON."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta

import pytest
from typer.testing import CliRunner

from emendrix_service.cli import app
from emendrix_service.clock import FixedClock, SystemClock
from emendrix_service.db import Db, search_log
from emendrix_service.db.search_log import AskedCount, QueryCount
from emendrix_service.search.querylog import Kind, Surface, record
from emendrix_service.search.querylog_report import CAVEATS, query_report, render
from tests.conftest import NOW, execute
from tests.test_svc_load_cli import environment as environment
from tests.test_svc_search_query import ready as ready

pytestmark = pytest.mark.anyio

DAYS = (date(2026, 10, 1), date(2026, 10, 10), date(2026, 10, 12))


async def write(db: Db, day: date, surface: Surface, kind: Kind, query: str, results: int) -> None:
    clock = FixedClock(datetime(day.year, day.month, day.day, 9, tzinfo=UTC))
    await record(db, clock, surface=surface, kind=kind, query=query, results=results)


async def three_days(db: Db) -> None:
    early, middle, late = DAYS
    await write(db, early, "api", "provisions", "Old Question", 4)
    await write(db, middle, "site", "provisions", "Notified Bodies", 3)
    await write(db, middle, "mcp", "changes", "nothing here", 0)
    await write(db, late, "site", "provisions", "notified  bodies", 5)
    await write(db, late, "site", "provisions", "bicycles", 0)
    await write(db, late, "api", "changes", "  Nothing here", 0)
    await write(db, late, "site", "changes", "alpha", 1)


async def test_svc_search_querylog_report_counts_by_surface_and_kind(db: Db) -> None:
    await three_days(db)
    async with db.transaction() as tx:
        summary = await search_log.query_summary(tx, DAYS[0])
    assert summary.counts == (
        AskedCount(surface="api", kind="changes", asked=1),
        AskedCount(surface="api", kind="provisions", asked=1),
        AskedCount(surface="mcp", kind="changes", asked=1),
        AskedCount(surface="site", kind="changes", asked=1),
        AskedCount(surface="site", kind="provisions", asked=3),
    )
    assert summary.distinct == 5


async def test_svc_search_querylog_report_orders_by_rows_then_text(db: Db) -> None:
    await three_days(db)
    async with db.transaction() as tx:
        most = await search_log.top_queries(tx, DAYS[0], limit=10, empty_only=False)
        empty = await search_log.top_queries(tx, DAYS[0], limit=10, empty_only=True)
        cut = await search_log.top_queries(tx, DAYS[0], limit=2, empty_only=False)
    assert most == (
        QueryCount(query="nothing here", kind="changes", asked=2, found=0),
        QueryCount(query="notified bodies", kind="provisions", asked=2, found=5),
        QueryCount(query="alpha", kind="changes", asked=1, found=1),
        QueryCount(query="bicycles", kind="provisions", asked=1, found=0),
        QueryCount(query="old question", kind="provisions", asked=1, found=4),
    )
    assert empty == (
        QueryCount(query="nothing here", kind="changes", asked=2, found=0),
        QueryCount(query="bicycles", kind="provisions", asked=1, found=0),
    )
    assert cut == most[:2]


async def test_svc_search_querylog_report_leaves_out_rows_before_the_window(db: Db) -> None:
    await three_days(db)
    report = await query_report(db, DAYS[2], days=3, top=20)
    assert (report.since, report.until) == (DAYS[2] - timedelta(days=2), DAYS[2])
    assert report.total == 6
    assert "old question" not in {row.query for row in report.top}
    async with db.transaction() as tx:
        summary = await search_log.query_summary(tx, DAYS[2])
    assert sum(row.asked for row in summary.counts) == 4


async def test_svc_search_querylog_report_counts_what_resolve_names(ready: Db) -> None:
    for query in ("House rules Article 9", "house rules article 9", "House rules", "eleven"):
        await write(ready, NOW.date(), "site", "provisions", query, 1)
    report = await query_report(ready, NOW.date(), days=30, top=20)
    found = report.lookups
    assert (found.read, found.distinct) == (3, 3)
    assert (found.provision, found.act, found.identifier, found.nothing) == (1, 1, 0, 1)
    text = render(report)
    assert "1 name a provision, 1 an act, 0 a CAS or EC number, 1 nothing outright" in text
    assert "all 3 distinct queries in the window were read" in text
    narrowed = await query_report(ready, NOW.date(), days=30, top=1)
    assert (narrowed.lookups.read, narrowed.lookups.provision) == (1, 1)
    assert "only the 1 most asked of 3 distinct queries were read" in render(narrowed)


runner = CliRunner()


def _insert(worker_url: str) -> None:
    today = SystemClock().now().date()
    execute(
        worker_url,
        "INSERT INTO search.queries (day, surface, kind, query, results) VALUES "
        f"('{today}', 'site', 'provisions', 'notified bodies', 2), "
        f"('{today}', 'api', 'changes', 'nothing here', 0), "
        f"('{today - timedelta(days=60)}', 'api', 'changes', 'long ago', 0)",
    )


def test_svc_search_querylog_report_command_prints_the_caveats(
    environment: pytest.MonkeyPatch, worker_url: str
) -> None:
    _insert(worker_url)
    result = runner.invoke(app, ["search", "queries", "--days", "7"])
    assert result.exit_code == 0, result.output
    *body, last = result.stdout.strip().splitlines()
    for caveat in CAVEATS:
        assert f"- {caveat}" in body
    assert "notified bodies" in "\n".join(body)
    assert "long ago" not in result.stdout
    assert json.loads(last) == {
        "emendrix_service": "search queries",
        "status": "complete",
        "rows": 2,
        "distinct": 2,
    }


def test_svc_search_querylog_report_command_prints_json(
    environment: pytest.MonkeyPatch, worker_url: str
) -> None:
    _insert(worker_url)
    result = runner.invoke(app, ["search", "queries", "--json", "--top", "1"])
    assert result.exit_code == 0, result.output
    *body, _ = result.stdout.strip().splitlines()
    report = json.loads("\n".join(body))
    assert report["days"] == 30
    assert report["caveats"] == list(CAVEATS)
    assert report["total"] == 2
    assert [row["query"] for row in report["empty"]] == ["nothing here"]
    assert len(report["top"]) == 1


@pytest.mark.parametrize("option", [["--days", "91"], ["--days", "0"], ["--top", "201"]])
def test_svc_search_querylog_report_command_refuses_a_bound(option: list[str]) -> None:
    result = runner.invoke(app, ["search", "queries", *option])
    assert result.exit_code == 2
