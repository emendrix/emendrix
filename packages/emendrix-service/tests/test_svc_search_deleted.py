"""A unit a version's source marks as deleted: answered as deleted, never with its old text."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from emendrix_record.record import Record
from emendrix_record.texts import ShelfDeletion
from emendrix_service import DISCLAIMER
from emendrix_service.app import create_search_app
from emendrix_service.clock import FixedClock
from emendrix_service.db import Db
from emendrix_service.db.search_deleted import deleted_unit
from emendrix_service.load.run import load
from emendrix_service.search.fake import FakeEmbedder
from emendrix_service.search.index import index_once
from emendrix_service.search.models import Deletion, ProvisionText
from emendrix_service.search.query import search_provisions
from emendrix_service.search.text import provision_text
from emendrix_service.settings import ServiceSettings
from tests.conftest import NOW, SITE_URL
from tests.search_store import configured, node, write_version, write_versions

pytestmark = pytest.mark.anyio

ACT = "toy/house-rules"
PETS = "Tortoises may live on the balcony."
QUIET = node("AR 1", None, "Quiet hours", "Quiet hours run from ten at night.")

SAID = "AR 4 was deleted by act-9 and is not in version v3; its last text is in version v2"


def gone(location: str, by: str | None) -> ShelfDeletion:
    return ShelfDeletion(location=location, heading=None, deleted_by=by)


@pytest.fixture
async def ready(db: Db, settings: ServiceSettings, tmp_path: Path) -> Db:
    """`AR 4` held at v1 and v2 and deleted at v3, which also lists two units never held; and a
    layout 1.0 act whose newest version lacks a unit an older one held."""
    pointed = configured(settings, tmp_path)
    store = pointed.text_store
    assert store is not None
    assert pointed.changelogs is not None and pointed.catalogue is not None
    pets = (
        node("AR 4", None, "Pets", PETS),
        node("AR 4 PA 1", "AR 4", None, PETS),
    )
    write_version(store, "toy", "house-rules", "v1", (QUIET, *pets), ())
    write_version(store, "toy", "house-rules", "v2", (QUIET, *pets), ())
    listed = (gone("AR 4", "act-9"), gone("AR 6", "act-9"), gone("AN II", None))
    write_version(store, "toy", "house-rules", "v3", (QUIET,), listed)
    days = {"v1": date(2025, 1, 1), "v2": date(2026, 1, 1), "v3": date(2026, 3, 1)}
    write_versions(store, "toy", "house-rules", {**days}, {})
    write_version(store, "toy", "garden-rules", "v2", (QUIET, *pets))
    write_version(store, "toy", "garden-rules", "v3", (QUIET,))
    dates = {"v2": date(2026, 1, 1), "v3": date(2026, 3, 1)}
    write_versions(store, "toy", "garden-rules", {**dates}, {})
    await load(db, Record(pointed.changelogs, pointed.catalogue), clock=FixedClock(NOW))
    counts = await index_once(pointed, db, FixedClock(NOW), FakeEmbedder())
    assert (counts.status, counts.left) == ("complete", 0)
    return db


async def read(db: Db, location: str, **options: object) -> ProvisionText:
    act = str(options.pop("act", ACT))
    return await provision_text(db, SITE_URL, act=act, location=location, **options)  # type: ignore[arg-type]


def told(answer: ProvisionText) -> str:
    """The one reason of an answer that carries no text and still carries the disclaimer."""
    assert answer.page is None and answer.heading is None and answer.parts == ()
    assert PETS not in answer.model_dump_json()
    assert answer.disclaimer == DISCLAIMER
    (reason,) = answer.unavailable
    return reason


async def test_svc_search_deleted_unit_names_the_act_and_the_last_text(ready: Db) -> None:
    answer = await read(ready, "Article 4")
    assert told(answer) == SAID
    assert (answer.location, answer.version) == ("AR 4", "v3")
    assert answer.deleted == Deletion(
        location="AR 4", deleted_by="act-9", absent_from="v3", last_version="v2"
    )
    last = await read(ready, "Article 4", version="v2")
    assert last.page is not None and last.page.text == PETS
    assert (last.deleted, last.unavailable) == (None, ())


async def test_svc_search_deleted_point_is_deleted_with_its_unit(ready: Db) -> None:
    answer = await read(ready, "Article 4(1)")
    assert told(answer) == SAID
    assert answer.location == "AR 4 PA 1"
    assert answer.deleted is not None and answer.deleted.location == "AR 4"


async def test_svc_search_deleted_follows_the_date_asked_about(ready: Db) -> None:
    after = await read(ready, "AR 4", at=date(2026, 4, 1))
    assert told(after) == SAID
    before = await read(ready, "AR 4", at=date(2026, 2, 1))
    assert before.page is not None and before.page.text == PETS
    assert before.version == "v2" and before.deleted is None


async def test_svc_search_deleted_with_no_earlier_text_or_no_act_says_so(ready: Db) -> None:
    never = await read(ready, "AR 6")
    assert told(never) == (
        "AR 6 was deleted by act-9 and is not in version v3; no older version is held"
    )
    assert never.deleted is not None and never.deleted.last_version is None
    nameless = await read(ready, "Annex II")
    assert told(nameless) == (
        "AN II was deleted and is not in version v3; no older version is held"
    )
    assert nameless.deleted is not None and nameless.deleted.deleted_by is None


async def test_svc_search_deleted_is_not_inferred_from_an_absence(ready: Db) -> None:
    unlisted = await read(ready, "AR 77")
    assert told(unlisted) == "version v3 of the act has no provision at AR 77"
    unknown = await read(ready, "AR 4", act="toy/garden-rules")
    assert told(unknown) == "version v3 of the act has no provision at AR 4"
    assert (unlisted.deleted, unknown.deleted) == (None, None)
    async with ready.transaction() as tx:
        unsaid = await tx.scalar(
            text("SELECT count(*) FROM search.versions WHERE deleted IS NULL AND act_key = :key"),
            {"key": "garden-rules"},
        )
        assert unsaid == 2, "a file without the list is stored as SQL null, not JSON null"
        assert await deleted_unit(tx, ("toy", "garden-rules", "AR 4"), "v3") is None


async def test_svc_search_deleted_offers_no_undated_version(ready: Db) -> None:
    async with ready.transaction() as tx:
        await tx.execute(text("UPDATE search.versions SET version_date = NULL WHERE version='v2'"))
    assert told(await read(ready, "AR 4")).endswith("; its last text is in version v1")
    async with ready.transaction() as tx:
        await tx.execute(text("UPDATE search.versions SET version_date = NULL"))
    undated = await read(ready, "AR 4", version="v3")
    assert told(undated) == "AR 4 was deleted by act-9 and is not in version v3"


async def test_svc_search_deleted_unit_is_no_result_and_the_note_names_the_act(ready: Db) -> None:
    for query in ("tortoises balcony", "house rules Article 4", "house rules Article 4(1)"):
        answer = await search_provisions(ready, FakeEmbedder(), SITE_URL, query, act=ACT)
        assert "AR 4" not in {hit.unit for hit in answer.results}
        assert answer.disclaimer == DISCLAIMER
        told_so = "Art. 4 was deleted by act-9 and is not in version v3; its last text is in "
        assert (f"{told_so}version v2" in answer.notes) == ("Article" in query)
        assert not any("holds no" in note for note in answer.notes)
    earlier = await search_provisions(
        ready, None, SITE_URL, "house rules Article 4", in_force_on=date(2026, 2, 1)
    )
    assert (earlier.results[0].unit, earlier.results[0].version) == ("AR 4", "v2")
    assert not any("deleted" in note for note in earlier.notes)
    unknown = await search_provisions(ready, None, SITE_URL, "garden-rules Article 4")
    assert "the version searched holds no Art. 4 of that act" in unknown.notes


async def test_svc_search_deleted_unit_over_http(
    ready: Db, settings: ServiceSettings, clock: FixedClock
) -> None:
    opened = settings.model_copy(update={"search_page_open": True})
    app = create_search_app(opened, clock=clock, embedder=FakeEmbedder(), db=ready)
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url=SITE_URL) as http:
            asked = {"act": ACT, "location": "AR 4"}
            body = (await http.get("/search/v1/text", params=asked)).json()
            page = (await http.get("/search", params={"q": "house rules Article 4(1)"})).text
    assert body["deleted"] == {
        "location": "AR 4",
        "deleted_by": "act-9",
        "absent_from": "v3",
        "last_version": "v2",
    }
    assert (body["page"], body["unavailable"]) == (None, [SAID])
    assert '<section class="named named--missing"' in page
    assert "Art. 4 was deleted by act-9 and is not in version v3; its last text is" in page
