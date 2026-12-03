"""Change search: each hit leads to its change on the event page, `since` filters by entry into
force, `disputed` is the record's, copied, and the excerpt is the law's words, never a sentence
a model wrote.

The fixture store is given the inserted `AR 4` at v2 and v3 and the deleted `AR 3` at v1, so
those changes have words to show; the garden act's are left without, so theirs show none. `AR 4`
at v2 opens with its number, heading and a paragraph number, the way a stored unit does, and at
v3 it holds a second paragraph a change can name as changed. `AR 2` is given words at v1 that
differ from v2's and v3's by one, so its modifications, both events running from v1, have a
difference to cut.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import select, update

from emendrix_record.record import Record
from emendrix_record.texts import ShelfFile, ShelfNode, TextShelf
from emendrix_service.clock import FixedClock
from emendrix_service.db import Db
from emendrix_service.db.tables import Act, Change, ChangeDoc
from emendrix_service.load.run import load
from emendrix_service.search.embedder import Embedder
from emendrix_service.search.fake import FakeEmbedder
from emendrix_service.search.index import index_once
from emendrix_service.search.models import SIMILARITY_NOTE, ChangeHit, SearchAnswer
from emendrix_service.search.query_changes import search_changes
from emendrix_service.settings import ServiceSettings
from tests.conftest import NOW, SITE_URL
from tests.search_store import configured, node, write_version

pytestmark = pytest.mark.anyio

V3 = "toy/house-rules@v3"

PARCELS_V2 = "Parcels left in the hallway are moved to the shelf by whoever finds them."
PARCELS_V3 = "Parcels left in the hallway are moved to the shelf within a day."
GUESTS_V1 = "Guests staying more than three nights are announced in the group chat."
DOOR_V3 = "2. A parcel too large for the shelf waits by the door of the flat it is for."
BINS_V1 = "The bins go out on Monday evening."


def _add(store: Path, version: str, *added: ShelfNode) -> None:
    """Write house-rules `version` again with `added` after the nodes it already holds."""
    held = TextShelf(store).read("toy", "house-rules", version)
    nodes = held.nodes if isinstance(held, ShelfFile) else ()
    write_version(store, "toy", "house-rules", version, (*nodes, *added))


@pytest.fixture
async def ready(db: Db, settings: ServiceSettings, tmp_path: Path) -> Db:
    return await prepared(db, settings, tmp_path)


async def prepared(db: Db, settings: ServiceSettings, tmp_path: Path, *more_v3: ShelfNode) -> Db:
    """The fixture store and record, loaded and indexed, with `more_v3` stored under v3."""
    pointed = configured(settings, tmp_path)
    assert pointed.text_store is not None
    assert pointed.changelogs is not None and pointed.catalogue is not None
    _add(
        pointed.text_store,
        "v1",
        node("AR 2", None, "Bins", BINS_V1),
        node("AR 3", None, "Guests", GUESTS_V1),
    )
    _add(
        pointed.text_store,
        "v2",
        node("AR 4", None, "Parcels", f"Article 4 Parcels 1. {PARCELS_V2}"),
    )
    _add(
        pointed.text_store,
        "v3",
        node("AR 4", None, "Parcels", f"{PARCELS_V3} {DOOR_V3}"),
        node("AR 4 PA 2", "AR 4", None, DOOR_V3),
        *more_v3,
    )
    await load(db, Record(pointed.changelogs, pointed.catalogue), clock=FixedClock(NOW))
    counts = await index_once(pointed, db, FixedClock(NOW), FakeEmbedder())
    assert (counts.status, counts.left) == ("complete", 0)
    return db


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
    excerpts = {(hit.act, hit.version): hit.excerpt for hit in hits}
    assert excerpts == {
        ("house-rules", "v2"): PARCELS_V2,
        ("house-rules", "v3"): PARCELS_V3,
        ("garden-rules", "v2"): "",
    }
    bare = next(hit for hit in hits if hit.act == "house-rules" and hit.version == "v3")
    assert bare.authority_url == "doc:house-rules:v3"
    assert {hit.match for hit in hits} == {"keyword"}
    assert all(hit.label == "Art. 4" and hit.text_args for hit in hits)


async def test_svc_search_a_deletion_has_no_text_to_fetch(ready: Db) -> None:
    hits = changes(await search(ready, "guests announced"))
    assert hits and all(hit.location == "AR 3" and hit.text_args is None for hit in hits)


async def test_svc_search_a_deletion_shows_the_words_it_removed(ready: Db) -> None:
    hits = changes(await search(ready, "guests announced"))
    shown = {(hit.act, hit.version): hit.excerpt for hit in hits}
    assert shown == {
        ("house-rules", "v2"): GUESTS_V1,
        ("house-rules", "v3"): GUESTS_V1,
        ("garden-rules", "v2"): "",
    }


async def test_svc_search_no_change_excerpt_is_a_stored_sentence(ready: Db) -> None:
    async with ready.transaction() as tx:
        stored = (await tx.execute(select(Change.heading, Change.sentences))).all()
    said = {
        text
        for _, sentences in stored
        for sentence in sentences
        if isinstance(text := sentence.get("text"), str) and text.strip()
    }
    assert said
    headings = sorted({heading for heading, _ in stored if heading})
    assert headings
    for heading in headings:
        hits = changes(await search(ready, heading, FakeEmbedder()))
        assert hits, heading
        assert not [hit for hit in hits for text in said if text in hit.excerpt], heading


async def test_svc_search_a_change_hit_carries_its_heading_and_type_as_stored(ready: Db) -> None:
    async with ready.transaction() as tx:
        stored = {
            (found.event_key, found.location): (found.heading, found.change_type)
            for found in await tx.execute(
                select(Change.event_key, Change.location, Change.heading, Change.change_type)
            )
        }
    hits = [
        *changes(await search(ready, "parcels hallway")),
        *changes(await search(ready, "guests announced")),
    ]
    assert {(hit.heading, hit.change_type) for hit in hits} == {
        ("Parcels", "INSERTED"),
        ("Guests", "DELETED"),
    }
    for hit in hits:
        event = f"{hit.corpus}/{hit.act}@{hit.version}"
        assert stored[(event, hit.location)] == (hit.heading, hit.change_type)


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


async def test_svc_search_changes_a_deeper_reference_says_once_what_was_not_read(
    ready: Db,
) -> None:
    answer = await search(ready, "house rules Article 9(1)(a)", FakeEmbedder())
    assert answer.resolved is not None
    assert answer.resolved.location == "AR 9 PA 1"
    assert [note for note in answer.notes if note.startswith("Read as ")] == [
        "Read as Art. 9(1) of House Rules of Flat 3B; “(a)” was not read, because a point "
        "below a paragraph is written two ways in the record and is not guessed."
    ]


async def test_svc_search_sector_keeps_only_changes_to_acts_of_that_domain(ready: Db) -> None:
    async with ready.transaction() as tx:
        await tx.execute(update(Act).where(Act.act_key == "garden-rules").values(domain="Gardens"))
    every = changes(await search(ready, "parcels hallway"))
    assert {hit.act for hit in every} == {"house-rules", "garden-rules"}
    for sector, act in (("Gardens", "garden-rules"), ("Housing", "house-rules")):
        kept = changes(await search(ready, "parcels hallway", FakeEmbedder(), sector=sector))
        assert kept and {hit.act for hit in kept} == {act}
    named = await search(ready, "house rules Article 2", sector="Gardens")
    assert all(hit.match != "exact" and hit.act == "garden-rules" for hit in named.results)
    assert (await search(ready, "parcels hallway", sector="Offices")).results == ()


async def test_svc_search_change_matches_counts_every_page_together(ready: Db) -> None:
    whole = await search(ready, "bins recycling", FakeEmbedder(), limit=25)
    assert whole.matches == len(whole.results) > 2
    first = await search(ready, "bins recycling", FakeEmbedder(), limit=2)
    assert (first.matches, len(first.results)) == (whole.matches, 2)


async def test_svc_search_a_change_excerpt_marks_the_query_words_it_holds(ready: Db) -> None:
    hits = changes(await search(ready, "parcels hallway"))
    shown = {(hit.act, hit.version): hit for hit in hits}
    parcels = shown[("house-rules", "v2")]
    assert [parcels.excerpt[start:end] for start, end in parcels.marks] == ["Parcels", "hallway"]
    assert shown[("garden-rules", "v2")].marks == ()
    every = changes(await search(ready, "bins recycling", FakeEmbedder(), limit=25))
    assert any(hit.marks for hit in every)
    for hit in every:
        marked = [hit.excerpt[start:end].casefold() for start, end in hit.marks]
        assert all(word.startswith(("bin", "recycl")) for word in marked), hit.excerpt
        holds = any(stem in hit.excerpt.casefold() for stem in ("bin", "recycl"))
        assert bool(marked) == holds, hit.excerpt


async def test_svc_search_a_change_the_query_names_carries_no_marks(ready: Db) -> None:
    named = changes(await search(ready, "house rules Article 4"))
    exact = [hit for hit in named if hit.match == "exact"]
    assert exact and any("Parcels" in hit.excerpt for hit in exact)
    assert all(hit.marks == () for hit in exact)


async def test_svc_search_a_change_shows_its_first_changed_paragraph(ready: Db) -> None:
    async with ready.transaction() as tx:
        await tx.execute(
            update(Change)
            .where(Change.event_key == V3, Change.location == "AR 4")
            .values(changed_within=["AR 4", "AR 4 PA 2"])
        )
    shown = {(hit.act, hit.version): hit.excerpt for hit in changes(await search(ready, "parcels"))}
    assert shown[("house-rules", "v3")] == DOOR_V3
    assert shown[("house-rules", "v2")] == PARCELS_V2


async def test_svc_search_a_changed_paragraph_not_stored_falls_back_to_the_unit(ready: Db) -> None:
    async with ready.transaction() as tx:
        await tx.execute(
            update(Change)
            .where(Change.event_key == V3, Change.location == "AR 4")
            .values(changed_within=["AR 4", "AR 4 PA 7"])
        )
    shown = {(hit.act, hit.version): hit.excerpt for hit in changes(await search(ready, "parcels"))}
    assert shown[("house-rules", "v3")] == PARCELS_V3


async def test_svc_search_changes_nothing_matched_is_a_keyword_miss_naming_nothing(
    ready: Db,
) -> None:
    nonsense = await search(ready, "xqzvplm frobnicate", FakeEmbedder())
    assert (nonsense.mode, nonsense.resolved) == ("hybrid", None)
    assert nonsense.results and {hit.match for hit in nonsense.results} == {"similar"}
    assert nonsense.nothing_matched is True
    alone = await search(ready, "xqzvplm frobnicate")
    assert (alone.mode, alone.results, alone.nothing_matched) == ("keyword-only", (), True)
    assert (await search(ready, "parcels hallway", FakeEmbedder())).nothing_matched is False
    missing = await search(ready, "house rules Article 77", FakeEmbedder())
    assert missing.resolved is not None and missing.resolved.kind == "provision"
    assert not any(hit.match == "exact" for hit in missing.results)
    assert missing.nothing_matched is False


async def test_svc_search_a_change_hit_carries_its_unit_as_stored(ready: Db) -> None:
    async with ready.transaction() as tx:
        stored = {
            (found.event_key, found.location): found.unit
            for found in await tx.execute(select(Change.event_key, Change.location, Change.unit))
        }
    hits = changes(await search(ready, "who keeps the house", FakeEmbedder(), limit=25))
    assert hits
    for hit in hits:
        assert hit.unit
        assert hit.unit == stored[(f"{hit.corpus}/{hit.act}@{hit.version}", hit.location)]


async def test_svc_search_a_modified_change_carries_the_cut_around_its_first_difference(
    ready: Db,
) -> None:
    hits = changes(await search(ready, "bins evening", limit=25))
    shown = {(hit.act, hit.version, hit.location): hit for hit in hits}
    bins = shown[("house-rules", "v2", "AR 2")]
    assert bins.change_type == "MODIFIED"
    assert [(part.kind, part.text) for part in bins.redline] == [
        ("same", "The bins go out on"),
        ("deleted", " Monday"),
        ("inserted", " Tuesday"),
        ("same", " evening."),
    ]
    joined = "".join(part.text for part in bins.redline)
    assert [joined[start:end] for start, end in bins.redline_marks] == ["bins", "evening"]
    assert bins.heading is not None
    assert [bins.heading[start:end] for start, end in bins.heading_marks] == ["Bins"]
    assert shown[("house-rules", "v3", "AR 2")].redline == bins.redline


async def test_svc_search_only_a_modified_change_carries_a_redline(ready: Db) -> None:
    hits = [
        *changes(await search(ready, "parcels hallway")),
        *changes(await search(ready, "guests announced")),
    ]
    assert {hit.change_type for hit in hits} == {"INSERTED", "DELETED"}
    assert all(hit.redline == () and hit.redline_marks == () for hit in hits)
    parcels = [hit for hit in hits if hit.heading == "Parcels"]
    assert parcels and all(hit.heading_marks == ((0, 7),) for hit in parcels)


async def test_svc_search_a_change_the_query_names_carries_no_redline_or_heading_marks(
    ready: Db,
) -> None:
    named = changes(await search(ready, "house rules Article 2"))
    exact = {hit.version: hit for hit in named if hit.match == "exact"}
    assert set(exact) == {"v2", "v3"}
    assert [part.kind for part in exact["v2"].redline] == ["same", "deleted", "inserted", "same"]
    assert all(hit.redline_marks == () == hit.heading_marks for hit in exact.values())


async def _date_events(db: Db) -> None:
    """House-rules v2 and v3 in force on two dates, garden-rules with no date at all."""
    days = {
        "toy/house-rules@v2": date(2026, 1, 1),
        V3: date(2026, 3, 1),
        "toy/garden-rules@v2": None,
    }
    async with db.transaction() as tx:
        for event_key, day in days.items():
            await tx.execute(
                update(ChangeDoc).where(ChangeDoc.event_key == event_key).values(in_force=day)
            )


def _newest_first(hits: list[ChangeHit]) -> bool:
    dated = [hit.in_force for hit in hits if hit.in_force is not None]
    undated = [hit for hit in hits if hit.in_force is None]
    return dated == sorted(dated, reverse=True) and hits[len(dated) :] == undated


async def test_svc_search_newest_lists_the_same_changes_newest_in_force_first(ready: Db) -> None:
    await _date_events(ready)
    best = await search(ready, "bins recycling", FakeEmbedder(), limit=25)
    newest = await search(ready, "bins recycling", FakeEmbedder(), limit=25, order="newest")
    assert newest.matches == best.matches == len(newest.results)
    assert set(newest.results) == set(best.results)
    listed = changes(newest)
    assert {hit.in_force for hit in listed} == {date(2026, 1, 1), date(2026, 3, 1), None}
    assert _newest_first(listed) and not _newest_first(changes(best))
    assert await search(ready, "bins recycling", FakeEmbedder(), order="best") == await search(
        ready, "bins recycling", FakeEmbedder()
    )


async def test_svc_search_newest_still_lists_what_the_query_names_first(ready: Db) -> None:
    await _date_events(ready)
    query = "house rules Article 2"
    best = changes(await search(ready, query, FakeEmbedder(), act="house-rules"))
    newest = changes(await search(ready, query, FakeEmbedder(), act="house-rules", order="newest"))
    exact = [hit for hit in best if hit.match == "exact"]
    assert exact and newest[: len(exact)] == exact
    assert _newest_first(newest[len(exact) :])


async def test_svc_search_a_change_to_a_point_under_a_lone_alinea_is_labelled_without_it(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    lantern = "The lantern by the parcel shelf is lit at dusk."
    ready = await prepared(
        db,
        settings,
        tmp_path,
        node("AR 4 ALN 1", "AR 4", None, lantern),
        node("AR 4 ALN 1 PO 2", "AR 4 ALN 1", None, lantern),
    )
    location = "AR 4 ALN 1 PO 2"
    async with ready.transaction() as tx:
        stored = (
            await tx.scalars(
                select(Change).where(Change.event_key == V3, Change.location == "AR 4")
            )
        ).one()
        doc = (
            await tx.scalars(
                select(ChangeDoc).where(ChangeDoc.event_key == V3, ChangeDoc.location == "AR 4")
            )
        ).one()
        tx.add(Change(**{**_columns(stored, Change), "location": location}))
        await tx.flush()
        tx.add(ChangeDoc(**{**_columns(doc, ChangeDoc), "location": location, "doc": lantern}))
    (hit,) = changes(await search(ready, "lantern dusk"))
    assert (hit.location, hit.unit, hit.version) == (location, "AR 4", "v3")
    assert hit.label == "Art. 4(2)"


def _columns(found: object, table: type[Change] | type[ChangeDoc]) -> dict[str, object]:
    """A stored row's column values, its generated ones left for the database to compute."""
    return {
        column.key: getattr(found, column.key)
        for column in table.__table__.columns
        if column.computed is None
    }
