"""A provision whose newest stored version marks it as deleted, asked of the four tools.

The search service is an `httpx.MockTransport` answering every text lookup alike, over the
record package's toy fixture, whose acts have no row for `AR 1`; the garden act has no version
waiting, so `changes_to` checks existence there. One answer carries the service's `deleted` field
and its sentence, and the other is the answer of a service that does not send the field.
"""

from __future__ import annotations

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
from emendrix_record.record import Record

FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"
ACT = "toy/house-rules"
SAID = "AR 1 was deleted by act-9 and is not in version v3; its last text is in version v2"
ABSENT = "version v3 of the act has no provision at AR 1"
DELETED = {"location": "AR 1", "deleted_by": "act-9", "absent_from": "v3", "last_version": "v2"}


def _service(why: str, extra: dict[str, Any]) -> SearchClient:
    def answer(request: httpx.Request) -> httpx.Response:
        body = {
            "corpus": "toy",
            "act": "house-rules",
            "location": request.url.params["location"],
            "version": "v3",
            "version_date": None,
            "asked_at": None,
            "pending": False,
            "heading": None,
            "page": None,
            "parts": [],
            "authority_url": "",
            "page_url": "",
            "authentic": AUTHENTIC,
            "disclaimer": DISCLAIMER,
            "unavailable": [why],
            **extra,
        }
        return httpx.Response(200, json=body)

    return SearchClient("http://search.test", transport=httpx.MockTransport(answer))


@pytest.fixture
def deleted() -> SearchClient:
    return _service(SAID, {"deleted": DELETED})


@pytest.fixture
def without_the_field() -> SearchClient:
    return _service(ABSENT, {})


def _call(search: SearchClient, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """The tool's structured result, as a client of the server reads it."""
    record = Record(FIXTURES / "changelogs", FIXTURES / "catalogue.json")

    async def main() -> dict[str, Any]:
        async with mcp.Client(build_server(record, search=search)) as client:
            result = await client.call_tool(tool, arguments)
        assert not result.is_error
        assert isinstance(result.structured_content, dict)
        return result.structured_content

    return anyio.run(main)


def _history(search: SearchClient, location: str = "Article 1") -> dict[str, Any]:
    return _call(search, "provision_history", {"act": ACT, "location": location})


def _item(search: SearchClient) -> dict[str, Any]:
    items = ["garden rules Article 1"]
    result = _call(search, "changes_to", {"items": items, "since": "2027-01-01"})
    (item,) = result["items"]
    return dict(item)


def _citation(search: SearchClient, text: str = "house rules Article 1") -> dict[str, Any]:
    (citation,) = _call(search, "resolve_citation", {"texts": [text]})["citations"]
    return dict(citation)


def test_a_history_with_no_row_says_the_provision_was_deleted(deleted: SearchClient) -> None:
    found = _history(deleted)
    assert (found["state"], found["rows"], found["candidates"]) == ("deleted", [], [])
    assert (found["sentence"], found["unavailable"]) == (f"{SAID}.", [])


def test_a_point_of_a_deleted_article_is_answered_with_the_article(deleted: SearchClient) -> None:
    found = _history(deleted, "Article 1(2)")
    assert (found["location"], found["state"]) == ("AR 1 PA 2", "deleted")
    assert found["sentence"] == f"{SAID}."


def test_a_history_with_rows_does_not_ask_and_is_not_deleted(deleted: SearchClient) -> None:
    found = _history(deleted, "Article 2")
    assert found["state"] == "changed" and found["rows"]


def test_an_item_that_was_deleted_does_not_exist_and_has_no_candidates(
    deleted: SearchClient,
) -> None:
    item = _item(deleted)
    assert (item["status"], item["exists"]) == ("no_change_recorded", "no")
    assert item["candidates"] == [] and item["sentence"].endswith(f" {SAID}.")


def test_a_citation_of_a_deleted_provision_says_so(deleted: SearchClient) -> None:
    found = _citation(deleted)
    assert (found["exists"], found["exists_in"], found["candidates"]) == ("no", "v3", [])
    assert found["sentence"].endswith(f" {SAID}.")


def test_the_text_of_a_deleted_provision_is_its_deletion(deleted: SearchClient) -> None:
    found = _call(deleted, "provision_text", {"act": ACT, "location": "AR 1"})
    assert found["page"] is None and found["unavailable"] == [SAID]
    assert found["deleted"] == DELETED


def test_an_answer_without_the_field_reads_as_a_missing_provision(
    without_the_field: SearchClient,
) -> None:
    history = _history(without_the_field)
    assert history["state"] == "not_a_provision" and history["candidates"]
    assert history["unavailable"] == [ABSENT]
    item = _item(without_the_field)
    assert item["exists"] == "no" and item["candidates"]
    assert "has no provision AR 1; `candidates` lists" in item["sentence"]
    citation = _citation(without_the_field)
    assert citation["exists"] == "no"
    assert citation["sentence"].endswith(f"has no Article 1: {ABSENT}.")
    text = _call(without_the_field, "provision_text", {"act": ACT, "location": "AR 1"})
    assert text["deleted"] is None and text["unavailable"] == [ABSENT]
