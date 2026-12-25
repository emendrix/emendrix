"""The built server, read through the SDK's own in-process client.

What a calling model sees is the tool list, each tool's description and schemas, and the
resources, so those are what is checked, through the same client API any MCP host uses.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from pathlib import Path

import anyio
import mcp

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.resources import ACT, ACTS, CHANGE, METHODOLOGY
from emendrix_mcp.server import BUDGET_SENTENCE, INSTRUCTIONS, TOOLS, build_server
from emendrix_mcp.tools import (
    APPLIES_FROM_SENTENCE,
    CERTAINTY_SENTENCE,
    DISPUTED_SENTENCE,
    ONE_SIGNAL_SENTENCE,
    READ_ONLY,
    TEXT_DATES_SENTENCE,
    TITLES,
    WINDOW_SENTENCE,
)
from emendrix_mcp.tools_text import get_change
from emendrix_record.record import Record

FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"


def _with_client[T](use: Callable[[mcp.Client], Awaitable[T]]) -> T:
    server = build_server(Record(FIXTURES / "changelogs", FIXTURES / "catalogue.json"))

    async def main() -> T:
        async with mcp.Client(server) as client:
            return await use(client)

    return anyio.run(main)


def test_the_server_lists_exactly_the_sixteen_tools() -> None:
    async def use(client: mcp.Client) -> list[str]:
        return [tool.name for tool in (await client.list_tools()).tools]

    assert _with_client(use) == list(TOOLS)
    assert len(TOOLS) == 16
    assert TOOLS[-5:] == (
        "provision_twins",
        "changes_to",
        "resolve_citation",
        "amending_act",
        "text_dates",
    )


SHARED = (
    WINDOW_SENTENCE,
    DISPUTED_SENTENCE,
    APPLIES_FROM_SENTENCE,
    CERTAINTY_SENTENCE,
    TEXT_DATES_SENTENCE,
    ONE_SIGNAL_SENTENCE,
)


def _tools() -> list[mcp.types.Tool]:
    async def use(client: mcp.Client) -> list[mcp.types.Tool]:
        return list((await client.list_tools()).tools)

    return _with_client(use)


def test_what_every_answer_means_is_said_once_in_the_instructions() -> None:
    for sentence in (*SHARED, BUDGET_SENTENCE, DISCLAIMER):
        assert INSTRUCTIONS.count(sentence) == 1, sentence
    for tool in _tools():
        assert tool.description is not None, tool.name
        assert "server instructions" not in tool.description, tool.name
        for sentence in (*SHARED, DISCLAIMER):
            assert sentence not in tool.description, (tool.name, sentence)


def test_the_relay_rules_are_said_in_the_instructions_and_not_in_a_description() -> None:
    """A description states what its tool takes and returns; how a caller relays an answer is
    said once, in the instructions."""
    for rule in (
        "give each act's `url`",
        "Repeat a read citation's `sentence`",
        "`text_args` to `provision_text`",
        "Repeat a row's `row_note` whole, its last sentence included",
        "pass back as `since_watermark`",
        "carries its qualifying sentence, in `certainty_say`, to give with the row",
    ):
        assert INSTRUCTIONS.count(rule) == 1, rule
    model_directed = ("Give each", "Store the", "Pass it back", "to repeat", "call to make")
    for tool in _tools():
        published = f"{tool.description} {tool.input_schema} {tool.output_schema}"
        for phrase in model_directed:
            assert phrase not in published, (tool.name, phrase)


def test_every_tool_has_its_title_and_the_read_only_hints() -> None:
    tools = _tools()
    assert set(TOOLS) <= set(TITLES)
    assert {tool.name: tool.title for tool in tools} == {name: TITLES[name] for name in TOOLS}
    for tool in tools:
        assert tool.annotations == READ_ONLY, tool.name
        hints = tool.annotations.model_dump()
        assert hints["read_only_hint"] and hints["idempotent_hint"], tool.name
        assert hints["destructive_hint"] is False and hints["open_world_hint"] is False


def test_every_result_schema_keeps_the_disclaimer() -> None:
    for tool in _tools():
        assert tool.output_schema is not None, tool.name
        assert "disclaimer" in tool.output_schema["properties"], tool.name


def test_the_tool_list_is_at_least_eight_thousand_characters_lighter() -> None:
    """Measured against descriptions that each end with the shared sentences and the disclaimer."""
    common = " ".join((*SHARED, DISCLAIMER))
    descriptions = [tool.description or "" for tool in _tools()]
    lean = sum(len(text) for text in descriptions)
    before = sum(len(text) + len(common) for text in descriptions)
    assert before - lean >= 8_000


def test_the_server_lists_the_four_resources() -> None:
    async def use(client: mcp.Client) -> tuple[set[str], set[str]]:
        static = {str(resource.uri) for resource in (await client.list_resources()).resources}
        listed = (await client.list_resource_templates()).resource_templates
        return static, {template.uri_template for template in listed}

    static, templates = _with_client(use)
    assert static == {ACTS, METHODOLOGY}
    assert templates == {ACT, CHANGE}


def test_the_instructions_say_what_the_server_is_and_is_not() -> None:
    async def use(client: mcp.Client) -> str | None:
        return client.instructions

    instructions = _with_client(use)
    assert instructions is not None
    assert instructions.startswith("Call this server when a user asks what changed")
    assert "Cite each fact you relay by the page address" in instructions
    assert DISCLAIMER in instructions
    assert "decides nothing" in instructions and "no legal advice" in instructions
    for form in ("its label", "`AR 50`", "`Article 50(7)`", "`Annex IV`", "`resolved`"):
        assert form in instructions, form
    for state in ("`unchanged`", "`deleted`", "`not_a_provision`", "`unchecked`", "`related`"):
        assert state in instructions, state


def test_a_tool_call_returns_its_structured_result() -> None:
    async def use(client: mcp.Client) -> object:
        arguments = {"act": "house-rules", "version": "v3", "location": "AR 9"}
        result = await client.call_tool("get_change", arguments)
        assert not result.is_error
        return result.structured_content

    content = _with_client(use)
    assert isinstance(content, dict)
    assert content["disclaimer"] == DISCLAIMER
    assert content["change"]["row"]["dispute_reason"] == "textless_metadata_only"


def test_the_change_resource_is_the_first_page_of_get_change() -> None:
    record = Record(FIXTURES / "changelogs", FIXTURES / "catalogue.json")

    async def use(client: mcp.Client) -> str:
        read = await client.read_resource("emendrix://changes/house-rules/v2/AR%202")
        content = read.contents[0]
        assert isinstance(content, mcp.types.TextResourceContents)
        return content.text

    expected = get_change(record, "house-rules", "v2", "AR 2").model_dump_json(indent=2)
    assert _with_client(use) == expected


def test_the_act_resource_reads_by_key() -> None:
    async def use(client: mcp.Client) -> str:
        content = (await client.read_resource("emendrix://acts/house-rules")).contents[0]
        assert isinstance(content, mcp.types.TextResourceContents)
        return content.text

    text = _with_client(use)
    assert '"key": "house-rules"' in text and DISCLAIMER in text
