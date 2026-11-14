"""Vectors for every document text that has none under the embedder's model and revision.

Texts are taken in digest order, a batch at a time, and each batch's vectors are committed in a
transaction of their own, so a run that stops keeps what it embedded and the next one carries
on where it left off. A transient failure (the embedder starting, out of memory, unreachable)
ends embedding for the run; any other failure counts the batch as failed and moves past it, and
the next run asks for it again.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from emendrix_service.db import Db
from emendrix_service.db import search_write as store
from emendrix_service.search.embedder import BATCH, Embedder, EmbedFailed

__all__ = ["EmbedTally", "index_embeddings"]


class EmbedTally(BaseModel):
    """What one pass embedded, what it left for the next run, and what was refused."""

    model_config = ConfigDict(frozen=True)

    embedded: int = 0
    left: int = 0
    failed: int = 0
    reason: str | None = None


async def index_embeddings(db: Db, embedder: Embedder, *, limit: int | None) -> EmbedTally:
    """Embed at most `limit` texts lacking a vector, or every one when `limit` is `None`."""
    model, revision = embedder.model, embedder.revision
    async with db.transaction() as tx:
        wanted = await store.missing_count(tx, model, revision)
    budget = wanted if limit is None else min(limit, wanted)
    embedded = failed = 0
    after = ""
    reason: str | None = None
    while embedded + failed < budget:
        size = min(BATCH, budget - embedded - failed)
        async with db.transaction() as tx:
            batch = await store.missing_texts(tx, model, revision, after=after, limit=size)
        if not batch:
            break
        answer = await embedder.embed([item.text for item in batch], purpose="document")
        if isinstance(answer, EmbedFailed):
            reason = answer.reason
            if answer.transient:
                break
            failed += len(batch)
        else:
            pairs = [(item.digest, v) for item, v in zip(batch, answer.vectors, strict=True)]
            async with db.transaction() as tx:
                await store.insert_embeddings(tx, answer.model, answer.revision, pairs)
            embedded += len(batch)
        after = batch[-1].digest
    return EmbedTally(
        embedded=embedded, left=wanted - embedded - failed, failed=failed, reason=reason
    )
