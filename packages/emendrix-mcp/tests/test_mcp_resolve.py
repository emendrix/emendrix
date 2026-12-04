"""`resolve_citation` over the record package's toy fixture, with the search service faked.

The fixture names `toy/house-rules` ("House Rules of Flat 3B", alias "house rules") and
`toy/garden-rules` ("Garden Rules of Flat 3B", alias "garden rules"). A copy gives the house
act's `AR 9` row stored sub-provision coordinates, spelled both ways the record spells a point,
so the candidates have something to list. The search service is an `httpx.MockTransport` that
has `AR 9` and `AR 9 PA 2` and nothing else, so nothing here opens a socket. The words are
placeholders; none of this is law.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import anyio
import httpx
import mcp
import pytest

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.search_client import SearchClient
from emendrix_mcp.search_models import AUTHENTIC
from emendrix_mcp.server import build_server
from emendrix_mcp.tools import NO_SERVICE
from emendrix_mcp.tools_resolve import (
    CANDIDATES_NOTE,
    MAX_TEXTS,
    Citation,
    ResolveResult,
    register_resolve_citation,
    resolve_citation,
)
from emendrix_record.record import Record

FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"
HOUSE = "toy/house-rules"
STORED = ("AR 9 PA 2 PTA (a)", "AR 9 PA 2 ALN 1 PTA (a)", "AR 9 PA 2 PTA (b)", "AR 9 PA 3 PTA (a)")
EXISTING = {"AR 9", "AR 9 PA 2"}
UNREAD = "a point below a paragraph is written two ways in the record and is not guessed"


@pytest.fixture
def record(tmp_path: Path) -> Record:
    """The fixture with the house act's `AR 9` row naming points below two paragraphs."""
    copy = tmp_path / "changelogs"
    shutil.copytree(FIXTURES / "changelogs", copy)
    path = copy / "toy" / "house-rules" / "index.json"
    index = json.loads(path.read_text(encoding="utf-8"))
    index["provisions"]["AR 9"][0]["changed_within"] = list(STORED)
    path.write_text(json.dumps(index), encoding="utf-8")
    return Record(copy, FIXTURES / "catalogue.json")


def _text(request: httpx.Request) -> httpx.Response:
    location = request.url.params["location"]
    found = location in EXISTING
    page = {"text": "w", "offset": 0, "returned_chars": 1, "total_chars": 1, "next_offset": None}
    body: dict[str, Any] = {
        "corpus": "toy",
        "act": "house-rules",
        "location": location,
        "version": "v3",
        "version_date": None,
        "asked_at": None,
        "pending": False,
        "heading": None,
        "page": page if found else None,
        "parts": [],
        "authority_url": "",
        "page_url": "",
        "authentic": AUTHENTIC,
        "disclaimer": DISCLAIMER,
        "unavailable": [] if found else [f"v3 has no {location}"],
    }
    return httpx.Response(200, json=body)


@pytest.fixture
def search() -> SearchClient:
    return SearchClient("http://search.test:8000", transport=httpx.MockTransport(_text))


def _resolve(
    record: Record, texts: list[str], search: SearchClient | None = None, check: bool = True
) -> ResolveResult:
    async def main() -> ResolveResult:
        return await resolve_citation(record, search, texts, check)

    return anyio.run(main)


def _one(record: Record, text: str, search: SearchClient | None = None) -> Citation:
    (citation,) = _resolve(record, [text], search).citations
    return citation


def test_a_point_is_left_unread_and_the_stored_coordinates_are_listed(
    record: Record, search: SearchClient
) -> None:
    found = _one(record, "Art. 9(2)(a) house rules", search)
    assert (found.status, found.act, found.location, found.unit) == (
        "prefix",
        HOUSE,
        "AR 9 PA 2",
        "AR 9",
    )
    assert (found.label, found.unread, found.unread_reason) == ("Article 9(2)", "(a)", UNREAD)
    assert found.candidates == ("AR 9 PA 2 ALN 1 PTA (a)", "AR 9 PA 2 PTA (a)")
    assert found.candidates_note == CANDIDATES_NOTE
    assert found.act_read_by == "act 'house rules' read as toy/house-rules, by its alias"
    assert found.sentence.startswith(
        "Read as Article 9(2) of House Rules of Flat 3B (toy/house-rules); “(a)” was not read, "
        f"because {UNREAD}."
    )
    assert (found.exists, found.exists_in) == ("yes", "v3")
    assert found.next is not None
    assert (found.next.tool, found.next.arguments) == (
        "provision_history",
        {"act": HOUSE, "location": "AR 9 PA 2"},
    )


def test_a_point_no_stored_row_names_has_no_candidates(record: Record) -> None:
    found = _one(record, "house rules 2(1)(c)")
    assert (found.status, found.unread, found.candidates, found.candidates_note) == (
        "prefix",
        "(c)",
        (),
        None,
    )


def test_a_whole_provision_after_of_the_label_is_exact(
    record: Record, search: SearchClient
) -> None:
    found = _one(record, "Article 9(2) of the House Rules of Flat 3B", search)
    assert (found.status, found.act, found.act_label, found.location) == (
        "exact",
        HOUSE,
        "House Rules of Flat 3B",
        "AR 9 PA 2",
    )
    assert (found.unread, found.unread_reason, found.candidates) == ("", None, ())
    assert found.sentence == (
        "Read as Article 9(2) of House Rules of Flat 3B (toy/house-rules). "
        "It is in the newest stored version, v3."
    )


