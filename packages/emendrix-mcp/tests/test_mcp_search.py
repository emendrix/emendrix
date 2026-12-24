"""The four search tools: what they hand over, and how each says it has nothing to hand over.

The search service is replaced by an `httpx.MockTransport`, so nothing here opens a socket. The
twin map under `fixtures/twins/` is a toy pair of placeholder words, rendered by the pipeline's
own twin writer; it is not law.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import anyio
import httpx
import mcp
import pytest

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.search_client import SURFACE_HEADER, SearchClient
from emendrix_mcp.search_models import AUTHENTIC, ChangeHit, ProvisionHit, SearchAnswer
from emendrix_mcp.server import build_server
from emendrix_mcp.tools_history import provision_text
from emendrix_mcp.tools_search import (
    NO_SERVICE,
    TWIN_SENTENCE,
    provision_twins,
    search_changes,
    search_provisions,
)
from emendrix_record.record import Record

RECORD_FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"
TWINS = Path(__file__).resolve().parent / "fixtures"
BASE = "http://search.test:8000"

TEXT_ARGS = {"act": "toy/house-rules", "location": "AR 9", "version": "v3"}
PROVISION_HIT = {
    "corpus": "toy",
    "act": "house-rules",
    "act_label": "House rules",
    "location": "AR 9",
    "unit": "AR 9",
    "label": "Art. 9",
    "heading": "Quiet hours",
    "excerpt": "w001 w002 w003 […]",
    "match": "similar",
    "similarity_note": "similarity match: related wording, not a statement that the provision "
    "is about the query",
    "version": "v3",
    "version_date": "2026-01-01",
    "page_url": "https://site.test/acts/house-rules/ar-9/",
    "authority_url": "",
    "changes": 2,
    "last_changed": "v3",
    "text_args": TEXT_ARGS,
    "marks": [[0, 4]],
    "disputed": True,
    "change_dates": ["2025-06-01", "2026-01-01"],
}
CHANGE_HIT = {
    **{key: PROVISION_HIT[key] for key in ("corpus", "act", "act_label", "location", "label")},
    "version": "v3",
    "in_force": None,
    "disputed": True,
    "excerpt": "w004 w005.",
    "match": "keyword",
    "similarity_note": None,
    "page_url": "https://site.test/acts/house-rules/v3/#ar-9",
    "authority_url": "",
    "text_args": None,
    "heading": "Stairwell",
    "change_type": "MODIFIED",
    "marks": [],
    "unit": "AR 9",
}


def _answer(kind: str, hit: dict[str, Any]) -> dict[str, Any]:
    return {
        "query": "quiet",
        "kind": kind,
        "mode": "hybrid",
        "resolved": None,
        "results": [hit],
        "next_cursor": "10",
        "notes": [],
        "disclaimer": DISCLAIMER,
        "matches": 11,
        "nothing_matched": False,
    }


TEXT: dict[str, Any] = {
    "corpus": "toy",
    "act": "house-rules",
    "location": "AR 9",
    "version": "v3",
    "version_date": "2026-01-01",
    "asked_at": None,
    "pending": False,
    "heading": "Quiet hours",
    "page": {
        "text": "w001",
        "offset": 0,
        "returned_chars": 4,
        "total_chars": 4,
        "next_offset": None,
    },
    "parts": [],
    "authority_url": "",
    "page_url": "",
    "authentic": AUTHENTIC,
    "disclaimer": DISCLAIMER,
    "unavailable": [],
    "deleted": None,
}

ANSWERS: dict[str, dict[str, Any]] = {
    "/search/v1/provisions": _answer("provisions", PROVISION_HIT),
    "/search/v1/changes": _answer("changes", CHANGE_HIT),
    "/search/v1/text": TEXT,
}


class Service:
    """A stand-in for the search service that records every request it was sent."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(200, json=ANSWERS[request.url.path])


def _client(handler: Any) -> SearchClient:
    return SearchClient(BASE + "/", transport=httpx.MockTransport(handler))


