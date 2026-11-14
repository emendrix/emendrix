"""Embedding is resumable, bounded and keyed by digest, model and revision; without it the
keyword half is still whole."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import select

from emendrix_record.record import Record
from emendrix_service.clock import FixedClock
from emendrix_service.db import Db
from emendrix_service.db.tables import ChangeDoc, Embedding, SearchText, Tree
from emendrix_service.load.run import load
from emendrix_service.search.embedder import Embedder
from emendrix_service.search.fake import FailingEmbedder, FakeEmbedder
from emendrix_service.search.index import IndexCounts, index_once
from emendrix_service.settings import ServiceSettings
from tests.conftest import NOW
from tests.search_store import DOCUMENTS, TEXTS, configured, sizes

pytestmark = pytest.mark.anyio


async def index(
    settings: ServiceSettings, db: Db, embedder: Embedder, *, limit: int | None = None
) -> IndexCounts:
    return await index_once(settings, db, FixedClock(NOW), embedder, embed_limit=limit)


async def test_svc_search_every_document_digest_is_embedded_once(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    store = configured(settings, tmp_path)
    embedder = FakeEmbedder()
    counts = await index(store, db, embedder)
    assert (counts.embedded, counts.left, counts.failed) == (DOCUMENTS, 0, 0)
    sent = [text for texts, _ in embedder.calls for text in texts]
    assert len(sent) == len(set(sent)) == DOCUMENTS
    assert {purpose for _, purpose in embedder.calls} == {"document"}
    async with db.transaction() as tx:
        wanted = (
            await tx.execute(
                select(SearchText.comparison_text)
                .join(Tree, Tree.digest == SearchText.digest)
                .where(Tree.document)
            )
        ).scalars()
        rows = (await tx.execute(select(Embedding.model, Embedding.revision))).all()
    assert set(sent) == set(wanted)
    assert set(rows) == {("fake", "fake-1")}
    again = await index(store, db, embedder)
    assert (again.embedded, again.left) == (0, 0)
    assert len(embedder.calls) == 1


async def test_svc_search_a_transient_failure_keeps_the_keyword_half_and_counts_the_rest(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    store = configured(settings, tmp_path)
    failing = FailingEmbedder(transient=True)
    counts = await index(store, db, failing)
    assert counts.status == "complete"
    assert (counts.embedded, counts.left, counts.failed, failing.calls) == (0, DOCUMENTS, 0, 1)
    assert counts.embed_failure == "the embedder did not answer"
    found = await sizes(db)
    assert (found["texts"], found["versions"], found["embeddings"]) == (TEXTS, 3, 0)
    resumed = await index(store, db, FakeEmbedder())
    assert (resumed.versions_added, resumed.embedded, resumed.left) == (0, DOCUMENTS, 0)


async def test_svc_search_a_refusal_counts_the_batch_and_moves_on(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    store = configured(settings, tmp_path)
    counts = await index(store, db, FailingEmbedder("422 too long", transient=False))
    assert (counts.embedded, counts.left, counts.failed) == (0, 0, DOCUMENTS)
    assert counts.embed_failure == "422 too long"


async def test_svc_search_an_embed_limit_bounds_the_run(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    store = configured(settings, tmp_path)
    embedder = FakeEmbedder()
    counts = await index(store, db, embedder, limit=2)
    assert (counts.embedded, counts.left) == (2, DOCUMENTS - 2)
    assert [len(texts) for texts, _ in embedder.calls] == [2]
    rest = await index(store, db, embedder)
    assert (rest.embedded, rest.left) == (DOCUMENTS - 2, 0)


async def test_svc_search_a_new_revision_embeds_again_beside_the_old(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    store = configured(settings, tmp_path)
    await index(store, db, FakeEmbedder())
    counts = await index(store, db, FakeEmbedder(revision="fake-2"))
    assert counts.embedded == DOCUMENTS
    async with db.transaction() as tx:
        rows = (await tx.execute(select(Embedding.revision))).scalars().all()
    assert sorted(set(rows)) == ["fake-1", "fake-2"]
    assert len(rows) == 2 * DOCUMENTS


async def test_svc_search_without_an_embedder_the_missing_vectors_are_counted(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    store = configured(settings, tmp_path)
    counts = await index_once(store, db, FixedClock(NOW), None)
    assert (counts.embedded, counts.left, counts.failed) == (0, DOCUMENTS, 0)


async def test_svc_search_change_documents_are_embedded_beside_provisions(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    store = configured(settings, tmp_path)
    assert store.changelogs is not None and store.catalogue is not None
    await load(db, Record(store.changelogs, store.catalogue), clock=FixedClock(NOW))
    embedder = FakeEmbedder()
    counts = await index(store, db, embedder)
    async with db.transaction() as tx:
        docs = (await tx.execute(select(ChangeDoc.doc).where(ChangeDoc.doc != ""))).scalars()
        distinct = set(docs)
    assert counts.change_docs == 14
    assert counts.embedded == DOCUMENTS + len(distinct)
    assert distinct <= {text for texts, _ in embedder.calls for text in texts}