def test_existence_is_yes_no_or_unchecked(record: Record, search: SearchClient) -> None:
    missing = _one(record, "house rules Article 9(7)", search)
    assert (missing.status, missing.exists, missing.exists_in) == ("exact", "no", "v3")
    assert "has no Article 9(7): v3 has no AR 9 PA 7" in missing.sentence
    alone = _one(record, "house rules Article 9")
    assert (alone.exists, alone.exists_in) == ("unchecked", None)
    assert alone.sentence.endswith(f"Whether it exists was not checked: {NO_SERVICE}.")
    (skipped,) = _resolve(record, ["house rules Annex 1"], search, check=False).citations
    assert (skipped.location, skipped.exists) == ("AN I", "unchecked")
    assert "`check_exists` was false" in skipped.sentence


def test_an_act_alone_points_at_list_acts(record: Record, search: SearchClient) -> None:
    found = _one(record, "Garden Rules", search)
    assert (found.status, found.act, found.location, found.exists) == (
        "act_only",
        "toy/garden-rules",
        None,
        None,
    )
    assert found.next is not None
    assert (found.next.tool, found.next.arguments) == ("list_acts", {"query": "garden-rules"})


def test_a_provision_alone_is_location_only_with_no_next_call(record: Record) -> None:
    found = _one(record, "Annex 4")
    assert (found.status, found.act, found.location, found.next, found.exists) == (
        "location_only",
        None,
        "AN IV",
        None,
        None,
    )
    assert "no act was named" in found.sentence


@pytest.mark.parametrize(
    ("text", "act_part", "location"),
    [
        ("Flat 9 Rules Article 9(2)", "Flat 9 Rules", "AR 9 PA 2"),
        ("Art. 9(2)(a) of the Flat 9 Rules", "Flat 9 Rules", "AR 9 PA 2"),
        ("Annex 2 Flat 9 Rules", "Flat 9 Rules", "AN II"),
    ],
)
def test_a_provision_beside_an_unwatched_name_is_an_unknown_act(
    record: Record, search: SearchClient, text: str, act_part: str, location: str
) -> None:
    found = _one(record, text, search)
    assert (found.status, found.act, found.location, found.unread) == (
        "unknown_act",
        None,
        location,
        act_part,
    )
    assert found.unread_reason is not None
    assert found.unread_reason.startswith(f"the record holds no act {act_part!r}; ")
    assert "House Rules of Flat 3B (toy/house-rules)" in found.sentence
    assert (found.exists, found.next) == (None, None)


def test_a_recital_keeps_the_act_it_names(record: Record) -> None:
    found = _one(record, "Recital 12 House Rules of Flat 3B")
    assert (found.status, found.act, found.location, found.unread) == (
        "not_a_reference",
        HOUSE,
        None,
        "Recital 12",
    )
    assert found.sentence.startswith(
        "Read the act as House Rules of Flat 3B (toy/house-rules); “Recital 12” was not read"
    )
    assert found.next is None


def test_text_with_neither_act_nor_provision_is_not_a_reference(record: Record) -> None:
    found = _one(record, "the quiet hours")
    assert (found.status, found.act, found.location, found.unread) == (
        "not_a_reference",
        None,
        None,
        "the quiet hours",
    )
    assert found.sentence.startswith("Nothing was read: no watched act's name")


def test_the_order_given_is_kept(record: Record) -> None:
    texts = ["Annex 4", "garden rules", "house rules 9", "nothing here", "Art. 2 house rules"]
    found = _resolve(record, texts).citations
    assert [each.input for each in found] == texts
    assert [each.status for each in found] == [
        "location_only",
        "act_only",
        "exact",
        "not_a_reference",
        "exact",
    ]


@pytest.mark.parametrize("count", [0, MAX_TEXTS + 1])
def test_too_few_or_too_many_texts_are_refused_and_nothing_is_read(
    record: Record, count: int
) -> None:
    result = _resolve(record, ["Annex 4"] * count)
    assert result.citations == ()
    (why,) = result.unavailable
    assert why == f"{count} texts were given; give 1 to {MAX_TEXTS}, and nothing was read"
    assert len(_resolve(record, ["Annex 4"] * MAX_TEXTS).citations) == MAX_TEXTS


def test_the_tool_answers_over_the_sdk_client(record: Record, search: SearchClient) -> None:
    server = build_server(record)
    register_resolve_citation(server, record, search)

    async def main() -> tuple[mcp.types.Tool, mcp.types.CallToolResult]:
        async with mcp.Client(server) as client:
            tools = {tool.name: tool for tool in (await client.list_tools()).tools}
            called = await client.call_tool(
                "resolve_citation", {"texts": ["Art. 9(2)(a) house rules", "Annex 4"]}
            )
            return tools["resolve_citation"], called

    listed, called = anyio.run(main)
    assert listed.output_schema is not None
    assert "disclaimer" in listed.output_schema["properties"]
    assert listed.title == "Read citations as provision keys"
    assert not called.is_error
    structured = called.structured_content
    assert structured is not None and structured["disclaimer"] == DISCLAIMER
    assert [each["status"] for each in structured["citations"]] == ["prefix", "location_only"]
    text = getattr(called.content[0], "text", "")
    assert json.loads(text) == structured
