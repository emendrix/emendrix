"""The embedder client: the one module of the member that connects to an embedding server.

`HttpEmbedder` speaks to the server at the embedder's base address from the settings, in one of
two dialects:

- `c1`: `POST <base>/embed` with `inputs`, `prompt_name` (`Document` or `SearchQuery`),
  `normalize` and `truncate`, answered by a JSON list holding one vector per input, in order;
- `openai`: `POST <base>/v1/embeddings` with `model` and `input`, answered by `data`, a list of
  objects carrying `embedding` and `index`. That API has no prompt names, so the client writes
  the same prompt the `c1` server would apply in front of each text, and normalises each vector
  itself so that cosine distance means the same under either dialect.

Texts go in batches of at most `BATCH`. Every outcome is a value:

- every batch answered with the right number of `DIMENSIONS`-float vectors: `Embedded`;
- a 503, a connection that fails or a request that times out: retried, waiting
  `first_wait * 2**n` seconds before retry `n + 1`; still failing after the last attempt, a
  transient `EmbedFailed`;
- any other refusal (422 for a bad request, 413 for a text too long) or an answer of the wrong
  shape: an `EmbedFailed` at once, never retried, transient only for a server error.

A reason keeps the status and a short text of the answer on one line, with the key removed.
"""

from __future__ import annotations

import math
from collections.abc import Awaitable, Callable, Sequence
from typing import Final, Literal, Protocol

import anyio
import httpx
from pydantic import BaseModel, ConfigDict

from emendrix_service.settings import ServiceSettings

__all__ = [
    "BATCH",
    "DIMENSIONS",
    "PREFIXES",
    "PROMPT_NAMES",
    "TIMEOUT",
    "EmbedFailed",
    "Embedded",
    "Embedder",
    "HttpEmbedder",
    "Purpose",
    "embedder_for",
]

Purpose = Literal["document", "query"]
"""What a text is: a document to be found, or a query looking for one."""

DIMENSIONS: Final = 768
BATCH: Final = 64
"""The most inputs the `c1` server accepts in one request."""

TIMEOUT: Final = 60.0
"""Seconds one request may take, connecting included."""

RETRIED: Final = frozenset({503})
"""The statuses that mean "not now": out of memory, or a batcher still starting or stopped."""

REASON_LENGTH: Final = 300

PROMPT_NAMES: Final[dict[Purpose, str]] = {"document": "Document", "query": "SearchQuery"}
PREFIXES: Final[dict[Purpose, str]] = {
    "document": "title: none | text: ",
    "query": "task: search result | query: ",
}
"""The prompts the `c1` server applies for each prompt name, written by hand for `openai`."""

Sleep = Callable[[float], Awaitable[None]]


class Embedded(BaseModel):
    """One vector per input text, in input order, with the model and revision that made them."""

    model_config = ConfigDict(frozen=True)

    vectors: tuple[tuple[float, ...], ...]
    model: str
    revision: str


class EmbedFailed(BaseModel):
    """Why no vectors came back, and whether asking again later may help."""

    model_config = ConfigDict(frozen=True)

    reason: str
    transient: bool


class Embedder(Protocol):
    """Anything that turns texts into vectors, filed under a model and a revision."""

    @property
    def model(self) -> str: ...

    @property
    def revision(self) -> str: ...

    async def embed(self, texts: Sequence[str], *, purpose: Purpose) -> Embedded | EmbedFailed:
        """One vector per text, in order, or why there are none."""
        ...


def _shorten(text: str, secret: str | None) -> str:
    line = " ".join(text.split())
    if secret:
        line = line.replace(secret, "[key]")
    return line[:REASON_LENGTH]


def _vector(raw: object) -> tuple[float, ...] | None:
    if not isinstance(raw, list) or len(raw) != DIMENSIONS:
        return None
    if not all(isinstance(x, int | float) and not isinstance(x, bool) for x in raw):
        return None
    values = tuple(float(x) for x in raw)
    return values if all(math.isfinite(x) for x in values) else None


def _normalised(vector: tuple[float, ...]) -> tuple[float, ...] | None:
    length = math.sqrt(math.fsum(x * x for x in vector))
    return tuple(x / length for x in vector) if length > 0.0 else None


