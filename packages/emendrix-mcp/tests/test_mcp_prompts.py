"""The three prompts, read through the SDK's own client, and the words their scripts may use.

A script is text someone else's model reads, so it is held here to name only tools the server
registers, to carry the disclaimer, and to use none of the words that would turn a stored date
or a stored change into a claim about what anyone owes.
"""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from pathlib import Path

import anyio
import mcp
import pytest
from mcp.shared.exceptions import MCPError

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.prompts import (
    PROMPTS,
    PROVENANCE,
    dependency_check,
    omnibus_overview,
    what_changed,
)
from emendrix_mcp.server import TOOLS, build_server
from emendrix_record.record import Record

FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"

# Copied from `tests/site_/test_dates_page.py` `BANNED`, the site's guard for the same data.
BANNED = (
    "deadline",
    "obligation",
    "duty",
    "requirement",
    "comes into effect",
    "takes effect",
    "enters into application",
    "becomes applicable",
    "compliance date",
    "calendar",
    "schedule",
    "milestone",
    "due",
    "starts",
    "begins to apply",
)
INSTRUCTING = ("you must", "applies to you", "compliant", "moved", "postponed")

FIELDS = frozenset(
    {
        "act",
        "acts",
        "applies_from",
        "candidates",
        "certainty",
        "certainty_say",
        "changed_within",
        "cursor",
        "events",
        "exists",
        "in_force",
        "in_force_note",
        "instrument",
        "items",
        "location",
        "name",
        "named_by",
        "next_cursor",
        "reason_sentence",
        "rows_omitted",
        "sentence",
        "since",
        "since_watermark",
        "state",
        "status",
        "texts",
        "unavailable",
        "unread",
        "updated_on",
        "version",
        "view",
        "watermark",
    }
)
"""Answer fields and argument names a script may name; a backticked name in neither set is a
tool the server does not register, or a field nobody checked the tools return."""

VALUES = frozenset(
    {
        "agreed",
        "amending",
        "changed",
        "disputed",
        "exact",
        "no_change_recorded",
        "not_watched",
        "pending",
        "rows",
        "touched",
        "unchanged",
    }
)
"""Stored values and result fields a script quotes, beside `FIELDS`."""

SCRIPTS = {
    "what_changed": what_changed("MDR Article 10(9)", "2026-01-01"),
    "what_changed, no date": what_changed("AI Act AR 50"),
    "dependency_check": dependency_check("MDR Article 10(9)\n\n  AI Act\n", "2026-01-01"),
    "omnibus_overview": omnibus_overview("32026R1744"),
}

NEEDED = {
    "what_changed": ("resolve_citation", "provision_history", "get_change"),
    "what_changed, no date": ("resolve_citation", "provision_history", "get_change"),
    "dependency_check": ("changes_to",),
    "omnibus_overview": ("amending_act",),
}


def _with_client[T](use: Callable[[mcp.Client], Awaitable[T]]) -> T:
    server = build_server(Record(FIXTURES / "changelogs", FIXTURES / "catalogue.json"))

    async def main() -> T:
        async with mcp.Client(server) as client:
            return await use(client)

    return anyio.run(main)


def _named(text: str) -> list[str]:
    return re.findall(r"`([a-z][a-z_]*)`", text)


def test_the_server_lists_the_three_prompts_with_their_arguments() -> None:
    async def use(client: mcp.Client) -> list[mcp.types.Prompt]:
        return list((await client.list_prompts()).prompts)

    prompts = _with_client(use)
    assert [prompt.name for prompt in prompts] == list(PROMPTS)
    arguments = {
        prompt.name: [(arg.name, arg.required) for arg in prompt.arguments or ()]
        for prompt in prompts
    }
    assert arguments == {
        "what_changed": [("citation", True), ("since", False)],
        "dependency_check": [("items", True), ("since", True)],
        "omnibus_overview": [("amending_act", True)],
    }
    for prompt in prompts:
        assert prompt.title and prompt.description
        assert all(arg.description for arg in prompt.arguments or ())


def test_a_prompt_is_one_user_message_with_its_arguments_filled_in() -> None:
    async def use(client: mcp.Client) -> list[mcp.types.PromptMessage]:
        got = await client.get_prompt(
            "dependency_check", {"items": "MDR Article 10(9)\nAI Act", "since": "2026-03-01"}
        )
        return list(got.messages)

    (message,) = _with_client(use)
    assert message.role == "user"
    assert isinstance(message.content, mcp.types.TextContent)
    text = message.content.text
    assert text == dependency_check("MDR Article 10(9)\nAI Act", "2026-03-01")
    assert "   - MDR Article 10(9)\n   - AI Act\n" in text
    assert "2026-03-01" in text


def test_what_changed_says_the_date_only_when_one_is_given() -> None:
    assert "on or after 2026-01-01" in SCRIPTS["what_changed"]
    assert "on or after" not in SCRIPTS["what_changed, no date"]
    assert "MDR Article 10(9)" in SCRIPTS["what_changed"]


def test_dependency_check_drops_blank_lines() -> None:
    script = SCRIPTS["dependency_check"]
    assert "these 2 provisions or acts" in script
    assert "   - AI Act\n" in script


@pytest.mark.parametrize("name", SCRIPTS)
def test_every_script_names_only_registered_tools_in_their_order(name: str) -> None:
    named = _named(SCRIPTS[name])
    unknown = set(named) - set(TOOLS) - FIELDS - VALUES
    assert unknown == set(), unknown
    tools = [word for word in named if word in TOOLS]
    first = [tools.index(tool) for tool in NEEDED[name]]
    assert first == sorted(first)
    assert set(tools) <= set(NEEDED[name])


@pytest.mark.parametrize("name", SCRIPTS)
def test_every_script_ends_with_the_disclaimer_and_the_provenance_line(name: str) -> None:
    assert SCRIPTS[name].endswith(f"\n{DISCLAIMER}\n{PROVENANCE}")
    assert "`certainty_say`" in SCRIPTS[name]
    assert "Never say what a change means for anyone" in SCRIPTS[name]


def _words(text: str, phrases: tuple[str, ...]) -> list[str]:
    folded = text.casefold()
    return [phrase for phrase in phrases if re.search(rf"\b{re.escape(phrase)}\b", folded)]


@pytest.mark.parametrize("name", SCRIPTS)
def test_no_script_says_what_is_owed(name: str) -> None:
    assert _words(SCRIPTS[name], (*BANNED, *INSTRUCTING)) == []
    assert chr(0x2014) not in SCRIPTS[name]


def test_the_word_scan_sees_a_banned_word() -> None:
    assert _words("You must meet the deadline", (*BANNED, *INSTRUCTING)) == [
        "deadline",
        "you must",
    ]
    assert _words("produced", BANNED) == []


@pytest.mark.parametrize(
    ("name", "arguments"),
    [("impact_memo", {}), ("what_changed", {})],
    ids=["unknown", "missing-argument"],
)
def test_an_unknown_prompt_or_a_missing_argument_is_the_sdks_error(
    name: str, arguments: dict[str, str]
) -> None:
    async def use(client: mcp.Client) -> MCPError | None:
        try:
            await client.get_prompt(name, arguments)
        except MCPError as error:
            return error
        return None

    assert isinstance(_with_client(use), MCPError)
