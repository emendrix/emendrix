"""The `/search` page over HTTP: closed until the setting opens it, then a form, cards that link
their Emendrix page and the authority's text, the doors when nothing is asked or found, no
script, `noindex, follow`, one logged query per search, and the same per-address limit as the
API.

The app runs over the fixture store and the record fixture, indexed with the fake embedder.
"""

from __future__ import annotations

import re
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Final

import pytest
from httpx import ASGITransport, AsyncClient, Response

from emendrix_service.app import create_search_app
from emendrix_service.clock import FixedClock
from emendrix_service.db import Db
from emendrix_service.search.embedder import Embedder
from emendrix_service.search.fake import FailingEmbedder, FakeEmbedder
from emendrix_service.search.models import SIMILARITY_NOTE
from emendrix_service.search.page import KEYWORD_ONLY
from emendrix_service.search.routes import PER_MINUTE
from emendrix_service.settings import ServiceSettings
from emendrix_service.web.security import CONTENT_SECURITY_POLICY
from tests.conftest import NOW, SITE_URL
from tests.test_svc_search_querylog import logged
from tests.test_svc_search_routes import CLIENT_HEADER
from tests.test_svc_search_routes import http as http
from tests.test_svc_search_routes import ready as ready
from tests.test_svc_search_routes import search_app as search_app

pytestmark = pytest.mark.anyio

HREF: Final = re.compile(r'href="([^"]*)"')

Opener = Callable[[Embedder | None], AbstractAsyncContextManager[AsyncClient]]


@pytest.fixture
def opened(settings: ServiceSettings) -> ServiceSettings:
    return settings.model_copy(update={"search_page_open": True, "client_ip_header": CLIENT_HEADER})


@pytest.fixture
def page_client(opened: ServiceSettings, clock: FixedClock, ready: Db) -> Opener:
    """A client of the search app with the page open, over the embedder given."""

    @asynccontextmanager
    async def client(embedder: Embedder | None) -> AsyncIterator[AsyncClient]:
        app = create_search_app(opened, clock=clock, embedder=embedder, db=ready)
        async with app.router.lifespan_context(app):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url=SITE_URL) as http:
                yield http

    return client


@pytest.fixture
async def page(page_client: Opener) -> AsyncIterator[AsyncClient]:
    async with page_client(FakeEmbedder()) as http:
        yield http


def assert_page_headers(response: Response) -> None:
    assert response.headers["x-robots-tag"] == "noindex, follow"
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["content-security-policy"] == CONTENT_SECURITY_POLICY
    assert "set-cookie" not in response.headers
    assert response.headers["content-type"].startswith("text/html")


def main(response: Response) -> str:
    """The part of the page the service wrote: between the shell's `<main>` and `</main>`."""
    return response.text.split('<main id="content">', 1)[1].split("</main>", 1)[0]


async def test_svc_search_page_is_the_site_404_while_closed(http: AsyncClient, ready: Db) -> None:
    response = await http.get("/search", params={"q": "eleven"})
    assert response.status_code == 404
    assert "Page not found" in response.text
    assert "does not match anything the site publishes" in response.text
    assert response.headers["x-robots-tag"] == "noindex"
    assert await logged(ready) == []


async def test_svc_search_page_with_no_query_shows_the_form_and_the_doors(
    page: AsyncClient, ready: Db
) -> None:
    response = await page.get("/search")
    assert response.status_code == 200
    assert_page_headers(response)
    body = main(response)
    assert 'role="search"' in body
    assert 'name="q"' in body and 'name="kind"' in body and 'name="since"' in body
    assert '<option value="toy/house-rules">House Rules of Flat 3B</option>' in body
    assert "Try a search" in body
    assert body.count('<input type="hidden" name="q"') == 2  # two acts, two examples
    assert "Browse the acts" in body
    assert 'href="/api/"' in body
    assert "<script" not in response.text
    assert "Account" in response.text
    assert "sets no cookie" in response.text
    assert await logged(ready) == []


