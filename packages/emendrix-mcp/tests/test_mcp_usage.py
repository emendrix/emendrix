"""The usage counts: what one request and its answer add, and what never reaches a row.

Bodies are built by hand, as the transport carries them, so each rule is pinned without the SDK.
"""

from __future__ import annotations

import asyncio
import json
from datetime import date
from typing import Any

import httpx

from emendrix_mcp.clock import FixedClock
from emendrix_mcp.search_client import USAGE_ROUTE, SearchClient
from emendrix_mcp.usage import (
    MAX_COUNT,
    MAX_KEYS,
    MAX_ROWS,
    REQUEST_METHODS,
    Call,
    Tally,
    UsageRow,
    client_name,
    flush,
    observe_request,
    request_name,
)

DAY = date(2026, 12, 4)
SECRET = "zz-distinctive-argument-9431"


def _tally() -> Tally:
    return Tally(FixedClock(DAY))


def _request(method: str, params: dict[str, Any], request_id: int = 1) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}


def _tool(name: str, request_id: int = 1, **arguments: Any) -> dict[str, Any]:
    return _request("tools/call", {"name": name, "arguments": arguments}, request_id)


def _result(content: dict[str, Any], request_id: int = 1, **extra: Any) -> dict[str, Any]:
    result = {"content": [], "structuredContent": content, **extra}
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _bytes(message: object) -> bytes:
    return json.dumps(message).encode()


def _counted(request: object, response: object) -> set[tuple[str, str, str, int]]:
    tally = _tally()
    tally.observe_response(observe_request(_bytes(request)), _bytes(response))
    return {(row.kind, row.name, row.outcome, row.count) for row in tally.drain()}


def test_a_client_name_keeps_only_lower_case_letters_digits_and_dot_dash_underscore() -> None:
    assert client_name("Claude AI") == "claudeai"
    assert client_name("Cursor-IDE_v1.2 (beta)") == "cursor-ide_v1.2beta"
    assert client_name("ÄÖ") == "other"
    assert client_name("x" * 41) == "other"
    assert client_name("x" * 40) == "x" * 40
    assert client_name(None) == "other"


def test_initialize_counts_its_client() -> None:
    request = _request("initialize", {"clientInfo": {"name": "Claude AI", "version": "1"}})
    response = {"jsonrpc": "2.0", "id": 1, "result": {"protocolVersion": "2025-06-18"}}
    assert _counted(request, response) == {("client", "claudeai", "answered", 1)}


def test_a_failed_initialize_counts_nothing() -> None:
    request = _request("initialize", {"clientInfo": {"name": "Claude AI"}})
    response = {"jsonrpc": "2.0", "id": 1, "error": {"code": -32602, "message": "no"}}
    assert _counted(request, response) == set()


def test_a_tool_call_counts_answered() -> None:
    response = _result({"acts": [{"key": "x"}], "disclaimer": "d", "unavailable": []})
    assert _counted(_tool("list_acts"), response) == {("tool", "list_acts", "answered", 1)}


def test_a_result_naming_what_it_could_not_read_counts_empty() -> None:
    response = _result({"acts": [{"key": "x"}], "unavailable": ["the catalogue is missing"]})
    assert _counted(_tool("list_acts"), response) == {("tool", "list_acts", "empty", 1)}


def test_a_result_holding_nothing_counts_empty() -> None:
    response = _result({"acts": [], "note": "nothing matched", "disclaimer": "d"})
    assert _counted(_tool("list_acts"), response) == {("tool", "list_acts", "empty", 1)}


def test_an_is_error_result_and_a_json_rpc_error_count_error() -> None:
    marked = _result({"acts": [{"key": "x"}]}, isError=True)
    assert _counted(_tool("list_acts"), marked) == {("tool", "list_acts", "error", 1)}
    failed = {"jsonrpc": "2.0", "id": 1, "error": {"code": -32602, "message": "bad"}}
    assert _counted(_tool("get_change"), failed) == {("tool", "get_change", "error", 1)}


def test_an_unknown_tool_counts_as_other() -> None:
    response = _result({"x": [1]})
    assert _counted(_tool("drop_tables"), response) == {("tool", "other", "answered", 1)}


def test_a_batch_counts_each_call() -> None:
    request = [_tool("list_acts", 1), _tool("get_change", 2), _tool("list_acts", 3)]
    response = [_result({"a": [1]}, 1), _result({"a": [1]}, 2), _result({"a": []}, 3)]
    assert _counted(request, response) == {
        ("tool", "list_acts", "answered", 1),
        ("tool", "get_change", "answered", 1),
        ("tool", "list_acts", "empty", 1),
    }


def test_an_unreadable_body_and_a_response_hold_no_call() -> None:
    assert observe_request(b"{not json") == []
    assert observe_request(_bytes({"jsonrpc": "2.0", "id": 1, "result": {}})) == []
    assert observe_request(_bytes({"jsonrpc": "2.0", "id": True, "method": "ping"})) == []


def test_a_message_that_is_not_a_tool_call_is_observed_as_a_request() -> None:
    assert observe_request(_bytes(_request("tools/list", {}))) == [Call(1, "request", "tools.list")]
    notification = {"jsonrpc": "2.0", "method": "notifications/initialized"}
    assert observe_request(_bytes(notification)) == [Call(None, "request", "other")]


