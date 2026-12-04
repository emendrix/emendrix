"""An index run fills the keyword tables from the text store, once, and keeps the query log."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from emendrix_service.clock import FixedClock
from emendrix_service.db import Db
from emendrix_service.db.tables import Anchor, IndexRun, LoggedQuery, Page, Tree, Unit, Version
from emendrix_service.search.index import IndexCounts, index_once
from emendrix_service.settings import ServiceSettings
from tests.conftest import NOW
from tests.search_store import (
    TEXTS,
    TREE_ROWS,
    TREES,
    UNITS,
    configured,
    sizes,
    write_versions,
)

pytestmark = pytest.mark.anyio


async def run(settings: ServiceSettings, db: Db, *, rebuild: bool = False) -> IndexCounts:
    return await index_once(settings, db, FixedClock(NOW), None, rebuild=rebuild)


async def test_svc_search_a_first_run_fills_every_keyword_table(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    configured_settings = configured(settings, tmp_path)
    counts = await run(configured_settings, db)
    assert counts.status == "complete"
    assert (counts.versions_added, counts.trees_added, counts.texts_added) == (3, TREES, TEXTS)
    assert (counts.undated_acts, counts.unreadable, counts.truncated) == (1, 1, 1)
    assert (counts.pages, counts.unread_catalogue) == (12, 0)
    assert (counts.embedded, counts.left) == (0, 8)
    found = await sizes(db)
    assert found == {
        "versions": 3,
        "units": UNITS,
        "trees": TREE_ROWS,
        "texts": TEXTS,
        "verbatim": TEXTS,
        "anchors": 4,
        "pages": 12,
        "change_docs": 0,
        "embeddings": 0,
        "queries": 0,
        "runs": 1,
        "usage": 0,
    }
    async with db.transaction() as tx:
        run_row = (await tx.execute(select(IndexRun))).scalar_one()
        anchor = await tx.get_one(Anchor, ("toy", "house-rules", "AN I"))
        page = await tx.get_one(Page, ("toy", "house-rules", ""))
        documents = (await tx.execute(select(Tree.location).where(Tree.document))).scalars()
        depths = {
            location: depth
            for location, depth in await tx.execute(select(Tree.location, Tree.depth))
        }
    assert (run_row.started_at, run_row.finished_at, run_row.counts["versions_added"]) == (
        NOW,
        NOW,
        3,
    )
    assert anchor.fragment == "anx_I"
    assert page.url == "https://example.org/acts/house-rules/"
    assert "AN I" not in set(documents)
    assert (depths["AN I"], depths["AN I PT 2"]) == (0, 1)


async def test_svc_search_a_second_run_adds_nothing(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    configured_settings = configured(settings, tmp_path)
    await run(configured_settings, db)
    first = await sizes(db)
    again = await run(configured_settings, db)
    assert (again.versions_added, again.trees_added, again.texts_added, again.embedded) == (
        0,
        0,
        0,
        0,
    )
    assert again.unreadable == 1
    assert await sizes(db) == {**first, "runs": 2}


async def test_svc_search_an_unchanged_unit_is_one_tree_across_versions(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    await run(configured(settings, tmp_path), db)
    async with db.transaction() as tx:
        rows = (
            await tx.execute(
                select(Unit.version, Unit.tree_key).where(
                    Unit.act_key == "house-rules", Unit.unit == "AR 2"
                )
            )
        ).all()
        ar1 = (
            await tx.execute(
                select(Unit.tree_key).where(Unit.act_key == "house-rules", Unit.unit == "AR 1")
            )
        ).scalars()
    assert [version for version, _ in sorted(rows)] == ["v2", "v3"]
    assert len({key for _, key in rows}) == 1
    assert len(set(ar1)) == 2


async def test_svc_search_current_is_the_latest_dated_version(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    configured_settings = configured(settings, tmp_path)
    await run(configured_settings, db)

    async def current() -> dict[tuple[str, str], tuple[date | None, bool]]:
        async with db.transaction() as tx:
            rows = await tx.execute(
                select(Version.act_key, Version.version, Version.version_date, Version.current)
            )
            return {(act, version): (day, flag) for act, version, day, flag in rows}

    assert await current() == {
        ("garden-rules", "v2"): (None, True),
        ("house-rules", "v2"): (date(2026, 1, 1), False),
        ("house-rules", "v3"): (date(2026, 3, 1), True),
    }
    assert configured_settings.text_store is not None
    write_versions(
        configured_settings.text_store,
        "toy",
        "house-rules",
        {"v2": date(2026, 5, 1), "v3": date(2026, 3, 1)},
        {"AR 1": "art_1"},
    )
    await run(configured_settings, db)
    moved = await current()
    assert moved[("house-rules", "v2")] == (date(2026, 5, 1), True)
    assert moved[("house-rules", "v3")] == (date(2026, 3, 1), False)
    assert (await sizes(db))["anchors"] == 1


async def test_svc_search_the_corrupt_version_is_counted_and_skipped(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    counts = await run(configured(settings, tmp_path), db)
    assert counts.unreadable == 1
    async with db.transaction() as tx:
        garden = (
            await tx.execute(select(Version.version).where(Version.act_key == "garden-rules"))
        ).scalars()
    assert list(garden) == ["v2"]


async def test_svc_search_one_act_indexes_only_that_act(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    configured_settings = configured(settings, tmp_path)
    counts = await index_once(
        configured_settings, db, FixedClock(NOW), None, act=("toy", "garden-rules")
    )
    assert (counts.versions_added, counts.unreadable, counts.undated_acts) == (1, 1, 1)


async def test_svc_search_a_rebuild_keeps_the_query_log_and_purges_old_days(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    configured_settings = configured(settings, tmp_path)
    await run(configured_settings, db)
    today = NOW.date()
    async with db.transaction() as tx:
        for day in (today - timedelta(days=91), today - timedelta(days=90), today):
            tx.add(LoggedQuery(day=day, surface="api", kind="provisions", query="bins", results=1))
    counts = await run(configured_settings, db, rebuild=True)
    assert (counts.versions_added, counts.trees_added, counts.purged_queries) == (3, TREES, 1)
    found = await sizes(db)
    assert (found["queries"], found["versions"], found["runs"]) == (2, 3, 2)


async def test_svc_search_a_missing_store_fails_with_nothing_written(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    configured_settings = configured(settings, tmp_path)
    assert configured_settings.text_store is not None
    (configured_settings.text_store / ".emendrix-texts").unlink()
    counts = await run(configured_settings, db)
    assert counts.status == "failed"
    assert counts.reason is not None and "not a text store" in counts.reason
    assert set((await sizes(db)).values()) == {0}