async def test_svc_search_page_a_query_gives_cards_with_both_links(
    page: AsyncClient, ready: Db
) -> None:
    response = await page.get("/search", params={"q": "eleven"})
    assert response.status_code == 200
    assert_page_headers(response)
    body = main(response)
    assert "Article 1, House Rules of Flat 3B" in body
    assert f'href="{SITE_URL}/acts/house-rules/"' in body
    assert 'href="doc:house-rules:v3#art_1"' in body
    assert "Quiet hours run from eleven at night." in body
    assert re.search(r'<span class="tag">(keyword|keyword and similar)</span>', body)
    assert re.search(r"changed (once|\d+ times)|not changed since the first stored version", body)
    assert "<script" not in response.text
    assert await logged(ready) == [(NOW.date(), "site", "provisions", "eleven", body_cards(body))]


def body_cards(body: str) -> int:
    return body.count('<article class="row-line">')


async def test_svc_search_page_a_similar_card_carries_the_note(page: AsyncClient) -> None:
    response = await page.get("/search", params={"q": "hedges trimmed autumn"})
    body = main(response)
    assert '<span class="tag">similar</span>' in body
    assert SIMILARITY_NOTE in body
    assert "no EUR-Lex address is known for it" in body


async def test_svc_search_page_says_when_it_is_keyword_only(
    page_client: Opener,
) -> None:
    async with page_client(FailingEmbedder()) as http:
        response = await http.get("/search", params={"q": "eleven"})
    assert response.status_code == 200
    assert KEYWORD_ONLY in main(response)


async def test_svc_search_page_nothing_found_shows_the_doors(
    page_client: Opener, ready: Db
) -> None:
    async with page_client(None) as http:
        response = await http.get("/search", params={"q": "xylophone", "kind": "changes"})
    rows = await logged(ready)
    body = main(response)
    assert response.status_code == 200
    assert "Nothing matched" in body
    assert "Try a search" in body and "Browse the acts" in body and 'href="/api/"' in body
    assert [row[1:] for row in rows] == [("site", "changes", "xylophone", 0)]


async def test_svc_search_page_links_no_search_address_but_the_next_results(
    page: AsyncClient,
) -> None:
    for params in ({}, {"q": "rules"}, {"q": "parcels hallway", "kind": "changes"}):
        response = await page.get("/search", params=params)
        for href in HREF.findall(response.text):
            if "/search" in href:
                assert href.startswith("/search?") and "cursor=" in href, href


async def test_svc_search_page_escapes_the_query(page: AsyncClient) -> None:
    response = await page.get("/search", params={"q": "<b>bins</b>"})
    assert response.status_code == 200
    assert "<b>bins</b>" not in response.text
    assert "&lt;b&gt;bins&lt;/b&gt;" in response.text


async def test_svc_search_page_a_bad_date_is_said_and_not_applied(page: AsyncClient) -> None:
    response = await page.get(
        "/search", params={"q": "parcels hallway", "kind": "changes", "since": "yesterday"}
    )
    assert response.status_code == 200
    body = main(response)
    assert "The date was not read" in body
    assert "Article 4" in body


async def test_svc_search_page_shares_the_api_limit(
    opened: ServiceSettings, clock: FixedClock, ready: Db
) -> None:
    app = create_search_app(opened, clock=clock, embedder=None, db=ready)
    one = {CLIENT_HEADER: "203.0.113.9"}
    for _ in range(PER_MINUTE):
        assert app.state.search_window.hit("203.0.113.9")
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url=SITE_URL) as client,
    ):
        refused = await client.get("/search", params={"q": "bins"}, headers=one)
        api = await client.get("/search/v1/provisions", params={"q": "bins"}, headers=one)
    assert refused.status_code == 429
    assert refused.headers["retry-after"] == "60"
    assert refused.headers["x-robots-tag"] == "noindex, follow"
    assert "Too many searches" in main(refused)
    assert api.status_code == 429
    assert await logged(ready) == []