def test_a_request_name_is_a_listed_method_with_dots_else_other() -> None:
    assert [request_name(method) for method in REQUEST_METHODS] == [
        "initialize",
        "ping",
        "tools.list",
        "resources.list",
        "resources.read",
        "prompts.list",
        "prompts.get",
    ]
    assert request_name("tools/call") == "other"
    assert request_name("Tools/List") == "other"
    assert request_name("x" * 400) == "other"


def _refused(request: object) -> list[tuple[str, str, str, int]]:
    tally = _tally()
    tally.limited(observe_request(_bytes(request)))
    return [(row.kind, row.name, row.outcome, row.count) for row in tally.drain()]


def test_a_refused_ping_counts_one_limited_request() -> None:
    assert _refused(_request("ping", {})) == [("request", "ping", "limited", 1)]


def test_a_refused_initialize_counts_a_request_and_no_client() -> None:
    initialize = _request("initialize", {"clientInfo": {"name": "Claude AI"}})
    assert _refused(initialize) == [("request", "initialize", "limited", 1)]


def test_a_refused_unknown_method_and_notification_count_as_other() -> None:
    notification = {"jsonrpc": "2.0", "method": "notifications/initialized"}
    assert _refused([_request("sampling/whatever", {}), notification]) == [
        ("request", "other", "limited", 2)
    ]


def test_an_answered_request_that_is_not_a_tool_call_counts_nothing() -> None:
    pong = {"jsonrpc": "2.0", "id": 1, "result": {}}
    assert _counted(_request("ping", {}), pong) == set()
    failed = {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "bad"}}
    assert _counted(_request("tools/list", {}), failed) == set()


def test_no_argument_reaches_a_row() -> None:
    request = _tool("search_provisions", query=SECRET, act=SECRET)
    response = _result({"hits": [{"excerpt": SECRET}]})
    tally = _tally()
    tally.observe_response(observe_request(_bytes(request)), _bytes(response))
    tally.limited(observe_request(_bytes(request)))
    rows = tally.drain()
    assert {(row.outcome, row.count) for row in rows} == {("answered", 1), ("limited", 1)}
    assert all(SECRET not in row.model_dump_json() for row in rows)


def test_a_refused_batch_counts_its_tool_calls_and_its_other_requests() -> None:
    tally = _tally()
    batch = [_tool("list_acts"), _request("initialize", {}, 2), _request("ping", {}, 3)]
    tally.limited(observe_request(_bytes(batch)))
    assert [(row.kind, row.name, row.outcome) for row in tally.drain()] == [
        ("request", "initialize", "limited"),
        ("request", "ping", "limited"),
        ("tool", "list_acts", "limited"),
    ]


def test_the_10001st_key_folds_into_other() -> None:
    tally = _tally()
    rows = [
        UsageRow(day=DAY, kind="client", name=f"c{n}", outcome="answered", count=1)
        for n in range(MAX_KEYS)
    ]
    tally.restore(rows)
    tally.restore([UsageRow(day=DAY, kind="client", name="late", outcome="answered", count=1)])
    names = {row.name for row in tally.drain()}
    assert len(names) == MAX_KEYS + 1
    assert "other" in names and "late" not in names


def test_a_count_above_the_intake_cap_is_sent_as_several_rows() -> None:
    tally = _tally()
    big = UsageRow(day=DAY, kind="tool", name="list_acts", outcome="answered", count=MAX_COUNT)
    tally.restore([big, big.model_copy(update={"count": 5})])
    assert [row.count for row in tally.drain()] == [MAX_COUNT, 5]


def _search(statuses: list[int], posted: list[dict[str, Any]]) -> SearchClient:
    def answer(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST" and request.url.path == USAGE_ROUTE
        posted.append(json.loads(request.content))
        return httpx.Response(statuses.pop(0) if statuses else 204)

    return SearchClient("http://search.example.org", transport=httpx.MockTransport(answer))


def test_a_flush_posts_the_rows_and_holds_none_after() -> None:
    tally = _tally()
    posted: list[dict[str, Any]] = []
    tally.observe_response(observe_request(_bytes(_tool("list_acts"))), _bytes(_result({"a": [1]})))
    asyncio.run(flush(tally, _search([], posted)))
    assert posted == [
        {
            "rows": [
                {
                    "day": "2026-12-04",
                    "surface": "mcp",
                    "kind": "tool",
                    "name": "list_acts",
                    "outcome": "answered",
                    "count": 1,
                }
            ]
        }
    ]
    assert tally.drain() == []


def test_a_failed_flush_restores_the_rows() -> None:
    tally = _tally()
    posted: list[dict[str, Any]] = []
    tally.observe_response(observe_request(_bytes(_tool("list_acts"))), _bytes(_result({"a": [1]})))
    asyncio.run(flush(tally, _search([503], posted)))
    assert len(posted) == 1
    assert [(row.name, row.count) for row in tally.drain()] == [("list_acts", 1)]


def test_a_large_flush_is_sent_in_batches_the_intake_takes() -> None:
    tally = _tally()
    posted: list[dict[str, Any]] = []
    tally.restore(
        UsageRow(day=DAY, kind="client", name=f"c{n}", outcome="answered", count=1)
        for n in range(MAX_ROWS + 1)
    )
    asyncio.run(flush(tally, _search([204, 503], posted)))
    assert [len(batch["rows"]) for batch in posted] == [MAX_ROWS, 1]
    assert len(tally.drain()) == 1
