"""Provision search: keyword, similar and both, one hit per unit, fused by reciprocal rank, filtered
by act and date, paged, and keyword-only with a note when the embedder does not answer.

Every test runs over the fixture store and the record fixture, loaded and indexed once with the
fake embedder, so every document has a vector; the query is embedded by whichever embedder the
test names, or by none.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import select, update

from emendrix_record.record import Record
from emendrix_record.texts import ShelfFile, TextShelf
from emendrix_service.clock import FixedClock
from emendrix_service.db import Db
from emendrix_service.db.tables import Act, Change, Event, SearchText
from emendrix_service.load.run import load
from emendrix_service.search.embedder import Embedder
from emendrix_service.search.fake import FailingEmbedder, FakeEmbedder
from emendrix_service.search.index import index_once
from emendrix_service.search.models import NO_EMBEDDER, SIMILARITY_NOTE, ProvisionHit, SearchAnswer
from emendrix_service.search.query import search_provisions
from emendrix_service.search.query_rank import fuse
from emendrix_service.search.query_rows import MARK_START, MARK_STOP, DocHit
from emendrix_service.settings import ServiceSettings
from tests.conftest import NOW, SITE_URL
from tests.search_store import configured, node, write_version

pytestmark = pytest.mark.anyio


async def indexed(db: Db, settings: ServiceSettings, root: Path) -> Db:
    """`db` holding the record fixture and the fixture store, every document embedded."""
    pointed = configured(settings, root)
    assert pointed.changelogs is not None and pointed.catalogue is not None
    await load(db, Record(pointed.changelogs, pointed.catalogue), clock=FixedClock(NOW))
    counts = await index_once(pointed, db, FixedClock(NOW), FakeEmbedder())
    assert (counts.status, counts.left) == ("complete", 0)
    return db


@pytest.fixture
async def ready(db: Db, settings: ServiceSettings, tmp_path: Path) -> Db:
    return await indexed(db, settings, tmp_path)


async def search(
    db: Db, query: str, embedder: Embedder | None = None, **options: object
) -> SearchAnswer[ProvisionHit]:
    return await search_provisions(db, embedder, SITE_URL, query, **options)  # type: ignore[arg-type]


def units(answer: SearchAnswer[ProvisionHit]) -> list[tuple[str, str]]:
    return [(hit.act, hit.unit) for hit in answer.results]


async def test_svc_search_a_word_only_in_one_body_is_a_keyword_hit(ready: Db) -> None:
    answer = await search(ready, "eleven")
    assert units(answer) == [("house-rules", "AR 1")]
    (hit,) = answer.results
    assert (hit.match, hit.similarity_note, hit.version) == ("keyword", None, "v3")
    assert hit.excerpt == "Quiet hours run from eleven at night."
    assert (answer.mode, answer.notes) == ("keyword-only", (NO_EMBEDDER,))
    assert hit.page_url == f"{SITE_URL}/acts/house-rules/"
    assert hit.authority_url == "doc:house-rules:v3#art_1"


async def test_svc_search_shared_words_with_no_token_match_are_similar_and_say_so(
    ready: Db,
) -> None:
    answer = await search(ready, "hedges trimmed autumn", FakeEmbedder())
    first = answer.results[0]
    assert (first.act, first.unit, first.match) == ("garden-rules", "AR 1", "similar")
    assert first.similarity_note == SIMILARITY_NOTE
    assert {hit.match for hit in answer.results} == {"similar"}
    assert answer.mode == "hybrid"
    assert first.authority_url == ""
    assert any("authority" in note for note in answer.notes)


async def test_svc_search_both_halves_give_keyword_and_similar(ready: Db) -> None:
    answer = await search(ready, "quiet hours", FakeEmbedder())
    first = answer.results[0]
    assert (first.unit, first.match, first.similarity_note) == ("AR 1", "keyword+similar", None)
    assert NO_EMBEDDER not in answer.notes


async def test_svc_search_lists_one_hit_per_unit(ready: Db) -> None:
    answer = await search(ready, "rota cleans", FakeEmbedder())
    listed = units(answer)
    assert len(listed) == len(set(listed))
    rota = [hit for hit in answer.results if hit.unit == "AN I"]
    assert len(rota) == 1
    assert rota[0].location in {"AN I PT 1", "AN I PT 2"}
    label = {"AN I PT 1": "Annex I(1)", "AN I PT 2": "Annex I(2)"}[rota[0].location]
    assert (rota[0].label, rota[0].heading) == (label, "Rota")
    assert rota[0].excerpt.startswith(("[…] ", "Kitchen", "Bathroom"))


def _doc(location: str) -> DocHit:
    return DocHit(
        corpus="toy", act_key="a", version="v1", unit=location, location=location, digest=location
    )


def test_svc_search_fusion_is_reciprocal_rank_with_k_60() -> None:
    a, b, c = _doc("AR 1"), _doc("AR 2"), _doc("AR 3")
    fused = fuse([a, b, c], [c, a])
    # A: 1/61 + 1/62 = 0.032522; C: 1/63 + 1/61 = 0.032266; B: 1/62 = 0.016129.
    assert [entry.hit.location for entry in fused] == ["AR 1", "AR 3", "AR 2"]
    assert [round(entry.score, 6) for entry in fused] == [0.032522, 0.032266, 0.016129]
    assert [entry.match for entry in fused] == ["keyword+similar", "keyword+similar", "keyword"]
    tied = fuse([b], [a])
    assert [entry.hit.location for entry in tied] == ["AR 1", "AR 2"]


async def test_svc_search_in_force_on_reads_the_wording_of_that_date(ready: Db) -> None:
    before = await search(ready, "quiet hours", in_force_on=date(2026, 2, 1))
    (hit,) = before.results
    assert (hit.version, hit.version_date) == ("v2", date(2026, 1, 1))
    assert hit.excerpt == "Quiet hours run from ten at night."
    assert hit.text_args.version == "v2"
    after = await search(ready, "quiet hours", in_force_on=date(2026, 4, 1))
    assert [hit.excerpt for hit in after.results] == ["Quiet hours run from eleven at night."]


async def test_svc_search_act_filters_by_key_or_corpus_and_key(ready: Db) -> None:
    for act in ("garden-rules", "toy/garden-rules"):
        answer = await search(ready, "bins compost", FakeEmbedder(), act=act)
        assert answer.results
        assert {hit.act for hit in answer.results} == {"garden-rules"}
    nothing = await search(ready, "bins compost", FakeEmbedder(), act="other/garden-rules")
    assert nothing.results == ()


async def test_svc_search_pages_are_stable_and_the_cursor_ends_null(ready: Db) -> None:
    whole = await search(ready, "who keeps the house", FakeEmbedder(), limit=25)
    assert whole.next_cursor is None and len(whole.results) == 6
    first = await search(ready, "who keeps the house", FakeEmbedder(), limit=4)
    assert first.next_cursor == "4"
    second = await search(ready, "who keeps the house", FakeEmbedder(), limit=4, offset=4)
    assert second.next_cursor is None
    assert [*first.results, *second.results] == list(whole.results)
    again = await search(ready, "who keeps the house", FakeEmbedder(), limit=4)
    assert again == first


async def test_svc_search_a_failing_embedder_gives_keyword_only_and_the_note(ready: Db) -> None:
    embedder = FailingEmbedder()
    answer = await search(ready, "quiet hours", embedder)
    assert embedder.calls == 1
    assert (answer.mode, answer.notes) == ("keyword-only", (NO_EMBEDDER,))
    assert [hit.match for hit in answer.results] == ["keyword"]


async def test_svc_search_an_empty_query_searches_nothing_and_says_so(ready: Db) -> None:
    embedder = FakeEmbedder()
    answer = await search(ready, "   \n ", embedder)
    assert (answer.query, answer.results, answer.next_cursor) == ("", (), None)
    assert answer.notes == ("the query is empty; nothing was searched",)
    assert embedder.calls == []


async def test_svc_search_a_coordinate_is_listed_first_as_exact(ready: Db) -> None:
    answer = await search(ready, "house rules Article 9", FakeEmbedder())
    assert answer.resolved is not None
    assert (answer.resolved.kind, answer.resolved.location) == ("provision", "AR 9")
    first = answer.results[0]
    assert (first.unit, first.match, first.heading) == ("AR 9", "exact", "Stairwell")
    assert first.excerpt == "Every resident keeps the stairwell clear of bicycles and boxes."
    assert first.page_url == f"{SITE_URL}/acts/house-rules/ar-9/"
    assert (first.changes, first.last_changed) == (1, "v3")
    assert [hit.unit for hit in answer.results].count("AR 9") == 1
    missing = await search(ready, "house rules Article 77")
    assert missing.results == () or missing.results[0].match != "exact"
    assert any("holds no Art. 77" in note for note in missing.notes)


async def test_svc_search_a_deeper_reference_says_once_what_was_not_read(ready: Db) -> None:
    answer = await search(ready, "house rules Article 9(1)(a)", FakeEmbedder())
    assert answer.resolved is not None
    assert (answer.resolved.location, answer.resolved.label) == ("AR 9 PA 1", "Art. 9(1)")
    read_as = [note for note in answer.notes if note.startswith("Read as ")]
    assert read_as == [
        "Read as Art. 9(1) of House Rules of Flat 3B; “(a)” was not read, because a point "
        "below a paragraph is written two ways in the record and is not guessed."
    ]
    plain = await search(ready, "house rules Article 9", FakeEmbedder())
    assert not any(note.startswith("Read as ") for note in plain.notes)


async def test_svc_search_every_url_is_absolute_and_none_is_a_search(ready: Db) -> None:
    for query in ("quiet hours", "rota", "who keeps the house", "house rules 2"):
        answer = await search(ready, query, FakeEmbedder(), limit=25)
        for hit in answer.results:
            assert hit.page_url.startswith(f"{SITE_URL}/acts/")
            assert "/search" not in hit.page_url and "/search" not in hit.authority_url
            assert len(hit.excerpt) <= 300
            assert hit.label and hit.text_args.act == f"toy/{hit.act}"
        assert answer.disclaimer.startswith("Not legal advice")


async def test_svc_search_no_comparison_text_holds_a_mark_sentinel(ready: Db) -> None:
    async with ready.transaction() as tx:
        texts = list(await tx.scalars(select(SearchText.comparison_text)))
    assert texts
    assert not any(MARK_START in text or MARK_STOP in text for text in texts)


async def test_svc_search_a_keyword_hit_marks_the_query_words_in_its_excerpt(ready: Db) -> None:
    answer = await search(ready, "quiet hours")
    first = answer.results[0]
    assert first.match == "keyword" and first.marks
    marked = [first.excerpt[start:end].casefold() for start, end in first.marks]
    assert all(any(stem in word for stem in ("quiet", "hour")) for word in marked)
    assert {"quiet", "hours"} <= set(marked)
    assert list(first.marks) == sorted(first.marks)
    assert all(
        end <= start for (_, end), (start, _) in zip(first.marks, first.marks[1:], strict=False)
    )
    exact = await search(ready, "house rules Article 9")
    assert exact.results[0].match == "exact" and exact.results[0].marks == ()


async def test_svc_search_a_similar_hit_marks_the_query_words_its_opening_holds(
    ready: Db,
) -> None:
    similar = await search(ready, "hedges trimmed autumn", FakeEmbedder())
    hedges = next(hit for hit in similar.results if (hit.act, hit.unit) == ("garden-rules", "AR 1"))
    assert (hedges.match, hedges.excerpt) == ("similar", "Hedges are trimmed in spring.")
    assert [hedges.excerpt[start:end] for start, end in hedges.marks] == ["Hedges", "trimmed"]
    for hit in similar.results:
        marked = {hit.excerpt[start:end].casefold() for start, end in hit.marks}
        assert marked <= {"hedges", "trimmed"}, hit.excerpt
        holds = any(stem in hit.excerpt.casefold() for stem in ("hedge", "trim"))
        assert bool(marked) == holds, hit.excerpt


async def test_svc_search_matches_counts_every_page_together(ready: Db) -> None:
    whole = await search(ready, "who keeps the house", FakeEmbedder(), limit=25)
    walked: list[ProvisionHit] = []
    cursor: str | None = "0"
    while cursor is not None:
        page = await search(
            ready, "who keeps the house", FakeEmbedder(), limit=2, offset=int(cursor)
        )
        assert page.matches == whole.matches
        walked.extend(page.results)
        cursor = page.next_cursor
    assert whole.matches == len(walked) == len(whole.results)
    nothing = await search(ready, "zzzqqq")
    assert (nothing.matches, nothing.results) == (0, ())


async def test_svc_search_a_provision_is_disputed_when_a_change_to_its_unit_is(ready: Db) -> None:
    async with ready.transaction() as tx:
        statement = select(Event.corpus, Event.act_key, Change.unit).join(Event).distinct()
        disputed = {tuple(found) for found in await tx.execute(statement.where(Change.disputed))}
    assert ("toy", "house-rules", "AR 9") in disputed
    every = await search(ready, "who keeps the house", FakeEmbedder(), limit=25)
    assert {hit.disputed for hit in every.results} == {True, False}
    for hit in every.results:
        assert hit.disputed == ((hit.corpus, hit.act, hit.unit) in disputed)
    async with ready.transaction() as tx:
        await tx.execute(update(Change).where(Change.unit == "AR 9").values(disputed=False))
    after = await search(ready, "house rules Article 9")
    assert (after.results[0].unit, after.results[0].disputed) == ("AR 9", False)


async def test_svc_search_sector_keeps_only_acts_of_that_domain(ready: Db) -> None:
    async with ready.transaction() as tx:
        await tx.execute(update(Act).where(Act.act_key == "garden-rules").values(domain="Gardens"))
    query = "who keeps the house"
    every = await search(ready, query, FakeEmbedder(), limit=25)
    assert {hit.act for hit in every.results} == {"house-rules", "garden-rules"}
    for sector, act in (("Gardens", "garden-rules"), ("Housing", "house-rules")):
        kept = await search(ready, query, FakeEmbedder(), limit=25, sector=sector)
        assert kept.results and {hit.act for hit in kept.results} == {act}
        assert kept.matches == len(kept.results)
    named = await search(ready, "house rules Article 9", sector="Gardens")
    assert all(hit.match != "exact" and hit.act == "garden-rules" for hit in named.results)
    unknown = await search(ready, query, FakeEmbedder(), sector="housing")
    assert unknown.results == () and "nothing matched the query" in unknown.notes


async def test_svc_search_nothing_matched_is_a_keyword_miss_naming_nothing(ready: Db) -> None:
    nonsense = await search(ready, "xqzvplm frobnicate", FakeEmbedder())
    assert (nonsense.mode, nonsense.resolved) == ("hybrid", None)
    assert nonsense.results and {hit.match for hit in nonsense.results} == {"similar"}
    assert nonsense.nothing_matched is True
    alone = await search(ready, "xqzvplm frobnicate")
    assert (alone.mode, alone.results, alone.nothing_matched) == ("keyword-only", (), True)
    assert (await search(ready, "eleven", FakeEmbedder())).nothing_matched is False
    missing = await search(ready, "house rules Article 77", FakeEmbedder())
    assert missing.resolved is not None and missing.resolved.kind == "provision"
    assert not any(hit.match == "exact" for hit in missing.results)
    assert missing.nothing_matched is False


async def test_svc_search_a_provision_carries_the_dates_its_unit_changed(ready: Db) -> None:
    every = await search(ready, "who keeps the house", FakeEmbedder(), limit=25)
    shown = {(hit.act, hit.unit): hit for hit in every.results}
    bins = shown[("house-rules", "AR 2")]
    assert bins.changes == 2
    assert bins.change_dates == (date(2026, 1, 1), date(2026, 3, 1))
    unchanged = [hit for hit in every.results if hit.changes == 0]
    assert unchanged and all(hit.change_dates == () for hit in unchanged)
    assert all(len(hit.change_dates) <= hit.changes for hit in every.results)


LANTERN = "The lantern by the gate is lit at dusk and put out at dawn. " * 70
DOORS = "The front door is locked at night and the back door at all times. " * 64
"""About 4,200 characters each, so two points under one alinea outrun the budget and are ranked."""


async def test_svc_search_a_point_under_a_lone_alinea_is_labelled_without_it(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    pointed = configured(settings, tmp_path)
    assert pointed.text_store is not None
    assert pointed.changelogs is not None and pointed.catalogue is not None
    points = (
        node("AR 5 ALN 1 PO 41", "AR 5 ALN 1", None, "Doors. " + DOORS),
        node("AR 5 ALN 1 PO 42", "AR 5 ALN 1", None, "Lanterns. " + LANTERN),
    )
    whole = "\n".join(point.text for point in points)
    held = TextShelf(pointed.text_store).read("toy", "house-rules", "v3")
    assert isinstance(held, ShelfFile)
    added = (node("AR 5", None, "Lights", whole), node("AR 5 ALN 1", "AR 5", None, whole))
    write_version(pointed.text_store, "toy", "house-rules", "v3", (*held.nodes, *added, *points))
    await load(db, Record(pointed.changelogs, pointed.catalogue), clock=FixedClock(NOW))
    await index_once(pointed, db, FixedClock(NOW), FakeEmbedder())
    answer = await search(db, "lantern gate dusk")
    (hit,) = answer.results
    assert (hit.unit, hit.location, hit.version) == ("AR 5", "AR 5 ALN 1 PO 42", "v3")
    assert hit.label == "Art. 5(42)"
