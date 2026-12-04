"""`GET /usage/`: the counts as stored, in the site's shell, `noindex`, with no script of its own,
saying what each figure means and that it counts requests rather than anyone who sent them."""

from __future__ import annotations

import re
from collections.abc import AsyncIterator
from datetime import date

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response

from emendrix_service.app import create_search_app
from emendrix_service.clock import FixedClock
from emendrix_service.db import Db
from emendrix_service.settings import ServiceSettings
from emendrix_service.usage.models import Week
from emendrix_service.usage.page import WEEKS, share, week_lines
from emendrix_service.web.security import CONTENT_SECURITY_POLICY
from tests.conftest import NOW, SITE_URL

pytestmark = pytest.mark.anyio

CLIENT_HEADER = "X-Emendrix-Client-IP"
PAGE = "/usage/"
TODAY = NOW.date()
"""A Monday: the newest week the page shows starts on it."""


@pytest.fixture
async def usage_app(settings: ServiceSettings, clock: FixedClock, db: Db) -> AsyncIterator[FastAPI]:
    configured = settings.model_copy(update={"client_ip_header": CLIENT_HEADER})
    app = create_search_app(configured, clock=clock, embedder=None, db=db)
    async with app.router.lifespan_context(app):
        yield app


@pytest.fixture
async def http(usage_app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=usage_app), base_url=SITE_URL) as client:
        yield client


def main(response: Response) -> str:
    found = re.search(r'<main id="content">(.*)</main>', response.text, re.S)
    assert found is not None
    return found.group(1)


def words(markup: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", markup).split()).lower()


def cells(markup: str) -> list[list[str]]:
    rows = re.findall(r"<tr>(.*?)</tr>", markup, re.S)
    return [[words(cell) for cell in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row)] for row in rows]


async def test_svc_usage_page_is_noindex_in_the_shell_with_no_script_of_its_own(
    http: AsyncClient,
) -> None:
    response = await http.get(PAGE)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["x-robots-tag"] == "noindex"
    assert response.headers["content-security-policy"] == CONTENT_SECURITY_POLICY
    assert "set-cookie" not in response.headers
    assert "<script" not in main(response)
    assert "<script" not in response.text
    assert "<title>How the MCP server is used</title>" in response.text
    assert 'href="/account/privacy"' in response.text
    assert (await http.head(PAGE)).status_code == 200


async def test_svc_usage_page_says_no_requests_for_an_empty_store(http: AsyncClient) -> None:
    content = main(await http.get(PAGE))
    table = cells(content)
    weekly = [row for row in table if len(row) == 2]
    assert len(weekly) == WEEKS
    assert weekly[0] == [TODAY.isoformat(), "no requests"]
    assert all(row[1] == "no requests" for row in weekly)
    assert "by tool, the last 28 days no requests" in words(content)


async def test_svc_usage_page_shows_the_counts_after_an_intake(http: AsyncClient) -> None:
    today = TODAY.isoformat()
    rows = [
        {"day": today, "surface": "mcp", "kind": "tool", "name": "changes_since",
         "outcome": "answered", "count": 6},
        {"day": today, "surface": "mcp", "kind": "tool", "name": "list_acts",
         "outcome": "empty", "count": 1},
        {"day": today, "surface": "mcp", "kind": "tool", "name": "list_acts",
         "outcome": "limited", "count": 1},
        {"day": today, "surface": "mcp", "kind": "client", "name": "claude-code",
         "outcome": "answered", "count": 4},
        {"day": today, "surface": "mcp", "kind": "request", "name": "ping",
         "outcome": "limited", "count": 3},
    ]  # fmt: skip
    assert (await http.post("/internal/v1/usage", json={"rows": rows})).status_code == 204
    table = cells(main(await http.get(PAGE)))
    assert [today, "6", "8", "12.5%", "12.5%", "3", "1"] in table
    assert ["changes_since", "6", "0", "0", "0"] in table
    assert ["list_acts", "0", "1", "0", "1"] in table


async def test_svc_usage_page_counts_requests_and_never_says_who_sent_them(
    http: AsyncClient,
) -> None:
    text = words(main(await http.get(PAGE)))
    assert "these are counts of requests, not of people." in text
    assert "users" not in text
    assert text.count("people") == 1
    for never in ("address", "arguments", "words searched for", "user agents"):
        assert never in text


async def test_svc_usage_page_counts_against_the_search_window(http: AsyncClient) -> None:
    statuses = [
        (await http.get(PAGE, headers={CLIENT_HEADER: "203.0.113.9"})).status_code
        for _ in range(61)
    ]
    assert statuses[:60] == [200] * 60
    assert statuses[60] == 429


def test_svc_usage_shares_are_given_to_one_decimal_place() -> None:
    assert share(1, 3) == "33.3%"
    assert share(0, 5) == "0.0%"
    assert share(0, 0) == "no tool calls"


def test_svc_usage_week_lines_are_the_last_26_iso_weeks_newest_first() -> None:
    wednesday = date(2026, 12, 2)
    held = (Week(starting=date(2026, 11, 23), answered=2),)
    lines = week_lines(wednesday, held)
    assert len(lines) == WEEKS
    assert [line.starting for line in lines[:2]] == [date(2026, 11, 30), date(2026, 11, 23)]
    assert lines[-1].starting == date(2026, 6, 8)
    assert (lines[0].quiet, lines[1].quiet, lines[1].answered) == (True, False, 2)


async def test_svc_usage_page_shows_a_week_with_only_refused_requests(http: AsyncClient) -> None:
    today = TODAY.isoformat()
    rows = [
        {"day": today, "surface": "mcp", "kind": "request", "name": "initialize",
         "outcome": "limited", "count": 2},
    ]  # fmt: skip
    assert (await http.post("/internal/v1/usage", json={"rows": rows})).status_code == 204
    content = main(await http.get(PAGE))
    assert [today, "0", "0", "no tool calls", "no tool calls", "2", "0"] in cells(content)
    text = words(content)
    assert "refused requests that were not tool calls" in text
    assert "by day and method name only" in text
    assert "initialize" not in text
