"""A login role in `emendrix_search_reader` is all the search process needs, and through it the
process can read nothing of the accounts and write nothing but the query log.

The role is created on the session's server for this test alone, named after the worker so
parallel workers never share one, and dropped afterwards. The app connects as it; the rows it
searches were written by the owner.
"""

from __future__ import annotations

import secrets
from collections.abc import AsyncIterator, Iterator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ProgrammingError

from emendrix_service.app import create_search_app
from emendrix_service.clock import FixedClock
from emendrix_service.db import COMMAND_POOL, Db
from emendrix_service.search.fake import FakeEmbedder
from emendrix_service.settings import ServiceSettings
from tests.conftest import SITE_URL, execute
from tests.test_svc_search_routes import ready as ready

pytestmark = pytest.mark.anyio

READER = "emendrix_search_reader"


def _login(pg_url: str, name: str, *, member: bool) -> Iterator[tuple[str, str]]:
    password = secrets.token_hex(16)
    grant = f" IN ROLE {READER}" if member else ""
    execute(
        pg_url,
        f"DROP ROLE IF EXISTS {name}",
        f"CREATE ROLE {name} LOGIN PASSWORD '{password}'{grant}",
    )
    try:
        yield name, password
    finally:
        execute(pg_url, f"DROP ROLE IF EXISTS {name}")


@pytest.fixture
def reader_login(pg_url: str, worker_id: str) -> Iterator[tuple[str, str]]:
    yield from _login(pg_url, f"svc_search_{worker_id}", member=True)


@pytest.fixture
def stranger_login(pg_url: str, worker_id: str) -> Iterator[tuple[str, str]]:
    yield from _login(pg_url, f"svc_stranger_{worker_id}", member=False)


def _url(worker_url: str, login: tuple[str, str]) -> str:
    name, password = login
    url = make_url(worker_url).set(username=name, password=password)
    return url.render_as_string(hide_password=False)


@pytest.fixture
async def as_reader(worker_url: str, reader_login: tuple[str, str]) -> AsyncIterator[Db]:
    settings = ServiceSettings.model_validate(
        {
            "database_url": _url(worker_url, reader_login),
            "site_url": SITE_URL,
            "allowed_hosts": ("example.org",),
            "secret_key": "A" * 44,
        }
    )
    database = Db.connect(settings, pool_size=COMMAND_POOL)
    try:
        yield database
    finally:
        await database.dispose()


def _app(settings: ServiceSettings, clock: FixedClock, url: str) -> FastAPI:
    configured = settings.model_copy(update={"database_url": SecretStr(url)})
    return create_search_app(configured, clock=clock, embedder=FakeEmbedder())


async def test_svc_search_role_a_reader_login_serves_every_route(
    ready: Db,
    settings: ServiceSettings,
    clock: FixedClock,
    worker_url: str,
    reader_login: tuple[str, str],
) -> None:
    app = _app(settings, clock, _url(worker_url, reader_login))
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url=SITE_URL) as http:
            answers = [
                await http.get("/healthz"),
                await http.get("/readyz"),
                await http.get("/search/v1/provisions", params={"q": "eleven"}),
                await http.get("/search/v1/changes", params={"q": "parcels hallway"}),
                await http.get(
                    "/search/v1/text", params={"act": "toy/house-rules", "location": "AN I"}
                ),
            ]
    assert [(answer.status_code, answer.text[:2]) for answer in answers[:2]] == [
        (200, "ok"),
        (200, "ok"),
    ]
    assert all(answer.status_code == 200 for answer in answers)
    assert answers[2].json()["results"] and answers[3].json()["results"]
    assert answers[4].json()["unavailable"] == []
    async with ready.transaction() as tx:
        count: int = (await tx.execute(text("SELECT count(*) FROM search.queries"))).scalar_one()
    assert count == 2


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT count(*) FROM app.users",
        "SELECT count(*) FROM notify.announced",
        "SELECT count(*) FROM notify.alembic_version",
        "INSERT INTO search.texts (digest, comparison_text) VALUES ('d', 't')",
        "DELETE FROM search.queries",
        "DELETE FROM content.acts",
    ],
)
async def test_svc_search_role_a_reader_login_is_refused_beyond_its_grants(
    as_reader: Db, statement: str
) -> None:
    with pytest.raises(ProgrammingError, match="permission denied"):
        async with as_reader.transaction() as tx:
            await tx.execute(text(statement))


async def test_svc_search_role_readyz_names_what_a_login_without_the_role_cannot_use(
    settings: ServiceSettings,
    clock: FixedClock,
    worker_url: str,
    stranger_login: tuple[str, str],
) -> None:
    app = _app(settings, clock, _url(worker_url, stranger_login))
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url=SITE_URL) as http:
            response = await http.get("/readyz")
    assert response.status_code == 503
    assert response.text.startswith("the search process cannot use content.acts,")
    assert "search.queries" in response.text
    assert "app." not in response.text and "notify." not in response.text
