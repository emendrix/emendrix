"""What the server answered, counted per UTC day, and nothing about who asked.

A count is keyed by day, kind, name and outcome. The kind is `tool`, named by the tool called
(a name the server does not register counts as `other`), `client`, named by the
`clientInfo.name` an `initialize` request sends, normalised, or `request`, a message refused by
the request budget that was not a tool call, named by its method from `REQUEST_METHODS` (`/`
written `.`) else `other`; a `request` is counted only when refused. The outcome is `answered`,
`empty` (a result that holds nothing, or says what it could not read), `error` (a JSON-RPC error
or a result marked `isError`) or `limited` (refused by the request budget). No address, argument,
query text, user agent, request id or session id is read into a count, and no time finer than a
day.

The counts are held in memory and handed to the search service's intake by `flush`, every minute
by a timer and once at a clean shutdown (`metered.py`); a flush that fails keeps them for the
next one, and a crash loses at most the last minute's counts.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from emendrix_mcp.clock import Clock
from emendrix_mcp.search_client import SearchClient
from emendrix_mcp.server import TOOLS
from emendrix_record.reads import Unavailable

__all__ = [
    "MAX_COUNT",
    "MAX_KEYS",
    "MAX_ROWS",
    "OTHER",
    "REQUEST_METHODS",
    "Call",
    "Tally",
    "UsageRow",
    "client_name",
    "flush",
    "observe_request",
    "request_name",
]

Kind = Literal["tool", "client", "request"]
Outcome = Literal["answered", "empty", "error", "limited"]

OTHER: Final = "other"
REQUEST_METHODS: Final = (
    "initialize",
    "ping",
    "tools/list",
    "resources/list",
    "resources/read",
    "prompts/list",
    "prompts/get",
)
"""The methods a refused `request` row is named by; any other method counts as `other`."""

MAX_KEYS: Final = 10_000
"""Distinct counts held between flushes; past it a new name is counted as `other`."""

MAX_ROWS: Final = 500
"""Rows the intake takes in one request."""

MAX_COUNT: Final = 100_000
"""The largest count the intake takes in one row; a larger one is sent as several."""

_NAME_LENGTH: Final = 40
_NOT_IN_A_NAME: Final = re.compile(r"[^a-z0-9._-]")
_NOT_CONTENT: Final = frozenset({"disclaimer", "unavailable"})


class UsageRow(BaseModel):
    """Requests of one kind, name and outcome answered on one UTC day, as the intake takes them."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    day: date
    surface: Literal["mcp"] = "mcp"
    kind: Kind
    name: str = Field(pattern=r"^[a-z0-9._-]{1,40}$")
    outcome: Outcome
    count: int = Field(ge=1, le=MAX_COUNT)


@dataclass(frozen=True)
class Call:
    """One message in a body that is counted: its JSON-RPC `id` (none for a notification), kind
    and counted name."""

    id: str | int | None
    kind: Kind
    name: str


def client_name(raw: object) -> str:
    """`clientInfo.name` casefolded, keeping only `[a-z0-9._-]`; `other` if that leaves none or
    more than 40 characters."""
    if not isinstance(raw, str):
        return OTHER
    kept = _NOT_IN_A_NAME.sub("", raw.casefold())
    return kept if 0 < len(kept) <= _NAME_LENGTH else OTHER


def request_name(method: str) -> str:
    """`method` with `/` written `.` when it is one of `REQUEST_METHODS`, else `other`."""
    return method.replace("/", ".") if method in REQUEST_METHODS else OTHER


def _tool_name(raw: object) -> str:
    return raw if isinstance(raw, str) and raw in TOOLS else OTHER


def _call(message: object) -> Call | None:
    if not isinstance(message, dict):
        return None
    method = message.get("method")
    if not isinstance(method, str):
        return None
    request_id = message.get("id")
    if isinstance(request_id, bool) or not isinstance(request_id, str | int | None):
        return None
    params = message.get("params")
    params = params if isinstance(params, dict) else {}
    if request_id is not None and method == "tools/call":
        return Call(request_id, "tool", _tool_name(params.get("name")))
    if request_id is not None and method == "initialize":
        info = params.get("clientInfo")
        return Call(
            request_id, "client", client_name(info.get("name") if isinstance(info, dict) else None)
        )
    return Call(request_id, "request", request_name(method))