class HttpEmbedder:
    """An `Embedder` over the server the settings name."""

    def __init__(
        self,
        settings: ServiceSettings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        attempts: int = 4,
        first_wait: float = 2.0,
        sleep: Sleep = anyio.sleep,
    ) -> None:
        if settings.embedder_url is None or settings.embedder_revision is None:
            raise ValueError("an HttpEmbedder needs the embedder's address and revision")
        if attempts < 1:
            raise ValueError("at least one attempt")
        self._base = settings.embedder_url
        self._api = settings.embedder_api
        self._model = settings.embedder_model
        self._revision = settings.embedder_revision
        key = settings.embedder_key
        self._key = key.get_secret_value() if key is not None else None
        self._transport = transport
        self._attempts = attempts
        self._first_wait = first_wait
        self._sleep = sleep

    @property
    def model(self) -> str:
        return self._model

    @property
    def revision(self) -> str:
        return self._revision

    async def embed(self, texts: Sequence[str], *, purpose: Purpose) -> Embedded | EmbedFailed:
        vectors: list[tuple[float, ...]] = []
        if texts:
            headers = {"Authorization": f"Bearer {self._key}"} if self._key else {}
            async with httpx.AsyncClient(
                transport=self._transport, timeout=TIMEOUT, headers=headers
            ) as client:
                for start in range(0, len(texts), BATCH):
                    batch = list(texts[start : start + BATCH])
                    answer = await self._batch(client, batch, purpose)
                    if isinstance(answer, EmbedFailed):
                        return answer
                    vectors.extend(answer)
        return Embedded(vectors=tuple(vectors), model=self._model, revision=self._revision)

    async def _batch(
        self, client: httpx.AsyncClient, batch: list[str], purpose: Purpose
    ) -> list[tuple[float, ...]] | EmbedFailed:
        answer: list[tuple[float, ...]] | EmbedFailed = EmbedFailed(
            reason="no attempt was made", transient=True
        )
        for attempt in range(self._attempts):
            if attempt:
                await self._sleep(self._first_wait * 2 ** (attempt - 1))
            answer, again = await self._once(client, batch, purpose)
            if not again:
                return answer
        return answer

    async def _once(
        self, client: httpx.AsyncClient, batch: list[str], purpose: Purpose
    ) -> tuple[list[tuple[float, ...]] | EmbedFailed, bool]:
        """One request's outcome, and whether it is worth asking again."""
        if self._api == "c1":
            url = f"{self._base}/embed"
            body: dict[str, object] = {
                "inputs": batch,
                "prompt_name": PROMPT_NAMES[purpose],
                "normalize": True,
                "truncate": True,
            }
        else:
            url = f"{self._base}/v1/embeddings"
            body = {"model": self._model, "input": [PREFIXES[purpose] + t for t in batch]}
        try:
            response = await client.post(url, json=body)
        except httpx.TimeoutException as error:
            return EmbedFailed(reason=f"timed out: {type(error).__name__}", transient=True), True
        except httpx.TransportError as error:
            reason = _shorten(f"no connection: {type(error).__name__}: {error}", self._key)
            return EmbedFailed(reason=reason, transient=True), True
        if response.status_code != 200:
            reason = _shorten(f"{response.status_code} {response.text}", self._key)
            failed = EmbedFailed(reason=reason, transient=response.status_code >= 500)
            return failed, response.status_code in RETRIED
        return self._read(response, len(batch)), False

    def _read(self, response: httpx.Response, count: int) -> list[tuple[float, ...]] | EmbedFailed:
        try:
            payload: object = response.json()
        except ValueError:
            return EmbedFailed(reason="200 an answer that is not JSON", transient=False)
        raws = self._raw_vectors(payload)
        if raws is None or len(raws) != count:
            return EmbedFailed(
                reason=f"200 an answer not of {count} vectors in the expected shape",
                transient=False,
            )
        vectors: list[tuple[float, ...]] = []
        for raw in raws:
            vector = _vector(raw)
            if vector is not None and self._api == "openai":
                vector = _normalised(vector)
            if vector is None:
                return EmbedFailed(
                    reason=f"200 a vector that is not {DIMENSIONS} finite numbers",
                    transient=False,
                )
            vectors.append(vector)
        return vectors

    def _raw_vectors(self, payload: object) -> list[object] | None:
        if self._api == "c1":
            return list(payload) if isinstance(payload, list) else None
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, list):
            return None
        indexed: dict[int, object] = {}
        for item in data:
            if not isinstance(item, dict) or not isinstance(item.get("index"), int):
                return None
            indexed[item["index"]] = item.get("embedding")
        if sorted(indexed) != list(range(len(data))):
            return None
        return [indexed[n] for n in range(len(data))]


def embedder_for(settings: ServiceSettings) -> Embedder | None:
    """The configured embedder, or `None` when no address is set and search is keyword-only."""
    if settings.embedder_url is None:
        return None
    return HttpEmbedder(settings)
