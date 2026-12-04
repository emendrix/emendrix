"""The server over HTTP: MCP at `/mcp`, stateless, one JSON response per request, and a probe.

This is the one module that imports the ASGI server and listens. Every request is answered on
its own, with no session and no stream held open, so any replica can answer any request and a
proxy in front needs no affinity.

The endpoint is keyless and read-only over public data, so a cross-origin page has nothing to
act on; the Host and Origin check exists to refuse DNS-rebinding shapes. A request must name one
of the configured hosts, and may carry no `Origin` or an `https` one: a plain `http` origin and
the opaque `null` are refused. The SDK's own check matches origins only exactly or by port
wildcard and cannot say "any `https` origin", so it is switched off and this one sits in front.
`GET /healthz` is left outside it, because a probe reaches the pod by its own address. The
server card at `/mcp/server-card` keeps the Host check and drops the Origin one: it is public
metadata a browser client reads cross-origin.

A request that passes that check is then held to the request budget in `limits.py` and counted
in `usage.py`: the body is read once, replayed to the SDK, and its answer passed on unchanged
while a copy is read for the count. Counting never fails a request, and the counts are handed to
the search service every `FLUSH_SECONDS`, from a task the request does not wait for.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Final
from urllib.parse import urlsplit

import uvicorn
from mcp.server.transport_security import TransportSecuritySettings
from starlette.datastructures import Headers
from starlette.responses import PlainTextResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from emendrix_mcp.card import CARD_PATH, card_response
from emendrix_mcp.clock import Clock, SystemClock
from emendrix_mcp.limits import (
    CALLS_PER_MINUTE,
    WINDOW_SECONDS,
    SlidingWindow,
    client_address,
    request_id,
    send_refusal,
)
from emendrix_mcp.search_client import SearchClient
from emendrix_mcp.server import build_server
from emendrix_mcp.settings import MCP_PATH, Settings
from emendrix_mcp.usage import Call, Tally, flush, observe_request
from emendrix_record.reads import Unavailable
from emendrix_record.record import Record

__all__ = [
    "FLUSH_SECONDS",
    "HEALTH_PATH",
    "MAX_BODY",
    "POST_ONLY",
    "create_app",
    "health",
    "refusal",
    "serve",
]

HEALTH_PATH: Final = "/healthz"

FLUSH_SECONDS: Final = 60.0
"""Seconds of the monotonic clock between two hand-overs of the counts to the search service."""

_log = logging.getLogger(__name__)

POST_ONLY: Final = (
    "This endpoint speaks MCP over streamable HTTP and answers POST only, one JSON response per "
    "request, with no stream held open. Its server card is at "
    f"{CARD_PATH} and a guide for models is at /llms.txt."
)
"""The body of the refusal of any other method: a pointer for an agent probing by hand."""

MAX_BODY: Final = 64 * 1024
"""Bytes a request body may hold. A tool call names an act, a version and a location."""


def _secure(origin: str) -> bool:
    try:
        parts = urlsplit(origin)
        return parts.scheme == "https" and bool(parts.hostname)
    except ValueError:
        return False


def _misdirected(headers: Mapping[str, str], allowed_hosts: frozenset[str]) -> Response | None:
    if headers.get("host", "").lower() not in allowed_hosts:
        return PlainTextResponse("This server does not answer for that Host.", status_code=421)
    return None


def refusal(
    headers: Mapping[str, str], method: str, allowed_hosts: frozenset[str]
) -> Response | None:
    """Why a request to the endpoint is refused, or None when it may be answered."""
    if (misdirected := _misdirected(headers, allowed_hosts)) is not None:
        return misdirected
    origin = headers.get("origin")
    if origin is not None and not _secure(origin):
        return PlainTextResponse("Only an https Origin, or none, is accepted.", status_code=403)
    if method != "POST":
        return PlainTextResponse(
            POST_ONLY,
            status_code=405,
            headers={"Allow": "POST"},
        )
    return None


def health(record: Record) -> Response:
    """`ok` when the root index can be read now, else why not, so a probe sees a broken mount."""
    root = record.root()
    if isinstance(root, Unavailable):
        return PlainTextResponse(root.reason, status_code=503)
    return PlainTextResponse("ok")


class _Front:
    """The probe, the server card, then the Host, Origin and method check, then the SDK's app."""

    def __init__(self, app: ASGIApp, record: Record, allowed_hosts: frozenset[str]) -> None:
        self._app = app
        self._record = record
        self._allowed_hosts = allowed_hosts

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            answer: Response | None
            if scope["path"] == HEALTH_PATH and scope["method"] in ("GET", "HEAD"):
                answer = health(self._record)
            elif scope["path"] == CARD_PATH:
                headers = Headers(scope=scope)
                answer = _misdirected(headers, self._allowed_hosts)
                if answer is None:
                    answer = card_response(scope["method"], headers)
            else:
                answer = refusal(Headers(scope=scope), scope["method"], self._allowed_hosts)
            if answer is not None:
                await answer(scope, receive, send)
                return
        await self._app(scope, receive, send)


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


