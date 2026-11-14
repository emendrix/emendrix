"""The embedder client speaks both dialects, batches, retries what is worth retrying and returns
every failure as a value; the fake is deterministic and ranks shared words closer."""

from __future__ import annotations

import json
import math
from collections.abc import Callable

import httpx
import pytest

from emendrix_service.search.embedder import (
    BATCH,
    DIMENSIONS,
    PREFIXES,
    Embedded,
    Embedder,
    EmbedFailed,
    HttpEmbedder,
    embedder_for,
)
from emendrix_service.search.fake import FailingEmbedder, FakeEmbedder
from emendrix_service.settings import ServiceSettings
from tests.conftest import settings_values

pytestmark = pytest.mark.anyio

BASE = "http://embedder:8080"

Handler = Callable[[httpx.Request], httpx.Response]


def configured(**changes: object) -> ServiceSettings:
    values = {**settings_values(), "embedder_url": BASE, "embedder_revision": "rev-1", **changes}
    return ServiceSettings.model_validate(values)


class Server:
    """A mock embedder that records every request and answers from a script of statuses."""

    def __init__(self, statuses: tuple[int, ...] = (), *, short: bool = False) -> None:
        self.requests: list[httpx.Request] = []
        self.statuses = list(statuses)
        self.short = short

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.statuses and (status := self.statuses.pop(0)) != 200:
            return httpx.Response(status, text=f"refused {status}")
        body = json.loads(request.content)
        texts = body["inputs"] if "inputs" in body else body["input"]
        count = len(texts) - 1 if self.short else len(texts)
        vectors = [[float(len(texts[n]))] + [0.0] * (DIMENSIONS - 1) for n in range(count)]
        if request.url.path.endswith("/embed"):
            return httpx.Response(200, json=vectors)
        data = [{"embedding": [2.0 * x for x in v], "index": n} for n, v in enumerate(vectors)]
        return httpx.Response(200, json={"data": list(reversed(data))})

    def bodies(self) -> list[dict[str, object]]:
        return [json.loads(request.content) for request in self.requests]


class Waits:
    def __init__(self) -> None:
        self.seconds: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.seconds.append(seconds)


def client(server: Handler, waits: Waits | None = None, **changes: object) -> HttpEmbedder:
    return HttpEmbedder(
        configured(**changes),
        transport=httpx.MockTransport(server),
        sleep=waits or Waits(),
    )


async def test_svc_c1_sends_inputs_with_the_prompt_name() -> None:
    server = Server()
    answer = await client(server).embed(["alpha", "be"], purpose="document")
    assert isinstance(answer, Embedded)
    assert (answer.model, answer.revision) == ("embeddinggemma", "rev-1")
    assert [v[0] for v in answer.vectors] == [5.0, 2.0]
    assert all(len(v) == DIMENSIONS for v in answer.vectors)
    await client(server).embed(["q"], purpose="query")
    assert str(server.requests[0].url) == f"{BASE}/embed"
    assert server.bodies() == [
        {"inputs": ["alpha", "be"], "prompt_name": "Document", "normalize": True, "truncate": True},
        {"inputs": ["q"], "prompt_name": "SearchQuery", "normalize": True, "truncate": True},
    ]


async def test_svc_openai_writes_the_prompt_into_the_text_and_normalises() -> None:
    server = Server()
    embedder = client(server, embedder_api="openai", embedder_model="gemma")
    answer = await embedder.embed(["alpha", "be"], purpose="document")
    await embedder.embed(["q"], purpose="query")
    assert str(server.requests[0].url) == f"{BASE}/v1/embeddings"
    assert server.bodies() == [
        {"model": "gemma", "input": ["title: none | text: alpha", "title: none | text: be"]},
        {"model": "gemma", "input": ["task: search result | query: q"]},
    ]
    assert PREFIXES["query"] == "task: search result | query: "
    assert isinstance(answer, Embedded)
    assert answer.model == "gemma"
    assert [v[0] for v in answer.vectors] == [1.0, 1.0]
    lengths = [math.sqrt(sum(x * x for x in v)) for v in answer.vectors]
    assert lengths == pytest.approx([1.0, 1.0])


async def test_svc_inputs_go_in_batches_of_64() -> None:
    server = Server()
    texts = [f"text {n}" for n in range(130)]
    answer = await client(server).embed(texts, purpose="document")
    assert [len(json.loads(request.content)["inputs"]) for request in server.requests] == [
        BATCH,
        BATCH,
        2,
    ]
    assert isinstance(answer, Embedded)
    assert len(answer.vectors) == 130


async def test_svc_no_texts_ask_nothing() -> None:
    server = Server()
    answer = await client(server).embed([], purpose="query")
    assert answer == Embedded(vectors=(), model="embeddinggemma", revision="rev-1")
    assert server.requests == []


async def test_svc_a_503_is_retried_with_a_growing_wait() -> None:
    server, waits = Server((503, 503, 200)), Waits()
    answer = await client(server, waits).embed(["a"], purpose="document")
    assert isinstance(answer, Embedded)
    assert len(server.requests) == 3
    assert waits.seconds == [2.0, 4.0]


