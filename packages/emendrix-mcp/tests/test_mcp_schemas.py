"""The published tool schemas carry no `title` keyword, and `tools/list` stays under a ceiling.

`tools/list` is measured as the wire carries it: the result serialised compactly by alias, with
nulls left out. Over the record's test fixtures it measured 175,873 bytes on 2026-12-05, with
pydantic's titles in every schema and every description ending in a pointer to the
instructions; without the titles, the pointer and the longest repeated descriptions it measured
148,767 bytes the same day, and it is held to 150,000. With the `deleted` answers it measured
149,548 on 2026-12-24, and 149,951 the same day with the units named only through a division.
With `same_letters` and `corrected_by` on every row, and the row's descriptions shortened to make
room, it measured 149,919 on 2026-12-25. `row_note` on every row brought it to 150,695 the same
day, and shorter words for the page addresses and locations each row repeats, to 149,966.
"""

from __future__ import annotations

from pathlib import Path

import anyio
from mcp.types import ListToolsResult

from emendrix_mcp.schemas import slim_schema
from emendrix_mcp.server import build_server
from emendrix_record.record import Record

FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"
CEILING = 150_000


def _listed() -> ListToolsResult:
    server = build_server(Record(FIXTURES / "changelogs", FIXTURES / "catalogue.json"))
    return ListToolsResult(tools=anyio.run(server.list_tools))


def test_the_tool_list_stays_under_its_ceiling() -> None:
    wire = _listed().model_dump_json(by_alias=True, exclude_none=True)
    assert len(wire.encode()) <= CEILING


def test_every_published_schema_is_already_slim() -> None:
    for tool in _listed().tools:
        assert slim_schema(tool.input_schema) == tool.input_schema, tool.name
        assert slim_schema(tool.output_schema) == tool.output_schema, tool.name
        assert tool.title, tool.name


def test_a_property_named_title_keeps_its_name() -> None:
    schema = {
        "title": "Row",
        "type": "object",
        "properties": {
            "title": {"title": "Title", "type": "string", "default": {"title": "kept"}},
            "items": {"title": "Items", "type": "array", "items": {"$ref": "#/$defs/X"}},
        },
        "$defs": {"X": {"title": "X", "anyOf": [{"title": "A", "type": "string"}, True]}},
    }
    assert slim_schema(schema) == {
        "type": "object",
        "properties": {
            "title": {"type": "string", "default": {"title": "kept"}},
            "items": {"type": "array", "items": {"$ref": "#/$defs/X"}},
        },
        "$defs": {"X": {"anyOf": [{"type": "string"}, True]}},
    }
    amending = [
        tool.name
        for tool in _listed().tools
        if "title"
        in (tool.output_schema or {}).get("$defs", {}).get("AmendingName", {}).get("properties", {})
    ]
    assert amending, "a published `AmendingName` keeps its `title` property"
