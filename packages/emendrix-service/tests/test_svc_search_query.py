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

from emendrix_record.record import Record
from emendrix_service.clock import FixedClock
from emendrix_service.db import Db
from emendrix_service.load.run import load
from emendrix_service.search.embedder import Embedder
from emendrix_service.search.fake import FailingEmbedder, FakeEmbedder
from emendrix_service.search.index import index_once
from emendrix_service.search.models import NO_EMBEDDER, SIMILARITY_NOTE, ProvisionHit, SearchAnswer
from emendrix_service.search.query import search_provisions
from emendrix_service.search.query_rank import fuse
from emendrix_service.search.query_rows import DocHit
from emendrix_service.settings import ServiceSettings
from tests.conftest import NOW, SITE_URL
from tests.search_store import configured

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
    assert (rota[0].label, rota[0].heading) == (rota[0].location, "Rota")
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
    assert any("holds no Article 77" in note for note in missing.notes)


async def test_svc_search_every_url_is_absolute_and_none_is_a_search(ready: Db) -> None:
    for query in ("quiet hours", "rota", "who keeps the house", "house rules 2"):
        answer = await search(ready, query, FakeEmbedder(), limit=25)
        for hit in answer.results:
            assert hit.page_url.startswith(f"{SITE_URL}/acts/")
            assert "/search" not in hit.page_url and "/search" not in hit.authority_url
            assert len(hit.excerpt) <= 300
            assert hit.label and hit.text_args.act == f"toy/{hit.act}"
        assert answer.disclaimer.startswith("Not legal advice")
