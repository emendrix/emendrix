"""One index run: the text store and the record into `search`, then vectors for what is new.

The keyword half (versions, units, trees, texts, anchors, pages, change documents) is written in
one transaction under the index's own advisory lock, so two runs never interleave and a reader
sees either the run before or this one. Embedding comes after it, in a transaction per batch,
so a long embed holds no lock and a run that stops keeps every vector it was given. With no
embedder, or one that fails, the keyword half is still complete and the missing vectors are
counted. The same run, in the keyword half's transaction, purges the query log of days older than
`RETENTION_DAYS` and the usage counts of days older than `USAGE_RETENTION_DAYS`, and leaves one
row in `search.runs`.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from emendrix_record.reads import Unavailable
from emendrix_record.record import Record
from emendrix_record.texts import MARKER_FILE, TextShelf
from emendrix_service.clock import Clock
from emendrix_service.db import Db
from emendrix_service.db import search_write as store
from emendrix_service.db.usage_log import purge_usage
from emendrix_service.search.embedder import Embedder
from emendrix_service.search.index_changes import index_changes
from emendrix_service.search.index_embed import EmbedTally, index_embeddings
from emendrix_service.search.index_store import index_pages, index_store
from emendrix_service.settings import ServiceSettings

__all__ = ["RETENTION_DAYS", "USAGE_RETENTION_DAYS", "IndexCounts", "index_once"]

RETENTION_DAYS: Final = 90
"""How long a logged query is kept, counted in whole UTC days."""

USAGE_RETENTION_DAYS: Final = 400
"""How long a usage count is kept, in whole UTC days: over a year, for a year-on-year reading."""


class IndexCounts(BaseModel):
    """How one index run ended, and what it did."""

    model_config = ConfigDict(frozen=True)

    status: Literal["complete", "failed"] = Field(description="Whether the keyword half committed.")
    reason: str | None = Field(default=None, description="Why a failed run wrote nothing.")
    versions_added: int = Field(default=0, ge=0, description="Stored versions newly indexed.")
    trees_added: int = Field(default=0, ge=0, description="Unit trees newly stored.")
    texts_added: int = Field(default=0, ge=0, description="Comparison texts newly stored.")
    undated_acts: int = Field(
        default=0, ge=0, description="Acts with no readable versions.json: no dates, no anchors."
    )
    unreadable: int = Field(default=0, ge=0, description="Stored versions that could not be read.")
    pages: int = Field(default=0, ge=0, description="Page addresses written from the catalogue.")
    unread_catalogue: int = Field(
        default=0, ge=0, description="1 when the catalogue could not be read; pages were kept."
    )
    change_docs: int = Field(default=0, ge=0, description="Change documents built.")
    skipped_changes: int = Field(
        default=0, ge=0, description="Events whose payload was not the one loaded; tried again."
    )
    embedded: int = Field(default=0, ge=0, description="Texts given a vector.")
    left: int = Field(default=0, ge=0, description="Texts still without a vector.")
    failed: int = Field(default=0, ge=0, description="Texts the embedder refused this run.")
    embed_failure: str | None = Field(default=None, description="The embedder's last refusal.")
    truncated: int = Field(
        default=0, ge=0, description="New documents over the budget, embedded from their opening."
    )
    purged_queries: int = Field(default=0, ge=0, description="Logged queries past retention.")
    purged_usage: int = Field(default=0, ge=0, description="Usage counts past retention.")


async def _keyword_half(
    db: Db,
    shelf: TextShelf,
    record: Record,
    *,
    purge_before: date,
    usage_before: date,
    rebuild: bool,
    act: tuple[str, str] | None,
) -> IndexCounts:
    async with db.transaction() as tx:
        await store.lock_search(tx)
        if rebuild:
            await store.truncate_search(tx)
        stored = await index_store(tx, shelf, act)
        catalogue = record.catalogue()
        pages = None if isinstance(catalogue, Unavailable) else await index_pages(tx, catalogue)
        changes = await index_changes(tx, record, act)
        purged = await store.purge_queries(tx, purge_before)
        purged_usage = await purge_usage(tx, usage_before)
    return IndexCounts(
        status="complete",
        **stored.model_dump(),
        **changes.model_dump(),
        pages=pages or 0,
        unread_catalogue=int(pages is None),
        purged_queries=purged,
        purged_usage=purged_usage,
    )


async def _unembedded(db: Db, settings: ServiceSettings) -> EmbedTally:
    """With no embedder, how many texts lack a vector under the configured model."""
    async with db.transaction() as tx:
        left = await store.missing_count(
            tx, settings.embedder_model, settings.embedder_revision or ""
        )
    return EmbedTally(left=left)


async def index_once(
    settings: ServiceSettings,
    db: Db,
    clock: Clock,
    embedder: Embedder | None,
    *,
    rebuild: bool = False,
    act: tuple[str, str] | None = None,
    embed_limit: int | None = None,
) -> IndexCounts:
    """One run over the text store and the record the settings name.

    `rebuild` empties `search` first, except the query log, the usage counts and the run
    history; `act` limits the store and the record to one `(corpus, key)`; `embed_limit` bounds
    the texts sent to the embedder. A store without its marker fails the run with nothing written.
    """
    if settings.text_store is None or settings.changelogs is None:
        return IndexCounts(status="failed", reason="the text store or the changelogs is not set")
    if not (settings.text_store / MARKER_FILE).is_file():
        reason = f"{settings.text_store} is not a text store: it carries no {MARKER_FILE}"
        return IndexCounts(status="failed", reason=reason)
    shelf = TextShelf(settings.text_store)
    record = Record(settings.changelogs, settings.catalogue)
    async with db.transaction() as tx:
        run_id = await store.start_run(tx, clock.now())
    today = clock.now().date()
    keyword = await _keyword_half(
        db,
        shelf,
        record,
        purge_before=today - timedelta(days=RETENTION_DAYS),
        usage_before=today - timedelta(days=USAGE_RETENTION_DAYS),
        rebuild=rebuild,
        act=act,
    )
    if embedder is None:
        embedded = await _unembedded(db, settings)
    else:
        embedded = await index_embeddings(db, embedder, limit=embed_limit)
    result = keyword.model_copy(
        update={
            "embedded": embedded.embedded,
            "left": embedded.left,
            "failed": embedded.failed,
            "embed_failure": embedded.reason,
        }
    )
    async with db.transaction() as tx:
        await store.finish_run(tx, run_id, result.model_dump(mode="json"), clock.now())
    return result
