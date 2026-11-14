"""Change documents follow the loaded record: built once, rebuilt when a payload moves, and
gone with their event."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import select

from emendrix_service.clock import FixedClock
from emendrix_service.db import Db
from emendrix_service.db.content import delete_events
from emendrix_service.db.tables import ChangeDoc
from emendrix_service.search.chunks import sha256_hex
from emendrix_service.search.index import IndexCounts, index_once
from emendrix_service.search.index_changes import change_doc
from emendrix_service.settings import ServiceSettings
from tests.conftest import NOW
from tests.search_store import sizes, write_store
from tests.test_svc_load_run import CountingRecord, copy_record, edit_payload, retitle
from tests.test_svc_load_run import run as load

pytestmark = pytest.mark.anyio

V3 = "toy/house-rules@v3"


def pointed(settings: ServiceSettings, record: CountingRecord, root: Path) -> ServiceSettings:
    return settings.model_copy(
        update={
            "text_store": write_store(root),
            "changelogs": record.changelogs,
            "catalogue": record.catalogue_path,
        }
    )


async def index(settings: ServiceSettings, db: Db) -> IndexCounts:
    return await index_once(settings, db, FixedClock(NOW), None)


async def docs(db: Db, event_key: str) -> dict[str, ChangeDoc]:
    async with db.transaction() as tx:
        rows = (await tx.execute(select(ChangeDoc).where(ChangeDoc.event_key == event_key))).all()
    return {f"{doc.location}#{doc.occurrence}": doc for (doc,) in rows}


def test_svc_search_a_change_doc_is_heading_sentences_and_side_cut_at_the_budget() -> None:
    assert change_doc("Bins", ("They moved.", ""), "The bins go out.") == (
        "Bins\n\nThey moved.\n\nThe bins go out."
    )
    assert change_doc(None, (), "   ") == ""
    assert len(change_doc("H", (), "z" * 10_000)) == 7_200


async def test_svc_search_every_loaded_change_gets_one_document_once(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    record = copy_record(tmp_path)
    await load(db, record)
    configured = pointed(settings, record, tmp_path)
    counts = await index(configured, db)
    assert (counts.change_docs, counts.skipped_changes) == (14, 0)
    house = await docs(db, "toy/house-rules@v2")
    deleted, inserted = house["AR 3#1"], house["AR 4#1"]
    assert "Guests staying more than three" in deleted.doc
    assert "Parcels left in the hallway" in inserted.doc
    assert deleted.digest == sha256_hex(deleted.doc)
    assert (deleted.corpus, deleted.act_key, deleted.version) == ("toy", "house-rules", "v2")
    again = await index(configured, db)
    assert (again.change_docs, again.skipped_changes) == (0, 0)
    assert (await sizes(db))["change_docs"] == 14


async def test_svc_search_a_moved_payload_hash_rebuilds_its_event(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    record = copy_record(tmp_path)
    await load(db, record)
    configured = pointed(settings, record, tmp_path)
    await index(configured, db)
    edit_payload(record.changelogs, "house-rules", "v3", retitle("Bins and recycling"))
    await load(db, record)
    counts = await index(configured, db)
    assert counts.change_docs == len(await docs(db, V3)) == 5
    rebuilt = await docs(db, V3)
    assert rebuilt["AR 2#1"].doc.startswith("Bins and recycling")
    assert len({doc.event_sha256 for doc in rebuilt.values()}) == 1


async def test_svc_search_a_payload_rewritten_after_the_load_is_skipped_until_loaded(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    record = copy_record(tmp_path)
    await load(db, record)
    edit_payload(record.changelogs, "house-rules", "v3", retitle("Bins and recycling"))
    configured = pointed(settings, record, tmp_path)
    counts = await index(configured, db)
    assert (counts.change_docs, counts.skipped_changes) == (9, 1)
    assert await docs(db, V3) == {}
    await load(db, record)
    after = await index(configured, db)
    assert (after.change_docs, after.skipped_changes) == (5, 0)


async def test_svc_search_a_removed_event_takes_its_documents(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    record = copy_record(tmp_path)
    await load(db, record)
    await index(pointed(settings, record, tmp_path), db)
    async with db.transaction() as tx:
        await delete_events(tx, [V3])
    assert await docs(db, V3) == {}
    assert (await sizes(db))["change_docs"] == 9