def test_each_search_tool_returns_the_decoded_answer_and_sends_the_surface() -> None:
    service = Service()
    client = _client(service)

    async def main() -> None:
        provisions = await search_provisions(
            client, _record(), "quiet", act="house-rules", in_force_on=date(2026, 1, 1), limit=5
        )
        assert provisions.unavailable == ()
        assert provisions.answer is not None
        assert provisions.answer.model_dump(mode="json") == ANSWERS["/search/v1/provisions"]
        changes = await search_changes(client, _record(), "quiet", cursor="10", sector="Housing")
        assert changes.answer is not None and changes.answer.results[0].disputed
        assert (changes.answer.matches, provisions.answer.results[0].marks) == (11, ((0, 4),))
        assert (changes.answer.nothing_matched, changes.answer.results[0].unit) == (False, "AR 9")
        text = await provision_text(
            client, _record(), "toy/house-rules", "AR 9", at=date(2026, 2, 1)
        )
        assert text.model_dump(mode="json") == {**TEXT, "resolved": []}

    anyio.run(main)
    first, second, third = service.requests
    assert all(each.headers[SURFACE_HEADER[0]] == SURFACE_HEADER[1] for each in service.requests)
    assert str(first.url) == (
        f"{BASE}/search/v1/provisions?q=quiet&act=toy%2Fhouse-rules&in_force_on=2026-01-01&limit=5"
    )
    assert dict(second.url.params) == {
        "q": "quiet",
        "limit": "10",
        "cursor": "10",
        "sector": "Housing",
    }
    assert dict(third.url.params) == {
        "act": "toy/house-rules",
        "location": "AR 9",
        "at": "2026-02-01",
        "offset": "0",
        "max_chars": "8000",
    }


def test_an_answer_validates_with_and_without_nothing_matched_and_unit() -> None:
    older = _answer("changes", {k: v for k, v in CHANGE_HIT.items() if k != "unit"})
    del older["nothing_matched"]
    read = SearchAnswer[ChangeHit].model_validate(older)
    assert (read.nothing_matched, read.results[0].unit) == (False, "")
    newer = {**_answer("changes", CHANGE_HIT), "nothing_matched": True}
    read = SearchAnswer[ChangeHit].model_validate(newer)
    assert (read.nothing_matched, read.results[0].unit) == (True, "AR 9")


def test_an_answer_reads_a_redline_fragment_and_heading_marks() -> None:
    older = SearchAnswer[ChangeHit].model_validate(_answer("changes", CHANGE_HIT))
    assert (older.results[0].redline, older.results[0].heading_marks) == ((), ())
    fragment = [
        {"kind": "same", "text": "[…] "},
        {"kind": "same", "text": "w004"},
        {"kind": "deleted", "text": " w005."},
        {"kind": "inserted", "text": " w006."},
    ]
    hit = {**CHANGE_HIT, "redline": fragment, "redline_marks": [[4, 8]], "heading_marks": [[0, 9]]}
    read = SearchAnswer[ChangeHit].model_validate(_answer("changes", hit)).results[0]
    assert [(part.kind, part.text) for part in read.redline] == [
        (part["kind"], part["text"]) for part in fragment
    ]
    assert (read.redline_marks, read.heading_marks) == (((4, 8),), ((0, 9),))


def test_a_provision_answer_reads_its_change_dates() -> None:
    hit = {k: v for k, v in PROVISION_HIT.items() if k != "change_dates"}
    older = SearchAnswer[ProvisionHit].model_validate(_answer("provisions", hit))
    assert older.results[0].change_dates == ()
    read = SearchAnswer[ProvisionHit].model_validate(_answer("provisions", PROVISION_HIT))
    assert read.results[0].change_dates == (date(2025, 6, 1), date(2026, 1, 1))


def test_no_configured_service_is_unavailable_with_the_disclaimer() -> None:
    async def main() -> None:
        provisions = await search_provisions(None, _record(), "quiet")
        changes = await search_changes(None, _record(), "quiet")
        text = await provision_text(None, _record(), "house-rules", "AR 9")
        for result in (provisions, changes, text):
            assert result.unavailable == (NO_SERVICE,)
            assert result.disclaimer == DISCLAIMER
        assert provisions.answer is None and changes.answer is None
        assert text.page is None and text.authentic == AUTHENTIC

    anyio.run(main)


