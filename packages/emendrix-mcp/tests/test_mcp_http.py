"""The server over HTTP, driven in process through its ASGI app: no socket and no network.

Hosts are `example.org` names throughout, so nothing here can depend on the hosted instance's
address. Each request is a plain JSON-RPC POST with no `initialize` before it and no session
header, which is what stateless means to a client.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import httpx2
import pytest
from starlette.testclient import TestClient

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.app import create_app
from emendrix_mcp.clock import FixedClock
from emendrix_mcp.limits import CALLS_PER_MINUTE
from emendrix_mcp.search_client import USAGE_ROUTE, SearchClient
from emendrix_mcp.server import TOOLS
from emendrix_mcp.tools_text import get_change
from emendrix_record.record import Record

FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"
HOST = "mcp.example.org"
ACCEPT = {"accept": "application/json, text/event-stream"}


def _record() -> Record:
    return Record(FIXTURES / "changelogs", FIXTURES / "catalogue.json")


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    app = create_app(_record(), allowed_hosts=(HOST,))
    with TestClient(app, base_url=f"http://{HOST}") as served:
        yield served


def _call(
    client: TestClient, method: str, params: dict[str, Any] | None = None, **headers: str
) -> httpx2.Response:
    body: dict[str, Any] = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params is not None:
        body["params"] = params
    return client.post("/mcp", json=body, headers={**ACCEPT, **headers})


def test_tools_list_is_one_json_response_naming_the_sixteen_tools(client: TestClient) -> None:
    response = _call(client, "tools/list")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert "mcp-session-id" not in response.headers
    names = [tool["name"] for tool in response.json()["result"]["tools"]]
    assert names == list(TOOLS) and len(names) == 16


def test_get_change_over_http_returns_the_stored_change(client: TestClient) -> None:
    arguments = {"act": "house-rules", "version": "v3", "location": "AR 9"}
    response = _call(client, "tools/call", {"name": "get_change", "arguments": arguments})
    assert response.status_code == 200
    result = response.json()["result"]
    assert not result.get("isError")
    stored = get_change(_record(), "house-rules", "v3", "AR 9")
    assert result["structuredContent"] == json.loads(stored.model_dump_json())
    assert result["structuredContent"]["disclaimer"] == DISCLAIMER


def test_a_prompt_error_is_invalid_params_on_the_wire_not_an_internal_error(
    client: TestClient,
) -> None:
    unknown = _call(client, "prompts/get", {"name": "impact_memo", "arguments": {}})
    missing = _call(client, "prompts/get", {"name": "what_changed", "arguments": {}})
    for response, opening in (
        (unknown, "Unknown prompt 'impact_memo'; the prompts are what_changed,"),
        (missing, "Prompt 'what_changed' is missing the required argument citation;"),
    ):
        error = response.json()["error"]
        assert error["code"] == -32602 and error["message"].startswith(opening)
        assert "Internal server error" not in error["message"]
    assert missing.json()["error"]["data"]["missing"] == ["citation"]
    dated = {"citation": "MDR Article 10", "since": "next week"}
    undated = _call(client, "prompts/get", {"name": "what_changed", "arguments": dated})
    error = undated.json()["error"]
    assert error["code"] == -32602 and error["data"]["invalid"] == ["since"]


def test_two_requests_share_no_state(client: TestClient) -> None:
    first = _call(client, "tools/list")
    second = _call(client, "tools/call", {"name": "list_acts", "arguments": {}})
    assert first.status_code == second.status_code == 200
    assert "error" not in first.json() and "error" not in second.json()
    assert "mcp-session-id" not in first.headers and "mcp-session-id" not in second.headers


def test_a_host_not_configured_is_refused(client: TestClient) -> None:
    assert _call(client, "tools/list", host="evil.example").status_code == 421


@pytest.mark.parametrize("origin", ["http://localhost:1234", "null", "https://", "file://x"])
def test_an_origin_that_is_not_https_is_refused(client: TestClient, origin: str) -> None:
    assert _call(client, "tools/list", origin=origin).status_code == 403


@pytest.mark.parametrize("origin", [None, "https://claude.ai", "https://app.example.org:8443"])
def test_no_origin_or_an_https_one_is_answered(client: TestClient, origin: str | None) -> None:
    headers = {} if origin is None else {"origin": origin}
    response = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        headers={**ACCEPT, **headers},
    )
    assert response.status_code == 200


def test_only_post_is_answered_and_no_stream_is_opened(client: TestClient) -> None:
    response = client.get("/mcp", headers=ACCEPT)
    assert response.status_code == 405
    assert response.headers["allow"] == "POST"
    assert "/mcp/server-card" in response.text and "/llms.txt" in response.text
    assert response.text.isascii()


CORS = {
    "access-control-allow-origin": "*",
    "access-control-allow-methods": "GET",
    "access-control-allow-headers": "Content-Type, If-None-Match",
    "access-control-expose-headers": "ETag",
}


def test_the_server_card_is_served_with_its_validators(client: TestClient) -> None:
    response = client.get("/mcp/server-card")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/mcp-server-card+json"
    assert {key: response.headers[key] for key in CORS} == CORS
    assert response.headers["cache-control"] == "public, max-age=3600"
    assert response.headers["vary"] == "Host"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["etag"]
    card = response.json()
    assert card["remotes"][0]["url"] == f"https://{HOST}/mcp"


def test_a_matching_etag_gets_304_with_no_body(client: TestClient) -> None:
    etag = client.get("/mcp/server-card").headers["etag"]
    response = client.get("/mcp/server-card", headers={"if-none-match": etag})
    assert response.status_code == 304
    assert response.content == b""
    assert response.headers["etag"] == etag
    stale = client.get("/mcp/server-card", headers={"if-none-match": '"0"'})
    assert stale.status_code == 200


def test_head_on_the_card_answers_like_get(client: TestClient) -> None:
    response = client.head("/mcp/server-card")
    assert response.status_code == 200
    assert response.headers["etag"] == client.get("/mcp/server-card").headers["etag"]


def test_the_card_preflight_is_answered(client: TestClient) -> None:
    response = client.options("/mcp/server-card", headers={"origin": "https://app.example.org"})
    assert response.status_code == 204
    assert {key: response.headers[key] for key in CORS} == CORS


def test_the_card_answers_read_methods_only(client: TestClient) -> None:
    response = client.post("/mcp/server-card", json={})
    assert response.status_code == 405
    assert response.headers["allow"] == "GET, HEAD, OPTIONS"


def test_the_card_keeps_the_host_check(client: TestClient) -> None:
    assert client.get("/mcp/server-card", headers={"host": "evil.example"}).status_code == 421


def test_a_plain_http_origin_blocks_the_endpoint_but_not_the_card(client: TestClient) -> None:
    origin = "http://evil.example"
    assert client.get("/mcp/server-card", headers={"origin": origin}).status_code == 200
    assert _call(client, "tools/list", origin=origin).status_code == 403


def test_an_oversized_body_is_refused(client: TestClient) -> None:
    response = client.post(
        "/mcp", content=b" " * (65 * 1024), headers={**ACCEPT, "content-type": "application/json"}
    )
    assert response.status_code == 413


def test_the_probe_answers_ok_whatever_the_host(client: TestClient) -> None:
    response = client.get("/healthz", headers={"host": "10.0.0.7:8000"})
    assert response.status_code == 200
    assert response.text == "ok"


def test_the_probe_fails_when_the_record_cannot_be_read(tmp_path: Path) -> None:
    app = create_app(Record(tmp_path, None), allowed_hosts=(HOST,))
    with TestClient(app, base_url=f"http://{HOST}") as served:
        response = served.get("/healthz")
    assert response.status_code == 503
    assert "index.json" in response.text


CLIENT_HEADER = "X-Emendrix-Client-IP"
ADDRESS = "203.0.113.77"


class _Intake:
    """The search service's usage intake, in process: every body it is posted, kept."""

    def __init__(self) -> None:
        self.posted: list[dict[str, Any]] = []
        self.arrived = threading.Event()

    def __call__(self, request: httpx.Request) -> httpx.Response:
        assert request.method == "POST" and request.url.path == USAGE_ROUTE
        assert CLIENT_HEADER.lower() not in request.headers
        self.posted.append(json.loads(request.content))
        self.arrived.set()
        return httpx.Response(204)