async def test_svc_a_lasting_503_is_a_transient_failure() -> None:
    server, waits = Server((503,) * 4), Waits()
    answer = await client(server, waits).embed(["a"], purpose="document")
    assert answer == EmbedFailed(reason="503 refused 503", transient=True)
    assert len(server.requests) == 4
    assert waits.seconds == [2.0, 4.0, 8.0]


@pytest.mark.parametrize("status", [422, 413])
async def test_svc_a_refusal_is_not_retried(status: int) -> None:
    server, waits = Server((status,)), Waits()
    answer = await client(server, waits).embed(["a"], purpose="document")
    assert answer == EmbedFailed(reason=f"{status} refused {status}", transient=False)
    assert len(server.requests) == 1
    assert waits.seconds == []


async def test_svc_a_failed_batch_stops_the_rest() -> None:
    server = Server((200, 422))
    answer = await client(server).embed(["a"] * 200, purpose="document")
    assert isinstance(answer, EmbedFailed)
    assert len(server.requests) == 2


async def test_svc_a_short_answer_is_a_failure() -> None:
    answer = await client(Server(short=True)).embed(["a", "b"], purpose="document")
    assert isinstance(answer, EmbedFailed)
    assert answer.transient is False
    assert "2 vectors" in answer.reason


@pytest.mark.parametrize(
    "payload",
    [
        [[0.5] * (DIMENSIONS - 1)],
        [["x"] * DIMENSIONS],
        [[True] * DIMENSIONS],
        {"vectors": []},
    ],
)
async def test_svc_a_misshapen_answer_is_a_failure(payload: object) -> None:
    def server(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    answer = await client(server).embed(["a"], purpose="document")
    assert isinstance(answer, EmbedFailed)
    assert answer.transient is False


async def test_svc_a_connection_error_is_retried_then_transient() -> None:
    calls: list[httpx.Request] = []

    def server(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        raise httpx.ConnectError("refused", request=request)

    waits = Waits()
    answer = await client(server, waits).embed(["a"], purpose="document")
    assert isinstance(answer, EmbedFailed)
    assert answer.transient is True
    assert answer.reason.startswith("no connection: ConnectError")
    assert len(calls) == 4
    assert waits.seconds == [2.0, 4.0, 8.0]


async def test_svc_a_timeout_is_retried() -> None:
    attempts = iter([True, False])

    def server(request: httpx.Request) -> httpx.Response:
        if next(attempts):
            raise httpx.ReadTimeout("slow", request=request)
        return httpx.Response(200, json=[[1.0] * DIMENSIONS])

    answer = await client(server).embed(["a"], purpose="query")
    assert isinstance(answer, Embedded)


async def test_svc_the_bearer_header_is_sent_only_with_a_key() -> None:
    server = Server()
    await client(server).embed(["a"], purpose="document")
    await client(server, embedder_key="sk-embed").embed(["a"], purpose="document")
    assert "authorization" not in server.requests[0].headers
    assert server.requests[1].headers["authorization"] == "Bearer sk-embed"


async def test_svc_the_key_never_reaches_a_reason() -> None:
    def server(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text=f"bad token {request.headers['authorization']}")

    answer = await client(server, embedder_key="sk-embed").embed(["a"], purpose="document")
    assert isinstance(answer, EmbedFailed)
    assert "sk-embed" not in answer.reason
    assert answer.reason == "401 bad token Bearer [key]"


def test_svc_embedder_for_is_none_without_an_address() -> None:
    assert embedder_for(ServiceSettings.model_validate(settings_values())) is None
    embedder = embedder_for(configured())
    assert isinstance(embedder, HttpEmbedder)
    assert (embedder.model, embedder.revision) == ("embeddinggemma", "rev-1")


def cosine(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


async def test_svc_the_fake_is_deterministic_and_ranks_shared_words_closer() -> None:
    fake: Embedder = FakeEmbedder()
    texts = ["medical device", "medical devices placed on the market", "cosmetic product"]
    first = await fake.embed(texts, purpose="document")
    second = await FakeEmbedder().embed(texts, purpose="document")
    assert isinstance(first, Embedded)
    assert first == second
    assert (first.model, first.revision) == ("fake", "fake-1")
    query, near, far = first.vectors
    assert all(len(v) == DIMENSIONS for v in first.vectors)
    assert [math.sqrt(sum(x * x for x in v)) for v in first.vectors] == pytest.approx([1.0] * 3)
    assert cosine(query, near) > cosine(query, far)
    assert cosine(query, near) > 0.25


async def test_svc_the_fake_records_calls_and_survives_an_empty_text() -> None:
    fake = FakeEmbedder(dimensions=8)
    answer = await fake.embed(["", "Same", "same"], purpose="query")
    assert isinstance(answer, Embedded)
    assert answer.vectors[1] == answer.vectors[2]
    assert math.isclose(math.fsum(x * x for x in answer.vectors[0]), 1.0)
    assert fake.calls == [(("", "Same", "same"), "query")]


async def test_svc_the_failing_embedder_always_fails() -> None:
    failing: Embedder = FailingEmbedder("down", transient=False)
    assert await failing.embed(["a"], purpose="query") == EmbedFailed(
        reason="down", transient=False
    )