def _timeout(request: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout("no answer", request=request)


@pytest.mark.parametrize(
    ("handler", "reason"),
    [
        (lambda request: httpx.Response(500, text="boom"), "answered with status 500"),
        (_timeout, "did not answer: ReadTimeout"),
        (lambda request: httpx.Response(200, text="{not json"), "could not be read"),
        (lambda request: httpx.Response(200, json={"query": "q"}), "could not be read"),
        (
            lambda request: httpx.Response(
                422, json={"error": "q is required", "disclaimer": DISCLAIMER}
            ),
            "refused the request (422): q is required",
        ),
    ],
    ids=["status-500", "timeout", "malformed-json", "wrong-shape", "refusal"],
)
def test_a_service_that_fails_is_unavailable_with_a_reason(handler: Any, reason: str) -> None:
    client = _client(handler)

    async def main() -> None:
        provisions = await search_provisions(client, _record(), "quiet")
        changes = await search_changes(client, _record(), "quiet")
        text = await provision_text(client, _record(), "house-rules", "AR 9")
        for result in (provisions, changes, text):
            (said,) = result.unavailable
            assert reason in said
            assert result.disclaimer == DISCLAIMER

    anyio.run(main)


def _record() -> Record:
    return Record(RECORD_FIXTURES / "changelogs", RECORD_FIXTURES / "catalogue.json")


def test_a_twin_is_found_from_either_side() -> None:
    from_a = provision_twins(_record(), TWINS, "toy/alpha", "AR 2")
    from_b = provision_twins(_record(), TWINS, "toy/beta", "AR 1")
    assert from_a.answer is not None and from_b.answer is not None
    (twin_a,) = from_a.answer.twins
    (twin_b,) = from_b.answer.twins
    assert (twin_a.side, twin_a.twin.key, twin_a.twin_unit) == ("a", "beta", "AR 1")
    assert (twin_b.side, twin_b.twin.key, twin_b.twin_unit) == ("b", "alpha", "AR 2")
    assert twin_a.pair == twin_b.pair and twin_a.pair.passages
    assert twin_a.method.floor == 0.9
    assert from_a.meaning == TWIN_SENTENCE and "textually similar" in from_a.meaning
    assert from_a.disclaimer == DISCLAIMER


def test_an_unpaired_unit_and_an_unknown_act_say_why() -> None:
    alone = provision_twins(_record(), TWINS, "toy/alpha", "AR 5")
    assert alone.answer is None and "has no twin" in alone.unavailable[0]
    stranger = provision_twins(_record(), TWINS, "no-such-act", "AR 1")
    assert stranger.answer is None and "no act" in stranger.unavailable[0]
    unset = provision_twins(_record(), None, "toy/alpha", "AR 2")
    assert unset.answer is None and unset.unavailable


def test_the_tools_answer_through_the_server() -> None:
    service = Service()
    server = build_server(_record(), search=_client(service), twins=TWINS)

    async def main() -> list[dict[str, Any] | None]:
        async with mcp.Client(server) as client:
            calls = [
                ("search_provisions", {"query": "quiet", "sector": "Housing"}),
                ("search_changes", {"query": "quiet", "since": "2026-01-01", "sector": "Gardens"}),
                ("provision_text", {"act": "toy/house-rules", "location": "AR 9"}),
                ("provision_twins", {"act": "toy/alpha", "location": "AR 2"}),
            ]
            found = []
            for name, arguments in calls:
                result = await client.call_tool(name, arguments)
                assert not result.is_error, name
                found.append(result.structured_content)
            return found

    provisions, changes, text, twins = anyio.run(main)
    assert provisions is not None and provisions["answer"]["results"][0]["match"] == "similar"
    assert changes is not None and changes["answer"]["kind"] == "changes"
    sent = [each.url.params.get("sector") for each in service.requests[:2]]
    assert sent == ["Housing", "Gardens"]
    assert text == {**TEXT, "resolved": []}
    assert twins is not None and twins["answer"]["twins"][0]["twin_unit"] == "AR 1"


def test_a_search_act_is_read_by_its_label_and_passed_on_as_corpus_key() -> None:
    service = Service()
    client = _client(service)

    async def main() -> None:
        found = await search_changes(client, _record(), "quiet", act="House Rules of Flat 3B")
        assert found.answer is not None
        assert found.resolved == (
            "act 'House Rules of Flat 3B' read as toy/house-rules, by its label",
        )
        text = await provision_text(client, _record(), "house rules", "Article 9")
        assert text.resolved[1] == "'Article 9' read as AR 9"
        unknown = await search_provisions(client, _record(), "quiet", act="attic")
        assert unknown.answer is None and "no act 'attic'" in unknown.unavailable[0]

    anyio.run(main)
    changes, text = service.requests
    assert changes.url.params["act"] == "toy/house-rules"
    assert (text.url.params["act"], text.url.params["location"]) == ("toy/house-rules", "AR 9")


def test_a_twin_is_asked_by_label_and_by_a_sub_provision() -> None:
    found = provision_twins(_record(), TWINS, "toy/alpha", "Article 2(1)")
    assert found.answer is not None and found.answer.twins[0].twin_unit == "AR 1"
    assert found.resolved[-1] == "AR 2 PA 1 lies in AR 2; twins pair top-level units"
