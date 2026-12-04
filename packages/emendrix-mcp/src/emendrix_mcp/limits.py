"""The request budget: at most `CALLS_PER_MINUTE` requests a minute from one client address.

The window is in memory and measured on the injected monotonic clock, so a restart forgets it,
which is acceptable for a limit whose only job is to slow a flood. An address is held only as a
window's key: it is never logged, counted or written. A refusal is HTTP 429 with `Retry-After`
and a JSON-RPC error in the body, so an MCP client reads the wait in the protocol it speaks.
"""

from __future__ import annotations

import json
import math
from collections import deque
from typing import Final

from starlette.datastructures import Headers
from starlette.types import Scope, Send

from emendrix_mcp.clock import Clock

__all__ = [
    "CALLS_PER_MINUTE",
    "RATE_LIMITED",
    "SWEEP_AT",
    "UNKNOWN_CLIENT",
    "WINDOW_SECONDS",
    "SlidingWindow",
    "client_address",
    "refusal_body",
    "request_id",
    "send_refusal",
]

CALLS_PER_MINUTE: Final = 120
"""Above an agent's normal burst of calls, and far below what a flood sends."""

WINDOW_SECONDS: Final = 60.0

RATE_LIMITED: Final = -32029
"""The JSON-RPC error code of a refusal, in the range the specification leaves to servers."""

SWEEP_AT: Final = 10_000
"""Keys held before stale ones are dropped, so a scan from many addresses cannot grow memory."""

UNKNOWN_CLIENT: Final = "unknown"


class SlidingWindow:
    """At most `limit` hits per key in any `window_seconds`, on `clock.monotonic()`."""

    def __init__(self, limit: int, window_seconds: float, clock: Clock) -> None:
        self.limit = limit
        self.window = window_seconds
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}

    def _recent(self, key: str, now: float) -> deque[float]:
        hits = self._hits.setdefault(key, deque())
        while hits and hits[0] <= now - self.window:
            hits.popleft()
        return hits

    def hit(self, key: str) -> bool:
        """Count one hit for `key` and say whether it is within the limit.

        A refused hit is not counted, so a client that keeps trying is let in again as soon as
        its earlier hits age out.
        """
        now = self._clock.monotonic()
        if len(self._hits) >= SWEEP_AT:
            for stale in [k for k in self._hits if not self._recent(k, now)]:
                del self._hits[stale]
        hits = self._recent(key, now)
        if len(hits) >= self.limit:
            return False
        hits.append(now)
        return True

    def retry_after(self, key: str) -> int:
        """Whole seconds until `key`'s oldest hit ages out, at least 1."""
        now = self._clock.monotonic()
        hits = self._recent(key, now)
        if not hits:
            return 1
        return max(1, math.ceil(hits[0] + self.window - now))


def client_address(scope: Scope, header: str | None) -> str:
    """The first value of `header` when one is configured and sent, else the peer's address."""
    if header:
        stated = Headers(scope=scope).get(header, "").split(",")[0].strip()
        if stated:
            return stated
    peer = scope.get("client")
    return str(peer[0]) if peer else UNKNOWN_CLIENT


def request_id(body: bytes) -> str | int | None:
    """The `id` of the one JSON-RPC message in `body`; None for a batch or an unreadable body."""
    try:
        message = json.loads(body)
    except ValueError:
        return None
    found = message.get("id") if isinstance(message, dict) else None
    return found if isinstance(found, str | int) and not isinstance(found, bool) else None


def refusal_body(request_id: object, retry_after: int) -> bytes:
    """The JSON-RPC error a refused request is answered with, echoing its `id`."""
    error = {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {
            "code": RATE_LIMITED,
            "message": f"rate limited: at most {CALLS_PER_MINUTE} requests a minute from one "
            f"address; retry after {retry_after} s",
            "data": {"retry_after": retry_after, "limit_per_minute": CALLS_PER_MINUTE},
        },
    }
    return json.dumps(error, separators=(",", ":")).encode()


async def send_refusal(send: Send, request_id: object, retry_after: int) -> None:
    """Answer 429 with `Retry-After` and the JSON-RPC error."""
    body = refusal_body(request_id, retry_after)
    await send(
        {
            "type": "http.response.start",
            "status": 429,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
                (b"retry-after", str(retry_after).encode()),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})
