"""The request budget: a sliding window per client address, the refusal an MCP client reads, and
what a burst past it leaves in the usage counts.

Time is a `FixedClock` moved by hand, so nothing here sleeps.
"""

from __future__ import annotations

import json
import threading
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pytest
from starlette.testclient import TestClient
from starlette.types import Scope

from emendrix_mcp.app import create_app
from emendrix_mcp.clock import FixedClock
from emendrix_mcp.limits import (
    CALLS_PER_MINUTE,
    RATE_LIMITED,
    WINDOW_SECONDS,
    SlidingWindow,
    client_address,
    refusal_body,
    request_id,
)
from emendrix_mcp.search_client import USAGE_ROUTE, SearchClient
from emendrix_record.record import Record

HEADER = "X-Emendrix-Client-IP"


def _window() -> tuple[SlidingWindow, FixedClock]:
    clock = FixedClock(date(2026, 12, 4))
    return SlidingWindow(CALLS_PER_MINUTE, WINDOW_SECONDS, clock), clock


def test_the_budget_is_120_a_minute() -> None:
    assert (CALLS_PER_MINUTE, WINDOW_SECONDS, RATE_LIMITED) == (120, 60.0, -32029)


def test_120_calls_pass_and_the_121st_is_refused() -> None:
    window, clock = _window()
    for _ in range(120):
        assert window.hit("198.51.100.1")
        clock.advance(0.1)
    assert not window.hit("198.51.100.1")


def test_the_window_slides() -> None:
    window, clock = _window()
    for _ in range(120):
        window.hit("198.51.100.1")
    assert not window.hit("198.51.100.1")
    clock.advance(60)
    assert window.hit("198.51.100.1")


def test_a_refused_hit_is_not_counted() -> None:
    window, clock = _window()
    for _ in range(120):
        window.hit("198.51.100.1")
    clock.advance(30)
    for _ in range(50):
        assert not window.hit("198.51.100.1")
    clock.advance(30)
    assert window.hit("198.51.100.1")


def test_retry_after_is_between_1_and_60_seconds() -> None:
    window, clock = _window()
    assert window.retry_after("198.51.100.1") == 1
    for _ in range(120):
        window.hit("198.51.100.1")
    assert window.retry_after("198.51.100.1") == 60
    clock.advance(59.5)
    assert window.retry_after("198.51.100.1") == 1
    clock.advance(20)
    assert 1 <= window.retry_after("198.51.100.1") <= 60


def test_two_addresses_have_separate_windows() -> None:
    window, _ = _window()
    for _ in range(120):
        window.hit("198.51.100.1")
    assert not window.hit("198.51.100.1")
    assert window.hit("198.51.100.2")


def _scope(headers: dict[str, str], peer: tuple[str, int] | None = ("10.0.0.9", 5555)) -> Scope:
    return {
        "type": "http",
        "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
        "client": peer,
    }


def test_the_header_is_honoured_only_when_configured() -> None:
    scope = _scope({HEADER: "203.0.113.5, 10.0.0.1"})
    assert client_address(scope, HEADER) == "203.0.113.5"
    assert client_address(scope, None) == "10.0.0.9"


def test_a_configured_header_not_sent_falls_back_to_the_peer() -> None:
    assert client_address(_scope({}), HEADER) == "10.0.0.9"
    assert client_address(_scope({HEADER: " "}), HEADER) == "10.0.0.9"
    assert client_address(_scope({}, peer=None), HEADER) == "unknown"


@pytest.mark.parametrize("sent_id", [7, "call-7", None])
def test_the_refusal_is_the_json_rpc_error(sent_id: object) -> None:
    expected = (
        '{"jsonrpc":"2.0","id":'
        + json.dumps(sent_id)
        + ',"error":{"code":-32029,"message":"rate limited: at most 120 requests a minute from '
        'one address; retry after 42 s","data":{"retry_after":42,"limit_per_minute":120}}}'
    )
    assert refusal_body(sent_id, 42).decode() == expected


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        (b'{"jsonrpc":"2.0","id":7,"method":"tools/list"}', 7),
        (b'{"jsonrpc":"2.0","id":"a","method":"tools/list"}', "a"),
        (b'[{"jsonrpc":"2.0","id":7,"method":"tools/list"}]', None),
        (b'{"jsonrpc":"2.0","id":true}', None),
        (b"{not json", None),
    ],
)
def test_the_refusal_echoes_the_id_of_one_readable_message(body: bytes, expected: object) -> None:
    assert request_id(body) == expected


FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"
HOST = "mcp.example.org"
ACCEPT = {"accept": "application/json, text/event-stream"}


def test_a_burst_of_125_pings_leaves_five_limited_request_rows() -> None:
    posted: list[dict[str, Any]] = []
    arrived = threading.Event()

    def intake(request: httpx.Request) -> httpx.Response:
        assert request.url.path == USAGE_ROUTE
        posted.append(json.loads(request.content))
        arrived.set()
        return httpx.Response(204)

    clock = FixedClock(date(2026, 12, 4))
    app = create_app(
        Record(FIXTURES / "changelogs", FIXTURES / "catalogue.json"),
        allowed_hosts=(HOST,),
        search=SearchClient("http://search.example.org", transport=httpx.MockTransport(intake)),
        clock=clock,
    )
    with TestClient(app, base_url=f"http://{HOST}") as served:
        statuses = [
            served.post(
                "/mcp", json={"jsonrpc": "2.0", "id": n, "method": "ping"}, headers=ACCEPT
            ).status_code
            for n in range(125)
        ]
        clock.advance(60)
        pong = served.post(
            "/mcp", json={"jsonrpc": "2.0", "id": 0, "method": "ping"}, headers=ACCEPT
        )
        assert arrived.wait(5)
    assert statuses == [200] * 120 + [429] * 5
    assert pong.status_code == 200
    assert posted == [
        {
            "rows": [
                {
                    "day": "2026-12-04",
                    "surface": "mcp",
                    "kind": "request",
                    "name": "ping",
                    "outcome": "limited",
                    "count": 5,
                }
            ]
        }
    ]
