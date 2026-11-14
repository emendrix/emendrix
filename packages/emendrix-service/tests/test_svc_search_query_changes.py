"""Change search: each hit leads to its change on the event page, `since` filters by entry into
force, and `disputed` is the record's, copied."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import update

from emendrix_service.db import Db
from emendrix_service.db.tables import Change, ChangeDoc
from emendrix_service.search.embedder import Embedder
from emendrix_service.search.fake import FakeEmbedder
from emendrix_service.search.models import SIMILARITY_NOTE, ChangeHit, SearchAnswer
from emendrix_service.search.query_changes import search_changes
from emendrix_service.settings import ServiceSettings
from tests.conftest import SITE_URL
from tests.test_svc_search_query import indexed

pytestmark = pytest.mark.anyio

V3 = "toy/house-rules@v3"


@pytest.fixture
async def ready(db: Db, settings: ServiceSettings, tmp_path: Path) -> Db:
    return await indexed(db, settings, tmp_path)


async def search(
    db: Db, query: str, embedder: Embedder | None = None, **options: object
) -> SearchAnswer[ChangeHit]:
    return await search_changes(db, embedder, SITE_URL, query, **options)  # type: ignore[arg-type]


def changes(answer: SearchAnswer[ChangeHit]) -> list[ChangeHit]:
    return list(answer.results)


async def test_svc_search_a_change_hit_leads_to_its_anchor_on_the_event_page(ready: Db) -> None:
    answer = await search(ready, "parcels hallway")
    assert answer.kind == "changes"
    hits = changes(answer)
    assert {(hit.act, hit.version, hit.location) for hit in hits} == {
        ("house-rules", "v2", "AR 4"),
        ("house-rules", "v3", "AR 4"),
        ("garden-rules", "v2", "AR 4"),
    }
    pages = {hit.page_url for hit in hits}
    assert f"{SITE_URL}/acts/house-rules/v3/#v3-ar-4" in pages
    assert f"{SITE_URL}/acts/garden-rules/v2/#v2-ar-4" in pages
    stated = next(hit for hit in hits if hit.act == "house-rules" and hit.version == "v2")
    assert stated.excerpt == "Something about this provision changed."
    bare = next(hit for hit in hits if hit.act == "house-rules" and hit.version == "v3")
    assert bare.excerpt.startswith("Parcels left in the hallway")
    assert bare.authority_url == "doc:house-rules:v3"
    assert {hit.match for hit in hits} == {"keyword"}
    assert all(hit.label == "Article 4" and hit.text_args for hit in hits)


async def test_svc_search_a_deletion_has_no_text_to_fetch(ready: Db) -> None:
    hits = changes(await search(ready, "guests announced"))
    assert hits and all(hit.location == "AR 3" and hit.text_args is None for hit in hits)


async def test_svc_search_since_keeps_changes_in_force_on_or_after_it(ready: Db) -> None:
    async with ready.transaction() as tx:
        await tx.execute(
            update(ChangeDoc).where(ChangeDoc.event_key == V3).values(in_force=date(2026, 8, 1))
        )
    hits = changes(await search(ready, "parcels hallway", since=date(2026, 7, 1)))
    assert [(hit.version, hit.in_force) for hit in hits] == [("v3", date(2026, 8, 1))]
    assert changes(await search(ready, "parcels hallway", since=date(2026, 9, 1))) == []


async def test_svc_search_disputed_is_copied_from_the_record(ready: Db) -> None:
    async with ready.transaction() as tx:
        await tx.execute(
            update(Change)
            .where(Change.event_key == V3, Change.location == "AR 4")
            .values(disputed=True)
        )
    hits = changes(await search(ready, "parcels hallway"))
    assert {(hit.version, hit.act, hit.disputed) for hit in hits} == {
        ("v2", "house-rules", False),
        ("v3", "house-rules", True),
        ("v2", "garden-rules", False),
    }


async def test_svc_search_changes_are_hybrid_and_a_coordinate_lists_its_changes_first(
    ready: Db,
) -> None:
    answer = await search(ready, "house rules Article 2", FakeEmbedder(), act="house-rules")
    hits = changes(answer)
    exact = [hit for hit in hits if hit.match == "exact"]
    assert [(hit.version, hit.location) for hit in exact] == [("v3", "AR 2"), ("v2", "AR 2")]
    assert hits[: len(exact)] == exact
    assert {hit.act for hit in hits} == {"house-rules"}
    similar = [hit for hit in hits if hit.match == "similar"]
    assert similar and all(hit.similarity_note == SIMILARITY_NOTE for hit in similar)
    whole = await search(ready, "bins recycling", FakeEmbedder(), limit=2)
    rest = await search(ready, "bins recycling", FakeEmbedder(), limit=2, offset=2)
    assert whole.next_cursor == "2" and len(whole.results) == 2
    assert {hit.page_url for hit in changes(whole)}.isdisjoint(
        {hit.page_url for hit in changes(rest)}
    )
