"""The search process over HTTP: each route answers the query engine's model as JSON, every
answer is `noindex`, a successful API answer is publicly cacheable and nothing else is, bad
parameters are a one-line JSON refusal with the disclaimer, and an address is held to 60
requests a minute.

The app runs over the fixture store and the record fixture, indexed with the fake embedder.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Headers

from emendrix_record.record import Record
from emendrix_service import DISCLAIMER
from emendrix_service.app import create_search_app
from emendrix_service.clock import FixedClock
from emendrix_service.db import Db
from emendrix_service.load.run import load
from emendrix_service.search.fake import FakeEmbedder
from emendrix_service.search.index import index_once
from emendrix_service.search.models import ChangeHit, ProvisionHit, ProvisionText, SearchAnswer
from emendrix_service.settings import ServiceSettings
from emendrix_service.web.security import CONTENT_SECURITY_POLICY
from tests.conftest import NOW, SITE_URL
from tests.search_store import configured, node, write_version

pytestmark = pytest.mark.anyio

CLIENT_HEADER = "X-Emendrix-Client-IP"


BINS_V1 = "The bins go out on Monday evening."


@pytest.fixture
async def ready(db: Db, settings: ServiceSettings, tmp_path: Path) -> Db:
    """The indexed fixture, `AR 2` given words at v1 so its modifications have a difference."""
    pointed = configured(settings, tmp_path)
    assert pointed.text_store is not None
    assert pointed.changelogs is not None and pointed.catalogue is not None
    v1 = (node("AR 2", None, "Bins", BINS_V1),)
    write_version(pointed.text_store, "toy", "house-rules", "v1", v1)
    await load(db, Record(pointed.changelogs, pointed.catalogue), clock=FixedClock(NOW))
    counts = await index_once(pointed, db, FixedClock(NOW), FakeEmbedder())
    assert (counts.status, counts.left) == ("complete", 0)
    return db


@pytest.fixture
async def search_app(
    settings: ServiceSettings, clock: FixedClock, ready: Db
) -> AsyncIterator[FastAPI]:
    """The search app over the indexed database, taking the client address from a header."""
    configured = settings.model_copy(update={"client_ip_header": CLIENT_HEADER})
    app = create_search_app(configured, clock=clock, embedder=FakeEmbedder(), db=ready)
    async with app.router.lifespan_context(app):
        yield app


@pytest.fixture
async def http(search_app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=search_app), base_url=SITE_URL) as client:
        yield client


def assert_api_headers(headers: Headers, *, cached: bool) -> None:
    assert headers["x-robots-tag"] == "noindex"
    assert headers["cache-control"] == ("public, max-age=300" if cached else "private, no-store")
    assert headers["content-security-policy"] == CONTENT_SECURITY_POLICY
    assert headers["x-content-type-options"] == "nosniff"
    assert "set-cookie" not in headers


async def test_svc_search_routes_provisions_answer_the_engine_model(http: AsyncClient) -> None:
    response = await http.get("/search/v1/provisions", params={"q": "eleven"})
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert_api_headers(response.headers, cached=True)
    answer = SearchAnswer[ProvisionHit].model_validate(response.json())
    assert (answer.results[0].act, answer.results[0].unit) == ("house-rules", "AR 1")
    assert (answer.kind, answer.mode, answer.disclaimer) == ("provisions", "hybrid", DISCLAIMER)


async def test_svc_search_routes_provisions_pass_act_date_limit_and_cursor(
    http: AsyncClient,
) -> None:
    first = await http.get(
        "/search/v1/provisions",
        params={
            "q": "quiet hours",
            "act": "toy/house-rules",
            "limit": "1",
            "in_force_on": "2026-02-01",
        },
    )
    assert first.status_code == 200
    page = SearchAnswer[ProvisionHit].model_validate(first.json())
    assert len(page.results) == 1
    assert {hit.version for hit in page.results} == {"v2"}
    assert {hit.act for hit in page.results} == {"house-rules"}
    assert page.next_cursor == "1"
    second = await http.get(
        "/search/v1/provisions",
        params={"q": "quiet hours", "act": "toy/house-rules", "limit": "1", "cursor": "1"},
    )
    assert second.status_code == 200


async def test_svc_search_routes_changes_answer_the_engine_model(http: AsyncClient) -> None:
    response = await http.get("/search/v1/changes", params={"q": "parcels hallway"})
    assert response.status_code == 200
    assert_api_headers(response.headers, cached=True)
    answer = SearchAnswer[ChangeHit].model_validate(response.json())
    assert answer.kind == "changes"
    assert answer.results[0].location == "AR 4"
    later = await http.get(
        "/search/v1/changes", params={"q": "parcels hallway", "since": "2999-01-01"}
    )
    assert SearchAnswer[ChangeHit].model_validate(later.json()).results == ()
    bins = await http.get("/search/v1/changes", params={"q": "bins evening", "limit": "25"})
    found = {(hit["version"], hit["location"]): hit for hit in bins.json()["results"]}
    assert found[("v2", "AR 2")]["redline"] == [
        {"kind": "same", "text": "The bins go out on"},
        {"kind": "deleted", "text": " Monday"},
        {"kind": "inserted", "text": " Tuesday"},
        {"kind": "same", "text": " evening."},
    ]
    assert found[("v2", "AR 2")]["heading_marks"] == [[0, 4]]
    assert SearchAnswer[ChangeHit].model_validate(bins.json()).results
    newest = await http.get(
        "/search/v1/changes", params={"q": "bins evening", "limit": "25", "order": "newest"}
    )
    assert newest.status_code == 200
    reordered = SearchAnswer[ChangeHit].model_validate(newest.json())
    assert reordered.matches == bins.json()["matches"]
    assert {hit.page_url for hit in reordered.results} == set(
        hit["page_url"] for hit in bins.json()["results"]
    )
    bins_unit = await http.get("/search/v1/provisions", params={"q": "bins evening"})
    dated = {(hit["act"], hit["unit"]): hit["change_dates"] for hit in bins_unit.json()["results"]}
    assert dated[("house-rules", "AR 2")] == ["2026-01-01", "2026-03-01"]


async def test_svc_search_routes_take_a_sector_and_answer_the_new_fields(
    http: AsyncClient,
) -> None:
    for path in ("provisions", "changes"):
        housing = await http.get(
            f"/search/v1/{path}", params={"q": "bins", "sector": "Housing", "limit": "25"}
        )
        assert housing.status_code == 200
        body = housing.json()
        assert body["matches"] == len(body["results"]) > 0
        assert all("marks" in hit for hit in body["results"])
        unknown = await http.get(f"/search/v1/{path}", params={"q": "bins", "sector": "x" * 64})
        assert unknown.status_code == 200
        assert (unknown.json()["results"], unknown.json()["matches"]) == ([], 0)
    provisions = await http.get("/search/v1/provisions", params={"q": "eleven"})
    hit, *_ = provisions.json()["results"]
    assert (hit["unit"], hit["disputed"]) == ("AR 1", False)
    assert [hit["excerpt"][start:end] for start, end in hit["marks"]] == ["eleven"]


async def test_svc_search_routes_answer_nothing_matched_and_each_changes_unit(
    http: AsyncClient,
) -> None:
    for path in ("provisions", "changes"):
        worded = (await http.get(f"/search/v1/{path}", params={"q": "bins"})).json()
        assert worded["nothing_matched"] is False
        nonsense = (await http.get(f"/search/v1/{path}", params={"q": "xqzvplm"})).json()
        assert nonsense["nothing_matched"] is True
        assert nonsense["results"]
        assert {hit["match"] for hit in nonsense["results"]} == {"similar"}
    changes = (await http.get("/search/v1/changes", params={"q": "parcels hallway"})).json()
    worded = [hit for hit in changes["results"] if hit["match"] != "similar"]
    assert worded and {(hit["location"], hit["unit"]) for hit in worded} == {("AR 4", "AR 4")}
    assert all(hit["unit"] for hit in changes["results"])


async def test_svc_search_routes_text_answers_one_provision(http: AsyncClient) -> None:
    response = await http.get(
        "/search/v1/text",
        params={"act": "toy/house-rules", "location": "Article 1", "max_chars": "11"},
    )
    assert response.status_code == 200
    assert_api_headers(response.headers, cached=True)
    found = ProvisionText.model_validate(response.json())
    assert (found.location, found.version, found.disclaimer) == ("AR 1", "v3", DISCLAIMER)
    assert found.page is not None
    assert found.page.text.startswith("Quiet hours")
    assert found.page.next_offset == 11


async def test_svc_search_routes_an_unknown_provision_is_an_answer_not_an_error(
    http: AsyncClient,
) -> None:
    response = await http.get("/search/v1/text", params={"act": "toy/none", "location": "AR 1"})
    assert response.status_code == 200
    assert ProvisionText.model_validate(response.json()).unavailable


async def test_svc_search_routes_the_page_is_not_there_yet_and_still_noindex(
    http: AsyncClient,
) -> None:
    for path in ("/search", "/search/v1/nothing", "/account/signin", "/openapi.json", "/docs"):
        response = await http.get(path)
        assert response.status_code == 404, path
        assert_api_headers(response.headers, cached=False)


@pytest.mark.parametrize(
    ("path", "params", "named"),
    [
        ("provisions", {}, "q"),
        ("provisions", {"q": "   "}, "q"),
        ("provisions", {"q": "x" * 201}, "q"),
        ("provisions", {"q": "bins", "limit": "0"}, "limit"),
        ("provisions", {"q": "bins", "limit": "26"}, "limit"),
        ("provisions", {"q": "bins", "limit": "ten"}, "limit"),
        ("provisions", {"q": "bins", "cursor": "-1"}, "cursor"),
        ("provisions", {"q": "bins", "cursor": "1" * 10}, "cursor"),
        ("provisions", {"q": "bins", "in_force_on": "2026-13-01"}, "in_force_on"),
        ("provisions", {"q": "bins", "in_force_on": "20260101"}, "in_force_on"),
        ("changes", {"q": "bins", "since": "yesterday"}, "since"),
        ("changes", {"q": "bins", "limit": "1.5"}, "limit"),
        ("changes", {"q": "bins", "order": "sideways"}, "order"),
        ("provisions", {"q": "bins", "sector": "x" * 65}, "sector"),
        ("changes", {"q": "bins", "sector": "x" * 65}, "sector"),
        ("text", {"location": "AR 1"}, "act"),
        ("text", {"act": "toy/house-rules"}, "location"),
        ("text", {"act": "toy/house-rules", "location": "AR 1", "max_chars": "0"}, "max_chars"),
        ("text", {"act": "toy/house-rules", "location": "AR 1", "max_chars": "50001"}, "max_chars"),
        ("text", {"act": "toy/house-rules", "location": "AR 1", "offset": "-3"}, "offset"),
        ("text", {"act": "toy/house-rules", "location": "AR 1", "at": "2026-02-30"}, "at"),
    ],
)
async def test_svc_search_routes_a_bad_parameter_is_a_422_with_the_disclaimer(
    http: AsyncClient, path: str, params: dict[str, str], named: str
) -> None:
    response = await http.get(f"/search/v1/{path}", params=params)
    assert response.status_code == 422
    assert_api_headers(response.headers, cached=False)
    body = response.json()
    assert set(body) == {"error", "disclaimer"}
    assert body["disclaimer"] == DISCLAIMER
    assert body["error"].startswith(named)
    assert "\n" not in body["error"]


async def test_svc_search_routes_the_61st_request_in_a_minute_is_429_until_it_ages_out(
    http: AsyncClient, clock: FixedClock
) -> None:
    """Refused requests count too, so the window is filled cheaply, without a search."""
    one = {CLIENT_HEADER: "203.0.113.1"}
    for _ in range(60):
        assert (await http.get("/search/v1/provisions", headers=one)).status_code == 422
    refused = await http.get("/search/v1/provisions", params={"q": "bins"}, headers=one)
    assert refused.status_code == 429
    assert refused.headers["retry-after"] == "60"
    assert_api_headers(refused.headers, cached=False)
    assert refused.json()["disclaimer"] == DISCLAIMER
    other = {CLIENT_HEADER: "203.0.113.2"}
    answered = await http.get("/search/v1/provisions", params={"q": "bins"}, headers=other)
    assert answered.status_code == 200
    clock.advance(timedelta(seconds=60))
    again = await http.get("/search/v1/provisions", params={"q": "bins"}, headers=one)
    assert again.status_code == 200


async def test_svc_search_routes_refuse_a_foreign_host_but_the_probes_answer(
    search_app: FastAPI,
) -> None:
    transport = ASGITransport(app=search_app)
    async with AsyncClient(transport=transport, base_url="https://elsewhere.example") as client:
        refused = await client.get("/search/v1/provisions", params={"q": "bins"})
        assert refused.status_code == 400
        assert refused.headers["x-robots-tag"] == "noindex"
        health = await client.get("/healthz")
        ready = await client.get("/readyz")
    assert (health.status_code, health.text) == (200, "ok")
    assert (ready.status_code, ready.text) == (200, "ok")


async def test_svc_search_routes_the_request_log_carries_no_address_and_no_query(
    http: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    await http.get(
        "/search/v1/provisions",
        params={"q": "stairwell bicycles"},
        headers={CLIENT_HEADER: "203.0.113.77"},
    )
    lines = [
        record.getMessage()
        for record in caplog.records
        if record.name.startswith("emendrix_service")
    ]
    assert "GET /search/v1/provisions 200" in lines
    assert not any("203.0.113.77" in line or "bicycles" in line for line in lines)
