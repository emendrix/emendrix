"""Embedders for tests: a deterministic one and one that never answers.

`FakeEmbedder` makes a vector from the text's lower-cased words alone: each word is hashed with
SHA-256 into a few signed positions, the positions are summed and the sum is normalised. Texts
that share words therefore point closer together than texts that share none, which is enough
for a ranking test to mean something, and the same text gives the same vector in every run and
every process. It knows nothing of meaning, so a test may not read more into it than shared
words. `FailingEmbedder` stands for an embedder that did not answer, for the keyword-only paths.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence
from typing import Final

from emendrix_service.search.embedder import DIMENSIONS, Embedded, EmbedFailed, Purpose

__all__ = ["FailingEmbedder", "FakeEmbedder"]

WORD: Final = re.compile(r"\w+")

POSITIONS: Final = 8
"""Signed positions per word: enough that two different words rarely cancel each other out."""


def _vector(text: str, dimensions: int) -> tuple[float, ...]:
    sums = [0.0] * dimensions
    for word in WORD.findall(text.lower()):
        digest = hashlib.sha256(word.encode("utf-8")).digest()
        for n in range(POSITIONS):
            chunk = int.from_bytes(digest[3 * n : 3 * n + 3], "big")
            sums[(chunk >> 1) % dimensions] += 1.0 if chunk & 1 else -1.0
    length = math.sqrt(math.fsum(x * x for x in sums))
    if length == 0.0:
        sums[0], length = 1.0, 1.0
    return tuple(x / length for x in sums)


class FakeEmbedder:
    """An `Embedder` that hashes words, records every call and never fails."""

    def __init__(
        self, *, model: str = "fake", revision: str = "fake-1", dimensions: int = DIMENSIONS
    ) -> None:
        self._model = model
        self._revision = revision
        self._dimensions = dimensions
        self.calls: list[tuple[tuple[str, ...], Purpose]] = []

    @property
    def model(self) -> str:
        return self._model

    @property
    def revision(self) -> str:
        return self._revision

    async def embed(self, texts: Sequence[str], *, purpose: Purpose) -> Embedded | EmbedFailed:
        self.calls.append((tuple(texts), purpose))
        vectors = tuple(_vector(text, self._dimensions) for text in texts)
        return Embedded(vectors=vectors, model=self._model, revision=self._revision)


class FailingEmbedder:
    """An `Embedder` that answers every call with the same failure."""

    def __init__(
        self,
        reason: str = "the embedder did not answer",
        transient: bool = True,
        *,
        model: str = "fake",
        revision: str = "fake-1",
    ) -> None:
        self._failed = EmbedFailed(reason=reason, transient=transient)
        self._model = model
        self._revision = revision
        self.calls = 0

    @property
    def model(self) -> str:
        return self._model

    @property
    def revision(self) -> str:
        return self._revision

    async def embed(self, texts: Sequence[str], *, purpose: Purpose) -> Embedded | EmbedFailed:
        self.calls += 1
        return self._failed
