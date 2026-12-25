"""Loading the record step by step and loading it afresh write the same rows."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from emendrix_service.db import Db
from emendrix_service.db.content import dump_content
from emendrix_service.db.enums import Cadence
from emendrix_service.db.tables import Announced, Base, Change, Delivery, Match, Outbox
from emendrix_service.load.run import LoadCounts
from emendrix_service.notify.run import NotifyCounts, notify
from tests.conftest import NOW
from tests.test_svc_load_run import (
    Json,
    copy_record,
    edit_act_index,
    edit_payload,
    retitle,
    run,
)
from tests.test_svc_load_tables import TABLED, give_table_entries
from tests.test_svc_notify_run import add_watchlist, go_live, notify_settings

pytestmark = pytest.mark.anyio


async def dump(db: Db) -> dict[str, list[tuple[object, ...]]]:
    async with db.transaction() as tx:
        return await dump_content(tx)


async def test_svc_load_incremental_and_rebuilt_loads_are_row_for_row_equal(
    db: Db, tmp_path: Path
) -> None:
    record = copy_record(tmp_path)
    await run(db, record)
    edit_payload(record.changelogs, "garden-rules", "v2", retitle("Bins and compost"))
    assert await run(db, record) == LoadCounts(status="complete", upserted=1)
    incremental = await dump(db)
    assert await run(db, record, rebuild=True) == LoadCounts(status="complete", upserted=3)
    assert await dump(db) == incremental
    assert sum(len(rows) for rows in incremental.values()) == 2 + 3 + 14 + 10


async def test_svc_load_a_catalogue_that_moves_alone_is_followed_without_a_rebuild(
    db: Db, tmp_path: Path
) -> None:
    record = copy_record(tmp_path)
    await run(db, record)
    moved = record.catalogue_path.read_text("utf-8").replace("/acts/", "/law/")
    record.catalogue_path.write_text(moved, "utf-8")
    assert await run(db, record) == LoadCounts(status="complete")
    incremental = await dump(db)
    await run(db, record, rebuild=True)
    assert await dump(db) == incremental
    assert "https://example.org/law/house-rules/v3/" in {row[-1] for row in incremental["events"]}


async def test_svc_load_table_hits_rebuild_row_for_row(db: Db, tmp_path: Path) -> None:
    record = copy_record(tmp_path)
    await run(db, record)
    edit_payload(record.changelogs, *TABLED, give_table_entries)
    assert await run(db, record) == LoadCounts(status="complete", upserted=1)
    incremental = await dump(db)
    assert await run(db, record, rebuild=True) == LoadCounts(status="complete", upserted=3)
    assert await dump(db) == incremental
    assert len(incremental["table_hits"]) == 6


LEDGER: tuple[type[Base], ...] = (Announced, Match, Delivery, Outbox)
"""Everything a notification writes."""

ROW_NOTE = "A stored sentence naming one table row."


def index_rows(edit: Callable[[Json], object]) -> Callable[[Json], None]:
    """Apply `edit` to every provision row of an act index."""

    def over(index: Json) -> None:
        provisions = index["provisions"]
        assert isinstance(provisions, dict)
        for rows in provisions.values():
            for row in rows:
                edit(row)

    return over


async def ledger(db: Db) -> dict[str, list[tuple[object, ...]]]:
    async with db.transaction() as tx:
        return {
            table.__name__: sorted(
                (tuple(row) for row in await tx.execute(select(*table.__table__.columns))), key=repr
            )
            for table in LEDGER
        }


async def row_notes(db: Db) -> set[str]:
    async with db.transaction() as tx:
        return set(await tx.scalars(select(Change.row_note)))


async def test_svc_load_a_rebuild_fills_the_row_sentence_and_announces_nothing(
    db: Db, tmp_path: Path
) -> None:
    record = copy_record(tmp_path)
    for act in ("garden-rules", "house-rules"):
        edit_act_index(record.changelogs, act, index_rows(lambda row: row.pop("row_note")))
    await add_watchlist(db, "instant@example.org", cadence=Cadence.INSTANT)
    await add_watchlist(db, "weekly@example.org")
    await go_live(db, record)
    settings = notify_settings(record)
    await notify(db, settings, NOW - timedelta(days=1))
    assert await row_notes(db) == {""}, "an index written before the field states no sentence"
    before = await ledger(db)
    assert all(before.values()), "every table holds a row a rebuild could have added to"

    for act in ("garden-rules", "house-rules"):
        edit_act_index(
            record.changelogs, act, index_rows(lambda row: row.update(row_note=ROW_NOTE))
        )
    assert (await run(db, record)).upserted == 0
    assert await row_notes(db) == {""}, "no payload moved, so no event is read again"
    assert await run(db, record, rebuild=True) == LoadCounts(status="complete", upserted=3)
    assert await row_notes(db) == {ROW_NOTE}
    assert await notify(db, settings, NOW) == NotifyCounts()
    assert await ledger(db) == before
