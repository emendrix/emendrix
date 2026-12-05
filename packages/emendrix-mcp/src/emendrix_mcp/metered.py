"""The request budget and the usage counts, in front of the SDK's app.

A request is held to the budget in `limits.py` and counted in `usage.py`: the body is read once,
replayed to the SDK, and its answer passed on unchanged while a copy is read for the count.
Counting never fails a request.

The counts are handed to the search service by one task, started when the ASGI lifespan reports
its startup: every `FLUSH_SECONDS` on a timer, and once more when the lifespan shuts down, before
the shutdown is reported, so a clean stop posts what was counted since the last hand-over and a
crash loses at most one interval. Only that task posts, so hand-overs never overlap. A server
that runs no lifespan posts nothing; uvicorn runs it by default.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Callable
from typing import Final

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from emendrix_mcp.clock import Clock
from emendrix_mcp.limits import (
    CALLS_PER_MINUTE,
    WINDOW_SECONDS,
    SlidingWindow,
    client_address,
    request_id,
    send_refusal,
)
from emendrix_mcp.search_client import SearchClient
from emendrix_mcp.usage import Call, Tally, flush, observe_request

__all__ = ["FLUSH_SECONDS", "MAX_BODY", "Metered"]

FLUSH_SECONDS: Final = 60.0
"""Seconds between two hand-overs of the counts to the search service."""

MAX_BODY: Final = 64 * 1024
"""Bytes a request body may hold. A tool call names an act, a version and a location."""

_SHUTDOWN: Final = ("lifespan.shutdown.complete", "lifespan.shutdown.failed")

_log = logging.getLogger(__name__)


async def _buffered(receive: Receive) -> tuple[bytes, bool]:
    """The request body up to one byte past `MAX_BODY`, and whether it was read to its end."""
    body = b""
    while len(body) <= MAX_BODY:
        message = await receive()
        if message["type"] != "http.request":
            return body, True
        body += message.get("body", b"")
        if not message.get("more_body", False):
            return body, True
    return body, False


def _replay(body: bytes, complete: bool, receive: Receive) -> Receive:
    """A `receive` handing over `body` once, then the rest of the original stream."""
    pending = [{"type": "http.request", "body": body, "more_body": not complete}]

    async def replayed() -> Message:
        return pending.pop() if pending else await receive()

    return replayed


class Metered:
    """The request budget per client address, then the SDK's app, with each answer counted."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        clock: Clock,
        client_ip_header: str | None,
        search: SearchClient | None,
        count_usage: bool,
        flush_seconds: float = FLUSH_SECONDS,
    ) -> None:
        self._app = app
        self._header = client_ip_header
        self._window = SlidingWindow(CALLS_PER_MINUTE, WINDOW_SECONDS, clock)
        self._tally = Tally(clock)
        self._search = search if count_usage else None
        self._flush_seconds = flush_seconds

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            await self._lifespan(scope, receive, send)
            return
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        body, complete = await _buffered(receive)
        calls = self._observe(body)
        key = client_address(scope, self._header)
        if not self._window.hit(key):
            self._count(lambda: self._tally.limited(calls))
            await send_refusal(send, request_id(body), self._window.retry_after(key))
        elif any(call.kind != "request" for call in calls):
            await self._answer_counted(scope, _replay(body, complete, receive), send, calls)
        else:
            await self._app(scope, _replay(body, complete, receive), send)

    async def _lifespan(self, scope: Scope, receive: Receive, send: Send) -> None:
        """The SDK's lifespan, with the hand-over task started once it has started and stopped,
        after its last hand-over, before its shutdown is reported."""
        search = self._search
        if search is None:
            await self._app(scope, receive, send)
            return
        stop = asyncio.Event()
        task: asyncio.Task[None] | None = None

        async def sent(message: Message) -> None:
            nonlocal task
            if message["type"] == "lifespan.startup.complete":
                task = asyncio.create_task(self._hand_over(search, stop))
            elif message["type"] in _SHUTDOWN and task is not None:
                stop.set()
                await task
            await send(message)

        await self._app(scope, receive, sent)

    async def _hand_over(self, search: SearchClient, stop: asyncio.Event) -> None:
        """A hand-over every `flush_seconds` until `stop` is set, then one more, made after
        `stop` was seen so it holds everything counted before the shutdown."""
        while not stop.is_set():
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), self._flush_seconds)
            if not stop.is_set():
                await self._flush(search)
        await self._flush(search)

    async def _answer_counted(
        self, scope: Scope, receive: Receive, send: Send, calls: list[Call]
    ) -> None:
        answer: list[bytes] = []

        async def copied(message: Message) -> None:
            if message["type"] == "http.response.body":
                answer.append(message.get("body", b""))
            await send(message)

        await self._app(scope, receive, copied)
        self._count(lambda: self._tally.observe_response(calls, b"".join(answer)))

    def _observe(self, body: bytes) -> list[Call]:
        if self._search is None:
            return []
        try:
            return observe_request(body)
        except Exception as error:  # counting must never fail a request
            _log.warning("usage counting failed: %s", type(error).__name__)
            return []

    def _count(self, step: Callable[[], None]) -> None:
        if self._search is None:
            return
        try:
            step()
        except Exception as error:  # counting must never fail a request
            _log.warning("usage counting failed: %s", type(error).__name__)

    async def _flush(self, search: SearchClient) -> None:
        try:
            await flush(self._tally, search)
        except Exception as error:  # a task's exception would otherwise go unread
            _log.warning("usage flush failed: %s", type(error).__name__)