def _metered(intake: _Intake, clock: FixedClock, *, count_usage: bool = True) -> TestClient:
    search = SearchClient("http://search.example.org", transport=httpx.MockTransport(intake))
    app = create_app(
        _record(),
        allowed_hosts=(HOST,),
        search=search,
        clock=clock,
        client_ip_header=CLIENT_HEADER,
        count_usage=count_usage,
    )
    return TestClient(app, base_url=f"http://{HOST}")


def _from(client: TestClient, address: str, request_id: int = 1) -> httpx2.Response:
    body = {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": "tools/call",
        "params": {"name": "list_acts", "arguments": {"query": "house"}},
    }
    return client.post("/mcp", json=body, headers={**ACCEPT, CLIENT_HEADER: address})


def test_the_121st_request_in_a_minute_is_a_429_json_rpc_error() -> None:
    clock = FixedClock(date(2026, 12, 4))
    with _metered(_Intake(), clock) as served:
        for n in range(CALLS_PER_MINUTE):
            assert _from(served, ADDRESS, n).status_code == 200
        refused = _from(served, ADDRESS, 999)
        assert _from(served, "198.51.100.1").status_code == 200
        clock.advance(60)
        assert _from(served, ADDRESS).status_code == 200
    assert refused.status_code == 429
    assert refused.headers["retry-after"] == "60"
    assert refused.headers["content-type"] == "application/json"
    body = refused.json()
    assert body["id"] == 999
    assert body["error"]["code"] == -32029
    assert body["error"]["data"] == {"retry_after": 60, "limit_per_minute": 120}


def test_after_a_minute_one_request_posts_the_counts_once_and_no_address() -> None:
    clock, intake = FixedClock(date(2026, 12, 4)), _Intake()
    with _metered(intake, clock) as served:
        initialize = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "Claude AI", "version": "1.0"},
            },
        }
        assert served.post("/mcp", json=initialize, headers=ACCEPT).status_code == 200
        assert _from(served, ADDRESS).status_code == 200
        assert not intake.posted
        clock.advance(60)
        assert _from(served, ADDRESS).status_code == 200
        assert intake.arrived.wait(5)
        assert _from(served, ADDRESS).status_code == 200
    assert len(intake.posted) == 1
    rows = {(r["kind"], r["name"], r["outcome"], r["count"]) for r in intake.posted[0]["rows"]}
    assert rows == {("client", "claudeai", "answered", 1), ("tool", "list_acts", "answered", 2)}
    assert {r["day"] for r in intake.posted[0]["rows"]} == {"2026-12-04"}
    sent = json.dumps(intake.posted)
    assert ADDRESS not in sent and "testclient" not in sent and "house" not in sent


def test_counting_switched_off_posts_nothing() -> None:
    clock, intake = FixedClock(date(2026, 12, 4)), _Intake()
    with _metered(intake, clock, count_usage=False) as served:
        clock.advance(60)
        assert _from(served, ADDRESS).status_code == 200
        clock.advance(60)
        assert _from(served, ADDRESS).status_code == 200
    assert intake.posted == []
