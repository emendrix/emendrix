"""The usage counts reach the search service on a timer and at shutdown, with no traffic needed.

The app runs under the test client, which runs its ASGI lifespan, over the record package's
fixture, so every post seen here comes from the timer or from the shutdown.
"""

from __future__ import annotations

import json
import threading
from datetime import date
from pathlib import Path
from typing import Any

import httpx
from starlette.testclient import TestClient

from emendrix_mcp.app import create_app
from emendrix_mcp.clock import FixedClock
from emendrix_mcp.search_client import SearchClient
from emendrix_record.record import Record

DAY = date(2026, 12, 4)

FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"
HOST = "mcp.example.org"
ACCEPT = {"accept": "application/json, text/event-stream"}
LIST_ACTS = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "tools/call",
    "params": {"name": "list_acts", "arguments": {}},
}


def _served(
    posted: list[dict[str, Any]], seconds: float, arrived: threading.Event | None = None
) -> TestClient:
    """The app over the fixture record, its counts posted to an intake that records them and
    sets `arrived`, if given, on each post."""

    def intake(request: httpx.Request) -> httpx.Response:
        posted.append(json.loads(request.content))
        if arrived is not None:
            arrived.set()
        return httpx.Response(204)

    app = create_app(
        Record(FIXTURES / "changelogs", FIXTURES / "catalogue.json"),
        allowed_hosts=(HOST,),
        search=SearchClient("http://search.example.org", transport=httpx.MockTransport(intake)),
        clock=FixedClock(DAY),
        flush_seconds=seconds,
    )
    return TestClient(app, base_url=f"http://{HOST}")


def _rows(posted: list[dict[str, Any]]) -> list[tuple[str, str, str, int]]:
    return [
        (row["kind"], row["name"], row["outcome"], row["count"])
        for batch in posted
        for row in batch["rows"]
    ]


def test_counts_held_in_memory_are_posted_at_shutdown() -> None:
    posted: list[dict[str, Any]] = []
    with _served(posted, seconds=3600) as served:
        assert served.post("/mcp", json=LIST_ACTS, headers=ACCEPT).status_code == 200
        assert posted == []
    assert _rows(posted) == [("tool", "list_acts", "answered", 1)]


def test_the_counts_are_posted_on_a_timer_with_no_traffic() -> None:
    posted: list[dict[str, Any]] = []
    arrived = threading.Event()
    with _served(posted, seconds=0.05, arrived=arrived) as served:
        assert served.post("/mcp", json=LIST_ACTS, headers=ACCEPT).status_code == 200
        assert arrived.wait(5)
        assert _rows(posted) == [("tool", "list_acts", "answered", 1)]
    assert _rows(posted) == [("tool", "list_acts", "answered", 1)]


def test_nothing_is_posted_at_shutdown_when_nothing_was_counted() -> None:
    posted: list[dict[str, Any]] = []
    with _served(posted, seconds=3600):
        pass
    assert posted == []
