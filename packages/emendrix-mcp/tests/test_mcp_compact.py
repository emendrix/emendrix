"""Every tool's text copy is its structured result as compact JSON, over HTTP and in process.

The structured content and each tool's output schema are what the SDK would build on its own;
only the text beside them loses its indentation.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import anyio
import pytest
from pydantic import BaseModel
from starlette.testclient import TestClient

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.app import create_app
from emendrix_mcp.compact import compact
from emendrix_mcp.server import TOOLS
from emendrix_mcp.tools_text import get_change
from emendrix_record.record import Record

FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"
HOST = "mcp.example.org"
ACCEPT = {"accept": "application/json, text/event-stream"}

CALLS: tuple[tuple[str, dict[str, str]], ...] = (
    ("get_change", {"act": "house-rules", "version": "v3", "location": "AR 9"}),
    ("list_acts", {}),
    ("get_event", {"act": "house-rules", "version": "v3"}),
    ("provision_history", {"act": "house-rules", "location": "AR 9"}),
    ("search_provisions", {"query": "rules"}),
)


def _record() -> Record:
    return Record(FIXTURES / "changelogs", FIXTURES / "catalogue.json")


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    app = create_app(_record(), allowed_hosts=(HOST,))
    with TestClient(app, base_url=f"http://{HOST}") as served:
        yield served


def _post(client: TestClient, method: str, params: dict[str, Any] | None = None) -> Any:
    body: dict[str, Any] = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params is not None:
        body["params"] = params
    response = client.post("/mcp", json=body, headers=ACCEPT)
    assert response.status_code == 200
    return response.json()["result"]


@pytest.mark.parametrize(("name", "arguments"), CALLS)
def test_the_text_is_the_structured_content_as_compact_json(
    client: TestClient, name: str, arguments: dict[str, Any]
) -> None:
    result = _post(client, "tools/call", {"name": name, "arguments": arguments})
    assert not result.get("isError"), result
    [content] = result["content"]
    structured = result["structuredContent"]
    assert content["type"] == "text"
    assert "\n" not in content["text"]
    assert json.loads(content["text"]) == structured
    compact_text = json.dumps(structured, separators=(",", ":"), ensure_ascii=False)
    assert json.loads(compact_text) == json.loads(content["text"])
    assert len(content["text"]) == len(compact_text)
    assert structured["disclaimer"] == DISCLAIMER


def test_the_structured_content_is_what_the_function_returns(client: TestClient) -> None:
    arguments = {"act": "house-rules", "version": "v3", "location": "AR 9"}
    result = _post(client, "tools/call", {"name": "get_change", "arguments": arguments})
    stored = get_change(_record(), "house-rules", "v3", "AR 9")
    assert result["structuredContent"] == stored.model_dump(mode="json")
    assert result["content"][0]["text"] == stored.model_dump_json()


def test_every_tool_still_lists_an_output_schema_with_the_disclaimer(client: TestClient) -> None:
    tools = _post(client, "tools/list")["tools"]
    assert [tool["name"] for tool in tools] == list(TOOLS)
    for tool in tools:
        assert "disclaimer" in tool["outputSchema"]["properties"], tool["name"]


class _Answer(BaseModel):
    words: str


def test_a_sync_and_an_async_function_both_answer_compactly() -> None:
    def plain(words: str) -> _Answer:
        return _Answer(words=words)

    async def waited(words: str) -> _Answer:
        return _Answer(words=words)

    assert compact(plain)("a b").content[0].model_dump()["text"] == '{"words":"a b"}'
    result = anyio.run(compact(waited), "c d")
    assert result.structured_content == {"words": "c d"}
    assert compact(plain).__wrapped__ is plain  # type: ignore[attr-defined]


def test_the_wrapper_lets_an_exception_through() -> None:
    def broken() -> _Answer:
        raise ValueError("stored file unreadable")

    with pytest.raises(ValueError, match="unreadable"):
        compact(broken)()
