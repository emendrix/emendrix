"""The anonymous query log: normalised, one row per answered search with the surface the request
named, none for a text lookup or a refusal, and a log that fails never fails the search."""

from __future__ import annotations

import logging

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from starlette.requests import Request

from emendrix_service.db import Db, search_log
from emendrix_service.db.tables import LoggedQuery
from emendrix_service.search.models import ProvisionHit, SearchAnswer, TextArgs
from emendrix_service.search.querylog import logged_results, normalise, surface
from tests.conftest import NOW
from tests.test_svc_search_routes import http as http
from tests.test_svc_search_routes import ready as ready
from tests.test_svc_search_routes import search_app as search_app

pytestmark = pytest.mark.anyio


async def logged(db: Db) -> list[tuple[object, ...]]:
    async with db.transaction() as tx:
        rows = await tx.execute(
            select(
                LoggedQuery.day,
                LoggedQuery.surface,
                LoggedQuery.kind,
                LoggedQuery.query,
                LoggedQuery.results,
            ).order_by(LoggedQuery.id)
        )
        return [tuple(row) for row in rows]


@pytest.mark.parametrize(
    ("asked", "kept"),
    [
        ("  Deepfake\tLABELLING \n", "deepfake labelling"),
        ("\ufb01ling", "filing"),
        ("Stra\u00dfe", "strasse"),
        ("MDR\u00a010(9)", "mdr 10(9)"),
        ("ab " * 150, ("ab " * 150)[:200].strip()),
    ],
)
def test_svc_search_querylog_normalises(asked: str, kept: str) -> None:
    assert normalise(asked) == kept
    assert len(normalise(asked)) <= 200


def _request(headers: dict[str, str]) -> Request:
    raw = [(name.lower().encode(), value.encode()) for name, value in headers.items()]
    return Request({"type": "http", "headers": raw})


@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ({"X-Emendrix-Surface": "mcp"}, "mcp"),
        ({"X-Emendrix-Surface": " MCP "}, "mcp"),
        ({"X-Emendrix-Surface": "site"}, "api"),
        ({"X-Emendrix-Surface": "anything"}, "api"),
        ({}, "api"),
    ],
)
def test_svc_search_querylog_reads_the_surface_from_the_header(
    headers: dict[str, str], expected: str
) -> None:
    assert surface(_request(headers)) == expected


async def test_svc_search_querylog_one_row_per_answered_search_and_none_for_text(
    http: AsyncClient, ready: Db
) -> None:
    first = await http.get(
        "/search/v1/provisions",
        params={"q": "  Eleven  "},
        headers={"X-Emendrix-Surface": "mcp", "X-Emendrix-Client-IP": "203.0.113.5"},
    )
    second = await http.get("/search/v1/changes", params={"q": "Parcels hallway", "limit": "2"})
    text = await http.get("/search/v1/text", params={"act": "toy/house-rules", "location": "AR 1"})
    refused = await http.get("/search/v1/provisions", params={"q": "eleven", "limit": "99"})
    assert [r.status_code for r in (first, second, text, refused)] == [200, 200, 200, 422]
    found = len(first.json()["results"])
    assert await logged(ready) == [
        (NOW.date(), "mcp", "provisions", "eleven", found),
        (NOW.date(), "api", "changes", "parcels hallway", 2),
    ]


async def test_svc_search_querylog_a_broken_log_does_not_break_the_answer(
    http: AsyncClient, ready: Db, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async def refuse(*args: object) -> None:
        raise RuntimeError("the log is down")

    monkeypatch.setattr(search_log, "log_query", refuse)
    caplog.set_level(logging.WARNING)
    response = await http.get("/search/v1/provisions", params={"q": "eleven"})
    assert response.status_code == 200
    assert response.json()["results"]
    assert await logged(ready) == []
    assert "the query log refused a row: RuntimeError" in caplog.text
    assert "eleven" not in caplog.text


async def test_svc_search_querylog_logs_0_when_nothing_matched_the_words(
    http: AsyncClient, ready: Db
) -> None:
    response = await http.get("/search/v1/provisions", params={"q": "xqzvplm frobnicate"})
    assert response.status_code == 200
    body = response.json()
    assert body["nothing_matched"] is True
    assert body["results"] and {hit["match"] for hit in body["results"]} == {"similar"}
    assert await logged(ready) == [(NOW.date(), "api", "provisions", "xqzvplm frobnicate", 0)]


def _answer(results: int, *, nothing_matched: bool) -> SearchAnswer[ProvisionHit]:
    hit = ProvisionHit(
        corpus="toy",
        act="house-rules",
        act_label="House rules",
        location="AR 1",
        unit="AR 1",
        label="Art. 1",
        heading=None,
        excerpt="Quiet hours run from eleven at night.",
        match="similar",
        similarity_note=None,
        version="v3",
        version_date=None,
        page_url="",
        authority_url="",
        changes=0,
        last_changed=None,
        text_args=TextArgs(act="toy/house-rules", location="AR 1", version="v3"),
    )
    return SearchAnswer[ProvisionHit](
        query="q",
        kind="provisions",
        mode="hybrid",
        resolved=None,
        results=(hit,) * results,
        next_cursor=None,
        notes=(),
        disclaimer="",
        nothing_matched=nothing_matched,
    )


@pytest.mark.parametrize(
    ("results", "nothing_matched", "kept"),
    [(3, False, 3), (0, False, 0), (3, True, 0), (0, True, 0)],
)
def test_svc_search_querylog_logged_results_is_0_when_nothing_matched(
    results: int, nothing_matched: bool, kept: int
) -> None:
    assert logged_results(_answer(results, nothing_matched=nothing_matched)) == kept
