"""`emendrix-service migrate` brings an empty or an older database to the newest migration."""

from __future__ import annotations

import json
from collections.abc import Iterator

import anyio
import psycopg
import pytest
from alembic import command
from sqlalchemy.engine import make_url
from typer.testing import CliRunner

from emendrix_service.cli import app
from emendrix_service.db import Db
from emendrix_service.db.migrate import alembic_config, current_matches_head
from emendrix_service.settings import variable
from tests.conftest import SECRET_KEY, SITE_URL, database_url, drop, execute, service_settings

runner = CliRunner()


@pytest.fixture
def empty_url(pg_url: str, worker_id: str) -> Iterator[str]:
    name = f"svc_{worker_id}_empty"
    execute(pg_url, f"DROP DATABASE IF EXISTS {name} WITH (FORCE)", f"CREATE DATABASE {name}")
    yield database_url(pg_url, name)
    drop(pg_url, name)


async def at_head(url: str) -> bool:
    db = Db.connect(service_settings(url))
    try:
        return await current_matches_head(db)
    finally:
        await db.dispose()


@pytest.mark.usefixtures("no_service_environment")
def test_svc_migrate_upgrades_an_empty_database(
    empty_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name, value in (
        ("database_url", empty_url),
        ("site_url", SITE_URL),
        ("allowed_hosts", "example.org"),
        ("secret_key", SECRET_KEY),
    ):
        monkeypatch.setenv(variable(name), value)
    assert not anyio.run(at_head, empty_url)
    result = runner.invoke(app, ["migrate"])
    assert result.exit_code == 0, result.output
    last = json.loads(result.stdout.strip().splitlines()[-1])
    assert last == {"emendrix_service": "migrate", "status": "complete", "head": "0008"}
    assert anyio.run(at_head, empty_url)
    again = runner.invoke(app, ["migrate"])
    assert again.exit_code == 0, again.output


@pytest.mark.usefixtures("no_service_environment")
def test_svc_migrate_stops_without_its_settings() -> None:
    result = runner.invoke(app, ["migrate"])
    assert result.exit_code == 2
    assert result.stderr == "emendrix-service: EMENDRIX_SERVICE_DATABASE_URL is not set\n"


def test_svc_migrate_brings_a_0001_database_with_items_to_0002(empty_url: str) -> None:
    config = alembic_config(service_settings(empty_url))
    command.upgrade(config, "0001")
    execute(
        empty_url,
        "INSERT INTO app.users (id, email, status, created_at, verified_at, last_signin_at, "
        "last_seen_at) VALUES ('00000000-0000-4000-8000-000000000001', 'old@example.org', "
        "'active', now(), now(), now(), now())",
        "INSERT INTO app.watchlists (id, user_id, name, cadence, date_alerts, created_at) VALUES "
        "('00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000001', "
        "'list', 'weekly', true, now())",
        "INSERT INTO app.watch_items (id, watchlist_id, kind, corpus, act_key, created_at) "
        "VALUES ('00000000-0000-4000-8000-000000000003', "
        "'00000000-0000-4000-8000-000000000002', 'act', 'toy', 'house-rules', now())",
    )
    command.upgrade(config, "head")
    assert anyio.run(at_head, empty_url)
    execute(
        empty_url,
        "INSERT INTO app.watch_items (id, watchlist_id, kind, identifier, created_at) VALUES "
        "('00000000-0000-4000-8000-000000000004', '00000000-0000-4000-8000-000000000002', "
        "'substance', 'cas:50-00-0', now())",
    )
    with pytest.raises(psycopg.errors.UniqueViolation):
        execute(
            empty_url,
            "INSERT INTO app.watch_items (id, watchlist_id, kind, identifier, created_at) VALUES "
            "('00000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000002', "
            "'substance', 'cas:50-00-0', now())",
        )


def test_svc_migrate_brings_a_0002_database_with_items_to_0003(empty_url: str) -> None:
    config = alembic_config(service_settings(empty_url))
    command.upgrade(config, "0002")
    execute(
        empty_url,
        "INSERT INTO app.users (id, email, status, created_at, verified_at, last_signin_at, "
        "last_seen_at) VALUES ('00000000-0000-4000-8000-000000000001', 'old@example.org', "
        "'active', now(), now(), now(), now())",
        "INSERT INTO app.watchlists (id, user_id, name, cadence, date_alerts, created_at) VALUES "
        "('00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000001', "
        "'list', 'weekly', true, now())",
        "INSERT INTO app.watch_items (id, watchlist_id, kind, identifier, created_at) VALUES "
        "('00000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000002', "
        "'substance', 'cas:50-00-0', now())",
    )
    command.upgrade(config, "head")
    assert anyio.run(at_head, empty_url)
    url = make_url(empty_url).set(drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(url) as connection:
        items = connection.execute("SELECT kind::text, identifier FROM app.watch_items").fetchall()
        tables = connection.execute(
            "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'search'"
        ).fetchone()
    assert items == [("substance", "cas:50-00-0")]
    assert tables == (12,)


def test_svc_migrate_brings_a_0003_database_with_logged_queries_to_head(empty_url: str) -> None:
    config = alembic_config(service_settings(empty_url))
    command.upgrade(config, "0003")
    execute(
        empty_url,
        "INSERT INTO search.queries (day, surface, kind, query, results) VALUES "
        "('2026-12-01', 'api', 'provisions', 'bins', 2)",
    )
    command.upgrade(config, "head")
    assert anyio.run(at_head, empty_url)
    execute(
        empty_url,
        "INSERT INTO search.usage (day, surface, kind, name, outcome, count) VALUES "
        "('2026-12-01', 'mcp', 'tool', 'list_acts', 'answered', 3)",
    )
    url = make_url(empty_url).set(drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(url) as connection:
        queries = connection.execute("SELECT query, results FROM search.queries").fetchall()
        usage = connection.execute("SELECT name, count FROM search.usage").fetchall()
        grants = connection.execute(
            "SELECT privilege_type FROM information_schema.table_privileges "
            "WHERE grantee = 'emendrix_search_reader' AND table_schema = 'search' "
            "AND table_name = 'usage' ORDER BY privilege_type"
        ).fetchall()
    assert queries == [("bins", 2)]
    assert usage == [("list_acts", 3)]
    assert grants == [("INSERT",), ("SELECT",), ("UPDATE",)]


def test_svc_migrate_brings_a_0004_database_with_usage_counts_to_head(empty_url: str) -> None:
    config = alembic_config(service_settings(empty_url))
    command.upgrade(config, "0004")
    execute(
        empty_url,
        "INSERT INTO search.usage (day, surface, kind, name, outcome, count) VALUES "
        "('2026-12-01', 'mcp', 'client', 'claude-code', 'answered', 2)",
    )
    command.upgrade(config, "head")
    assert anyio.run(at_head, empty_url)
    execute(
        empty_url,
        "INSERT INTO search.usage (day, surface, kind, name, outcome, count) VALUES "
        "('2026-12-01', 'mcp', 'request', 'ping', 'limited', 5)",
    )
    url = make_url(empty_url).set(drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(url) as connection:
        usage = connection.execute(
            "SELECT kind, name, count FROM search.usage ORDER BY kind"
        ).fetchall()
        checks = connection.execute(
            "SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = 'ck_usage_kind'"
        ).fetchall()
    assert usage == [("client", "claude-code", 2), ("request", "ping", 5)]
    assert len(checks) == 1 and "'request'" in checks[0][0]


def test_svc_migrate_brings_a_0005_database_with_versions_to_0006(empty_url: str) -> None:
    config = alembic_config(service_settings(empty_url))
    command.upgrade(config, "0005")
    execute(
        empty_url,
        "INSERT INTO search.versions (corpus, act_key, version, version_date, document_url, "
        "current, units) VALUES ('toy', 'house-rules', 'v2', '2026-01-01', '', true, 2)",
    )
    command.upgrade(config, "head")
    assert anyio.run(at_head, empty_url)
    url = make_url(empty_url).set(drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(url) as connection:
        rows = connection.execute("SELECT version, units, deleted FROM search.versions").fetchall()
    assert rows == [("v2", 2, None)], "a version indexed before the list is not known"


def test_svc_migrate_brings_a_0007_database_with_changes_to_0008(empty_url: str) -> None:
    config = alembic_config(service_settings(empty_url))
    command.upgrade(config, "0007")
    execute(
        empty_url,
        "INSERT INTO content.acts (corpus, act_key, label, long_name, domain, aliases, url, feed, "
        "title, waiting) VALUES ('toy', 'house-rules', '', '', '', '{}', '', '', '', '[]')",
        "INSERT INTO content.events (event_key, corpus, act_key, entry_key, from_version, "
        "to_version, detected_on, in_force, updated_on, path, sha256) VALUES "
        "('toy/house-rules@v2', 'toy', 'house-rules', 'v2', 'v1', 'v2', '2026-01-01', '{}', "
        "'2026-01-01', '', '')",
        "INSERT INTO content.changes (event_key, location, occurrence, unit, change_type, "
        "disputed, signals, applies_from, dates_added, dates_removed, amending_acts, "
        "changed_within, outcome, unexplained_kind, unexplained, sentences, anchor) VALUES "
        "('toy/house-rules@v2', 'AR 2', 1, 'AR 2', 'MODIFIED', false, '{}', 'unknown', '{}', "
        "'{}', '{}', '{}', '', '', '', '[]', '')",
    )
    command.upgrade(config, "head")
    assert anyio.run(at_head, empty_url)
    url = make_url(empty_url).set(drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(url) as connection:
        rows = connection.execute("SELECT location, row_note FROM content.changes").fetchall()
    assert rows == [("AR 2", "")], "a change loaded before the column carries no sentence"