def _messages(body: bytes) -> list[object]:
    try:
        parsed = json.loads(body)
    except ValueError:
        return []
    return parsed if isinstance(parsed, list) else [parsed]


def observe_request(body: bytes) -> list[Call]:
    """The counted calls in one request body, a message or a batch; none if it is unreadable,
    which the SDK answers itself."""
    return [call for message in _messages(body) if (call := _call(message)) is not None]


def _empty(content: dict[str, object]) -> bool:
    if content.get("unavailable"):
        return True
    held = [
        value
        for key, value in content.items()
        if key not in _NOT_CONTENT and isinstance(value, list | dict)
    ]
    return bool(held) and not any(held)


def _outcome(response: dict[str, object]) -> Outcome:
    if "error" in response:
        return "error"
    result = response.get("result")
    if not isinstance(result, dict):
        return "answered"
    if result.get("isError") is True:
        return "error"
    content = result.get("structuredContent")
    return "empty" if isinstance(content, dict) and _empty(content) else "answered"


class Tally:
    """The counts since the last flush, each on the day `clock` stood on when it was made."""

    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self._counts: dict[tuple[date, Kind, str, Outcome], int] = {}

    def _add(self, day: date, kind: Kind, name: str, outcome: Outcome, count: int = 1) -> None:
        key = (day, kind, name, outcome)
        if key not in self._counts and len(self._counts) >= MAX_KEYS:
            key = (day, kind, OTHER, outcome)
        self._counts[key] = self._counts.get(key, 0) + count

    def limited(self, calls: Iterable[Call]) -> None:
        """Count each call in a refused request as `limited`: a tool call by its tool, anything
        else as a `request` by its method. A refused `initialize` opened no session, so it is a
        `request` and never a `client`."""
        day = self._clock.today()
        for call in calls:
            if call.kind == "tool":
                self._add(day, "tool", call.name, "limited")
            elif call.kind == "client":
                self._add(day, "request", request_name("initialize"), "limited")
            else:
                self._add(day, "request", call.name, "limited")

    def observe_response(self, calls: Sequence[Call], body: bytes) -> None:
        """Count each call by the response with its `id`; a call with none is not counted,
        unless the body is an error answering no `id`, which failed them all. An answered
        `request` is not counted."""
        if not calls:
            return
        answers: dict[str | int, dict[str, object]] = {}
        failed_all = False
        for message in _messages(body):
            if not isinstance(message, dict):
                continue
            answered_id = message.get("id")
            if isinstance(answered_id, str | int) and not isinstance(answered_id, bool):
                answers[answered_id] = message
            elif answered_id is None and "error" in message:
                failed_all = True
        day = self._clock.today()
        for call in calls:
            if call.kind == "request" or call.id is None:
                continue
            response = answers.get(call.id)
            if response is None:
                if failed_all and call.kind == "tool":
                    self._add(day, "tool", call.name, "error")
                continue
            outcome = _outcome(response)
            if call.kind == "tool":
                self._add(day, "tool", call.name, outcome)
            elif outcome == "answered":
                self._add(day, "client", call.name, "answered")

    def drain(self) -> list[UsageRow]:
        """Every count as rows, in a stable order, and none held after."""
        counts, self._counts = self._counts, {}
        rows: list[UsageRow] = []
        for (day, kind, name, outcome), count in sorted(counts.items()):
            while count > 0:
                part = min(count, MAX_COUNT)
                rows.append(UsageRow(day=day, kind=kind, name=name, outcome=outcome, count=part))
                count -= part
        return rows

    def restore(self, rows: Iterable[UsageRow]) -> None:
        """Hold `rows` again, added to whatever was counted since they were drained."""
        for row in rows:
            self._add(row.day, row.kind, row.name, row.outcome, row.count)


async def flush(tally: Tally, search: SearchClient) -> None:
    """Hand every count to the search service, `MAX_ROWS` at a time; keep what it did not take."""
    rows = tally.drain()
    for start in range(0, len(rows), MAX_ROWS):
        if isinstance(await search.add_usage(rows[start : start + MAX_ROWS]), Unavailable):
            tally.restore(rows[start:])
            return
