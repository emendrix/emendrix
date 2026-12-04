"""`POST /internal/v1/usage`: a valid batch is added and answered `204`, anything else is refused
with one sentence and writes nothing, a request that came through the public proxy is refused,
and the one internal caller is never held to the search window."""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from emendrix_service import DISCLAIMER
from emendrix_service.app import create_search_app
from emendrix_service.clock import FixedClock
from emendrix_service.db import Db
from emendrix_service.db.tables_search import UsageCount
from emendrix_service.settings import ServiceSettings
from emendrix_service.usage.routes import PROXIED
from tests.conftest import SITE_URL

pytestmark = pytest.mark.anyio

CLIENT_HEADER = "X-Emendrix-Client-IP"
INTAKE = "/internal/v1/usage"


def usage_row(**changes: object) -> dict[str, object]:
    return {
        "day": "2026-12-04",
        "surface": "mcp",
        "kind": "tool",
        "name": "changes_since",
        "outcome": "answered",
        "count": 7,
        **changes,
    }


@pytest.fixture
async def usage_app(settings: ServiceSettings, clock: FixedClock, db: Db) -> AsyncIterator[FastAPI]:
    """The search app over an empty database, taking the client address from a header."""
    configured = settings.model_copy(update={"client_ip_header": CLIENT_HEADER})
    app = create_search_app(configured, clock=clock, embedder=None, db=db)
    async with app.router.lifespan_context(app):
        yield app


@pytest.fixture
async def http(usage_app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=usage_app), base_url=SITE_URL) as client:
        yield client


async def counted(db: Db) -> dict[tuple[str, str, str], int]:
    async with db.transaction() as tx:
        rows = (await tx.execute(select(UsageCount))).scalars()
        return {(u.kind, u.name, u.outcome): u.count for u in rows}


async def test_svc_usage_a_valid_batch_is_added_and_answered_204(http: AsyncClient, db: Db) -> None:
    rows = [
        usage_row(),
        usage_row(name="list_acts", outcome="empty", count=2),
        usage_row(kind="client", name="claude-code", count=1),
    ]
    response = await http.post(INTAKE, json={"rows": rows})
    assert (response.status_code, response.content) == (204, b"")
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["x-robots-tag"] == "noindex"
    again = await http.post(INTAKE, json={"rows": [usage_row(count=3)]})
    assert again.status_code == 204
    assert await counted(db) == {
        ("tool", "changes_since", "answered"): 10,
        ("tool", "list_acts", "empty"): 2,
        ("client", "claude-code", "answered"): 1,
    }


async def test_svc_usage_a_refused_request_row_is_added(http: AsyncClient, db: Db) -> None:
    rows = [
        usage_row(kind="request", name="ping", outcome="limited", count=5),
        usage_row(kind="request", name="tools.list", outcome="limited", count=1),
    ]
    response = await http.post(INTAKE, json={"rows": rows})
    assert response.status_code == 204
    assert await counted(db) == {
        ("request", "ping", "limited"): 5,
        ("request", "tools.list", "limited"): 1,
    }


@pytest.mark.parametrize(
    "body",
    [
        {"rows": [usage_row()] * 501},
        {"rows": [usage_row(name="changes since")]},
        {"rows": [usage_row(name="Changes_Since")]},
        {"rows": [usage_row(name="x" * 41)]},
        {"rows": [usage_row(count=0)]},
        {"rows": [usage_row(count=100_001)]},
        {"rows": [usage_row(surface="api")]},
        {"rows": [usage_row(outcome="refused")]},
        {"rows": [usage_row(kind="client", outcome="error")]},
        {"rows": [usage_row(kind="request", name="ping", outcome="answered")]},
        {"rows": [usage_row(kind="request", name="ping", outcome="error")]},
        {"rows": [usage_row(kind="session", name="ping", outcome="limited")]},
        {"rows": [usage_row(query="bins")]},
        {"rows": [usage_row(day="yesterday")]},
        {"items": []},
    ],
)
async def test_svc_usage_a_bad_batch_is_422_and_writes_nothing(
    http: AsyncClient, db: Db, body: dict[str, object]
) -> None:
    response = await http.post(INTAKE, json=body)
    assert response.status_code == 422
    assert response.json()["disclaimer"] == DISCLAIMER
    assert response.json()["error"].startswith("the body is not a usage batch")
    assert await counted(db) == {}


async def test_svc_usage_a_body_that_is_not_json_is_422(http: AsyncClient) -> None:
    response = await http.post(INTAKE, content=b"rows=1")
    assert response.status_code == 422


async def test_svc_usage_a_body_over_the_cap_is_413_unread(http: AsyncClient, db: Db) -> None:
    response = await http.post(INTAKE, content=b" " * (256 * 1024 + 1))
    assert response.status_code == 413
    assert await counted(db) == {}


async def test_svc_usage_a_request_through_the_public_proxy_is_403_and_writes_nothing(
    http: AsyncClient, db: Db
) -> None:
    response = await http.post(
        INTAKE, json={"rows": [usage_row()]}, headers={CLIENT_HEADER: "203.0.113.9"}
    )
    assert response.status_code == 403
    assert response.json()["error"] == PROXIED
    assert await counted(db) == {}


async def test_svc_usage_without_a_configured_header_any_header_is_ignored(
    settings: ServiceSettings, clock: FixedClock, db: Db
) -> None:
    app = create_search_app(settings, clock=clock, embedder=None, db=db)
    transport = ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=transport, base_url=SITE_URL) as client,
    ):
        response = await client.post(
            INTAKE, json={"rows": [usage_row()]}, headers={CLIENT_HEADER: "203.0.113.9"}
        )
    assert response.status_code == 204


async def test_svc_usage_the_intake_is_not_held_to_the_search_window(
    http: AsyncClient, db: Db
) -> None:
    statuses = {
        (await http.post(INTAKE, json={"rows": [usage_row(count=1)]})).status_code
        for _ in range(70)
    }
    assert statuses == {204}
    assert await counted(db) == {("tool", "changes_since", "answered"): 70}


async def test_svc_usage_the_intake_answers_post_only(http: AsyncClient) -> None:
    assert (await http.get(INTAKE)).status_code == 405