class _Metered:
    """The request budget per client address, then the SDK's app, with each answer counted."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        clock: Clock,
        client_ip_header: str | None,
        search: SearchClient | None,
        count_usage: bool,
    ) -> None:
        self._app = app
        self._clock = clock
        self._header = client_ip_header
        self._window = SlidingWindow(CALLS_PER_MINUTE, WINDOW_SECONDS, clock)
        self._tally = Tally(clock)
        self._search = search if count_usage else None
        self._flushed_at = clock.monotonic()
        self._flushing: asyncio.Task[None] | None = None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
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
        self._maybe_flush()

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

    def _maybe_flush(self) -> None:
        if self._search is None or (self._flushing is not None and not self._flushing.done()):
            return
        now = self._clock.monotonic()
        if now - self._flushed_at < FLUSH_SECONDS:
            return
        self._flushed_at = now
        self._flushing = asyncio.create_task(self._flush(self._search))

    async def _flush(self, search: SearchClient) -> None:
        try:
            await flush(self._tally, search)
        except Exception as error:  # a task's exception would otherwise go unread
            _log.warning("usage flush failed: %s", type(error).__name__)


def create_app(
    record: Record,
    *,
    allowed_hosts: tuple[str, ...],
    search: SearchClient | None = None,
    twins: Path | None = None,
    clock: Clock | None = None,
    client_ip_header: str | None = None,
    count_usage: bool = True,
) -> ASGIApp:
    """The ASGI app serving `record` at `/mcp` to requests naming one of `allowed_hosts`.

    Requests are limited per client address, read from `client_ip_header` when it is set, and
    counted; the counts reach `search` when there is one and `count_usage` is on.
    """
    inner = build_server(record, search=search, twins=twins).streamable_http_app(
        streamable_http_path=MCP_PATH,
        json_response=True,
        stateless_http=True,
        max_request_body_size=MAX_BODY,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    metered = _Metered(
        inner,
        clock=SystemClock() if clock is None else clock,
        client_ip_header=client_ip_header,
        search=search,
        count_usage=count_usage,
    )
    return _Front(metered, record, frozenset(host.lower() for host in allowed_hosts))


def serve(settings: Settings) -> None:
    """Listen on the configured address until the process is stopped."""
    record = Record(settings.changelogs, settings.catalogue)
    search = None if settings.search_url is None else SearchClient(settings.search_url)
    app = create_app(
        record,
        allowed_hosts=settings.allowed_hosts,
        search=search,
        twins=settings.changelogs,
        clock=SystemClock(),
        client_ip_header=settings.client_ip_header,
        count_usage=settings.count_usage,
    )
    uvicorn.run(app, host=settings.bind, port=settings.port, server_header=False)
