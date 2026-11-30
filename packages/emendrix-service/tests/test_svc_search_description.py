"""The search page names itself in the head's description, escaped for an attribute, whether
asked a query or not; the closed page, which is the site's not-found page, names nothing."""

from __future__ import annotations

from collections.abc import AsyncIterator
from html import escape

import pytest
from httpx import AsyncClient

from emendrix_service.db import Db
from emendrix_service.search.fake import FakeEmbedder
from emendrix_service.search.routes_page import SEARCH_DESCRIPTION
from emendrix_service.web.shell import DESCRIPTION_MARKER
from tests.test_svc_search_page import Opener
from tests.test_svc_search_page import opened as opened
from tests.test_svc_search_page import page_client as page_client
from tests.test_svc_search_routes import http as http
from tests.test_svc_search_routes import ready as ready
from tests.test_svc_search_routes import search_app as search_app

pytestmark = pytest.mark.anyio

DESCRIBED = f'<meta name="description" content="{escape(SEARCH_DESCRIPTION, quote=True)}">'


@pytest.fixture
async def page(page_client: Opener) -> AsyncIterator[AsyncClient]:
    async with page_client(FakeEmbedder()) as client:
        yield client


@pytest.mark.parametrize("params", [{}, {"q": "eleven"}])
async def test_svc_search_description_names_the_open_page(
    page: AsyncClient, params: dict[str, str]
) -> None:
    response = await page.get("/search", params=params)
    assert response.status_code == 200
    assert SEARCH_DESCRIPTION.startswith("Search the provisions and recorded changes ")
    assert response.text.count('<meta name="description"') == 1
    assert response.text.count(DESCRIBED) == 1
    assert DESCRIPTION_MARKER not in response.text


async def test_svc_search_description_is_empty_on_the_closed_page(
    http: AsyncClient, ready: Db
) -> None:
    response = await http.get("/search", params={"q": "eleven"})
    assert response.status_code == 404
    assert '<meta name="description" content="">' in response.text
    assert SEARCH_DESCRIPTION not in response.text
