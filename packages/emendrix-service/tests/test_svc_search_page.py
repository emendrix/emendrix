"""The `/search` page over HTTP: closed until the setting opens it, then one box, a scope switch
and filters, the card for what a query names, result rows in the site's own words, the ways in
when nothing is asked or found, no script, no link to a search address, `noindex, follow`, one
logged query per search, and the same per-address limit as the API.

The app runs over the fixture store and the record fixture, indexed with the fake embedder.
"""

from __future__ import annotations

import re
import shutil
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from pathlib import Path
from typing import Final

import pytest
from httpx import ASGITransport, AsyncClient, Response
from markupsafe import escape

from emendrix_service.app import create_search_app
from emendrix_service.clock import FixedClock
from emendrix_service.db import Db
from emendrix_service.search.embedder import Embedder
from emendrix_service.search.fake import FailingEmbedder, FakeEmbedder
from emendrix_service.search.models import SIMILARITY_NOTE
from emendrix_service.search.page import KEYWORD_ONLY, TWIN_LINE
from emendrix_service.search.routes import PER_MINUTE
from emendrix_service.settings import ServiceSettings
from emendrix_service.web.security import CONTENT_SECURITY_POLICY
from tests.conftest import NOW, SITE_URL
from tests.test_svc_db_search import table_hit
from tests.test_svc_search_querylog import logged
from tests.test_svc_search_routes import CLIENT_HEADER
from tests.test_svc_search_routes import http as http
from tests.test_svc_search_routes import ready as ready
from tests.test_svc_search_routes import search_app as search_app
from tests.test_svc_search_twins import write_map

pytestmark = pytest.mark.anyio

HREF: Final = re.compile(r'href="([^"]*)"')
VERSION_KEY: Final = re.compile(r"\b0\d{4}[A-Z]\d{4}-\d{8}\b")
HIT: Final = re.compile(r'<li class="hit">(.*?)</li>', re.S)
BUTTON: Final = re.compile(r'<button type="submit" class="secondary">([^<]*)</button>')
QUOTES: Final = "'\"\u2018\u2019“”"
CODE: Final = re.compile(r"\b(AR|AN) [0-9IVX]")

Opener = Callable[[Embedder | None], AbstractAsyncContextManager[AsyncClient]]


@pytest.fixture
def opened(settings: ServiceSettings) -> ServiceSettings:
    return settings.model_copy(update={"search_page_open": True, "client_ip_header": CLIENT_HEADER})


@pytest.fixture
def page_client(opened: ServiceSettings, clock: FixedClock, ready: Db) -> Opener:
    """A client of the search app with the page open, over the embedder given."""

    @asynccontextmanager
    async def client(embedder: Embedder | None) -> AsyncIterator[AsyncClient]:
        app = create_search_app(opened, clock=clock, embedder=embedder, db=ready)
        async with app.router.lifespan_context(app):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url=SITE_URL) as http:
                yield http

    return client


@pytest.fixture
async def page(page_client: Opener) -> AsyncIterator[AsyncClient]:
    async with page_client(FakeEmbedder()) as http:
        yield http


def assert_page_headers(response: Response) -> None:
    assert response.headers["x-robots-tag"] == "noindex, follow"
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["content-security-policy"] == CONTENT_SECURITY_POLICY
    assert "set-cookie" not in response.headers
    assert response.headers["content-type"].startswith("text/html")


def main(response: Response) -> str:
    """The part of the page the service wrote: between the shell's `<main>` and `</main>`."""
    return response.text.split('<main id="content">', 1)[1].split("</main>", 1)[0]


def hits(body: str) -> list[str]:
    return (
        HIT.findall(body.split('<ol class="hits">', 1)[-1]) if '<ol class="hits">' in body else []
    )


async def test_svc_search_page_is_the_site_404_while_closed(http: AsyncClient, ready: Db) -> None:
    response = await http.get("/search", params={"q": "eleven"})
    assert response.status_code == 404
    assert "Page not found" in response.text
    assert "does not match anything the site publishes" in response.text
    assert '<div class="notice">' in main(response)
    assert response.headers["x-robots-tag"] == "noindex"
    assert await logged(ready) == []


async def test_svc_search_page_with_no_query_shows_the_box_and_the_ways_in(
    page: AsyncClient, ready: Db
) -> None:
    response = await page.get("/search")
    assert response.status_code == 200
    assert_page_headers(response)
    body = main(response)
    assert body.lstrip().startswith('<header class="masthead masthead--search">')
    assert '<p class="caption">Search</p>' not in body and body.count("<h1") == 1
    assert '<form class="searchbar" method="get" action="/search" role="search">' in body
    controls = body.split('<div class="controls">', 1)[1].split("</header>", 1)[0]
    assert controls.rstrip().endswith("</details>\n</div>")
    assert '<div class="scope" role="group" aria-label="Search in">' in controls
    assert '<details class="refine">' in controls and "<summary>Filters <span>" in controls
    assert 'name="q"' in body and " autofocus" in body
    assert 'aria-pressed="true">Provisions</button>' in body
    assert '<option value="toy/house-rules">House Rules of Flat 3B</option>' in body
    assert '<option value="Housing">Housing</option>' in body
    assert 'name="since"' not in body
    assert '<section class="doors ways"' in body and '<h2 id="ways">Example searches</h2>' in body
    ways = body.split('<section class="doors ways"', 1)[1].split("</section>", 1)[0]
    examples = BUTTON.findall(ways)
    assert examples == [
        "Garden Rules of Flat 3B Art. 3",
        "House Rules of Flat 3B Art. 3",
        "Guests",
        "Parcels",
    ]
    assert ways.count('<div class="examples">') == 2 and "A substance number" not in ways
    assert all(example.strip(QUOTES) == example for example in examples)
    assert f'href="{SITE_URL}/acts/#Housing"' in body
    assert f'href="{SITE_URL}/acts/house-rules/"' not in body  # no list of every act
    assert 'href="/api/"' in body
    assert "<script" not in response.text
    assert "Account" in response.text and "sets no cookie" in response.text
    assert await logged(ready) == []


async def test_svc_search_page_offers_the_records_first_substance_number(
    page: AsyncClient, ready: Db
) -> None:
    async with ready.transaction() as tx:
        tx.add(table_hit("ec:200-001-8", "1"))
        tx.add(table_hit("cas:50-00-0", "2"))
    ways = main(await page.get("/search")).split('<section class="doors ways"', 1)[1]
    ways = ways.split("</section>", 1)[0]
    assert "<li><strong>A substance number</strong>" in ways
    assert BUTTON.findall(ways)[-1] == "50-00-0"
    found = main(await page.get("/search", params={"q": "50-00-0"}))
    assert '<section class="named named--substance"' in found


async def test_svc_search_page_a_query_gives_rows_in_the_sites_words(
    page: AsyncClient, ready: Db
) -> None:
    response = await page.get("/search", params={"q": "eleven"})
    assert response.status_code == 200
    assert_page_headers(response)
    body = main(response)
    assert " autofocus" not in body
    assert "Best 6 provisions for “eleven”" in body
    first = hits(body)[0]
    assert '<p class="caption caption--act"><span>House Rules of Flat 3B</span></p>' in first
    assert f'<a href="{SITE_URL}/acts/house-rules/">Art. 1 <span class="ttl">Quiet hours' in first
    assert '<p class="excerpt">Quiet hours run from <mark>eleven</mark> at night.</p>' in first
    assert (
        '<p class="meta">Not changed since the first stored version · '
        '<a class="ext" href="doc:house-rules:v3#art_1">EUR-Lex'
    ) in first
    assert 'class="facts"' not in first and 'class="links"' not in first
    assert "tag--similar" not in first  # keyword+similar shows no tag
    assert (
        '<p class="meta"><span class="strip" aria-hidden="true"><span></span><span></span></span>'
        "Changed 2 times, in force 1 January 2026 and 1 March 2026 · "
    ) in body
    assert not VERSION_KEY.search(response.text) and not CODE.search(body)
    assert "keyword" not in body.lower()
    # "eleven" lists similarity matches, so the sentence on them is said, once.
    assert body.count(SIMILARITY_NOTE) == 1 and 'id="about-similar"' in body
    assert "<script" not in response.text
    assert await logged(ready) == [(NOW.date(), "site", "provisions", "eleven", 6)]


async def test_svc_search_page_a_similar_row_is_tagged_and_explained_once(
    page: AsyncClient,
) -> None:
    body = main(await page.get("/search", params={"q": "hedges trimmed autumn"}))
    assert '<span class="tag tag--similar">≈ similar</span>' in body
    assert '<a href="#about-similar">what that means</a>' in body
    assert body.count(SIMILARITY_NOTE) == 1
    assert "No EUR-Lex address is known for it" in body


async def test_svc_search_page_a_coordinate_is_answered_in_the_named_card(
    page: AsyncClient,
) -> None:
    body = main(await page.get("/search", params={"q": "House Rules of Flat 3B Art. 1"}))
    card = body.split('<section class="named named--provision"', 1)[1].split("</section>", 1)[0]
    assert "Provision · House Rules of Flat 3B" in card
    assert 'Art. 1 <span class="ttl">Quiet hours</span>' in card
    assert "Open its history →" in card and "The text on EUR-Lex" in card
    assert "Your query named this provision." in body
    assert not any("Quiet hours" in hit for hit in hits(body))


async def test_svc_search_page_an_act_named_and_a_provision_missing(page: AsyncClient) -> None:
    act = main(await page.get("/search", params={"q": "House Rules of Flat 3B"}))
    assert '<section class="named named--act"' in act and "Open the act →" in act
    deep = main(await page.get("/search", params={"q": "House Rules of Flat 3B 4(1)(a)"}))
    assert '<section class="named named--missing"' in deep
    assert "The version searched holds no Art. 4(1) of that act." in deep
    assert "“(a)” was not read" in deep


async def test_svc_search_page_the_date_control_is_for_changes_only(page: AsyncClient) -> None:
    provisions = main(await page.get("/search", params={"q": "parcels", "since": "2026-01-01"}))
    assert 'name="since"' not in provisions and "In force on or after" not in provisions
    changes = main(await page.get("/search", params={"q": "parcels hallway", "kind": "changes"}))
    assert '<input type="date" id="since" name="since"' in changes
    assert 'aria-pressed="true">Changes</button>' in changes
    first = hits(changes)[0]
    assert '<p class="caption caption--act">' in first
    assert '<span class="tag tag--kind-inserted">Inserted</span>' in first
    assert "In-force date not recorded" in first
    assert not VERSION_KEY.search(changes)


async def test_svc_search_page_the_scope_switch_keeps_the_query_and_filters(
    page: AsyncClient,
) -> None:
    params = {"q": "bins", "kind": "changes", "act": "toy/house-rules", "since": "2020-01-01"}
    body = main(await page.get("/search", params=params))
    group = '<div class="scope" role="group" aria-label="Search in">'
    assert body.count(group) == 1 and not re.search(r'<form[^>]*role="group"', body)
    scope = body.split(group, 1)[0].rsplit("<form", 1)[1] + body.split(group, 1)[1]
    scope = scope.split("</form>", 1)[0]
    assert '<input type="hidden" name="q" value="bins">' in scope
    assert '<input type="hidden" name="act" value="toy/house-rules">' in scope
    assert '<input type="hidden" name="since" value="2020-01-01">' in scope
    assert 'name="kind" value="provisions" aria-pressed="false">Provisions</button>' in scope


async def test_svc_search_page_newest_first_round_trips_through_every_form(
    page: AsyncClient,
) -> None:
    params = {"q": "parcels hallway", "kind": "changes", "order": "newest"}
    body = main(await page.get("/search", params=params))
    assert "<h2>Best 12 changes for “parcels hallway”, newest first</h2>" in body
    assert "<summary>Filters <span>every act · any date · newest first</span>" in body
    assert '<option value="newest" selected>Newest in force first</option>' in body
    newest = '<input type="hidden" name="order" value="newest">'
    scope = body.split('<div class="controls">', 1)[1].split("</form>", 1)[0]
    pager = body.split('<form class="pager"', 1)[1].split("</form>", 1)[0]
    assert newest in scope and newest in pager
    chip = body.split('<ul class="chips">', 1)[1].split("</ul>", 1)[0]
    assert "Remove the order </span>newest first</button>" in chip and newest not in chip
    later = main(await page.get("/search", params={**params, "cursor": "10"}))
    assert "That is every match the search keeps (best 12)." in later
    assert newest in later.split('<form class="pager"', 1)[1]
    provisions = main(await page.get("/search", params={**params, "kind": "provisions"}))
    assert 'name="order"' not in provisions and "newest first" not in provisions
    odd = main(await page.get("/search", params={**params, "order": "oldest"}))
    assert "newest first" not in odd and '<option value="best" selected>' in odd


async def test_svc_search_page_a_modified_change_shows_its_redline_and_full_redline(
    page: AsyncClient,
) -> None:
    body = main(await page.get("/search", params={"q": "bins", "kind": "changes"}))
    row = next(hit for hit in hits(body) if "excerpt--redline" in hit)
    assert (
        '<p class="excerpt excerpt--redline">The <mark>bins</mark> go out on'
        "<del> Monday</del><ins> Tuesday</ins> evening.</p>"
    ) in row
    page_url = f"{SITE_URL}/acts/house-rules/v2/#v2-ar-2"
    assert '<span class="ttl"><mark>Bins</mark></span>' in row
    assert (
        f'<p class="meta">In-force date not recorded · <a href="{page_url}">Full redline</a> · '
        in row
    )
    assert (
        f'<p class="also">Also changed: <a href="{SITE_URL}/acts/house-rules/v3/#v3-ar-2">'
        "Art. 2</a>, in-force date not recorded</p>"
    ) in row


async def test_svc_search_page_says_nothing_of_similarity_without_a_similar_row(
    page_client: Opener,
) -> None:
    async with page_client(None) as http:
        body = main(await http.get("/search", params={"q": "eleven"}))
    assert hits(body) and "tag--similar" not in body
    assert 'id="about-similar"' not in body and SIMILARITY_NOTE not in body
    assert 'href="#about-similar"' not in body


async def test_svc_search_page_filters_show_as_chips_and_clear(page: AsyncClient) -> None:
    params = {"q": "parcels hallway", "kind": "changes", "act": "toy/house-rules"}
    body = main(await page.get("/search", params={**params, "sector": "Housing"}))
    assert '<details class="refine" open>' in body
    assert "<summary>Filters <span>House Rules of Flat 3B · Housing · any date</span>" in body
    assert "Remove the filter </span>in House Rules of Flat 3B</button>" in body
    assert "Remove the filter </span>in the sector Housing</button>" in body
    assert 'name="clear" value="1">Clear filters</button>' in body
    cleared = main(await page.get("/search", params={**params, "clear": "1"}))
    assert '<details class="refine">' in cleared and 'class="chip"' not in cleared
    unknown = main(await page.get("/search", params={"q": "eleven", "sector": "Mars"}))
    assert 'class="chip"' not in unknown


async def test_svc_search_page_the_pager_is_a_form(page: AsyncClient) -> None:
    body = main(await page.get("/search", params={"q": "parcels hallway", "kind": "changes"}))
    assert "Results 1\u201310 of the best 12" in body
    assert 'name="cursor" value="10">Next →</button>' in body
    later = main(
        await page.get(
            "/search", params={"q": "parcels hallway", "kind": "changes", "cursor": "10"}
        )
    )
    assert 'name="cursor" value="0">← Previous</button>' in later
    assert "That is every match the search keeps (best 12)." in later


async def test_svc_search_page_says_when_it_is_keyword_only(page_client: Opener) -> None:
    async with page_client(FailingEmbedder()) as http:
        response = await http.get("/search", params={"q": "eleven"})
    assert response.status_code == 200
    body = main(response)
    assert body.count(KEYWORD_ONLY) == 1 and '<div class="banner banner--info"' in body


async def test_svc_search_page_nothing_found_offers_what_to_try(
    page_client: Opener, ready: Db
) -> None:
    async with page_client(None) as http:
        response = await http.get(
            "/search", params={"q": "xylophone", "kind": "changes", "since": "2020-01-01"}
        )
    rows = await logged(ready)
    body = main(response)
    assert response.status_code == 200
    assert "Nothing matched “xylophone” in Changes since 1 January 2020." in body
    tried = body.split("Try instead:", 1)[1].split("</div>", 1)[0]
    assert BUTTON.findall(tried) == ["Search Provisions instead", "Drop the date"]
    assert '<section class="doors ways"' in body and 'href="/api/"' in body
    assert [row[1:] for row in rows] == [("site", "changes", "xylophone", 0)]


async def test_svc_search_page_words_that_match_nothing_show_the_card_then_the_nearest(
    page: AsyncClient, ready: Db
) -> None:
    body = main(await page.get("/search", params={"q": "xqzvplm frobnicate"}))
    card = body.index("<h2>Nothing matched</h2>")
    tried = body.index("Try instead:")
    nearest = body.index("<h2>Nearest by meaning, may be unrelated</h2>")
    assert card < tried < nearest < body.index('<ol class="hits">')
    assert "Nothing matched “xqzvplm frobnicate” in Provisions." in body
    assert "Best " not in body and "of the best" not in body
    assert re.search(r"Results 1\u2013\d+ of the nearest \d+", body)
    assert all("tag--similar" in hit for hit in hits(body))
    assert '<section class="doors ways"' not in body
    assert [row[1:] for row in await logged(ready)] == [
        ("site", "provisions", "xqzvplm frobnicate", 0)
    ]


async def test_svc_search_page_links_no_search_address(page: AsyncClient) -> None:
    for params in (
        {},
        {"q": "rules"},
        {"q": "eleven"},
        {"q": "House Rules of Flat 3B Art. 1"},
        {"q": "parcels hallway", "kind": "changes", "act": "toy/house-rules"},
        {"q": "xylophone"},
        {"q": "xqzvplm frobnicate"},
        {"q": "bins", "kind": "changes", "order": "newest", "since": "2020-01-01"},
    ):
        response = await page.get("/search", params=params)
        for href in HREF.findall(response.text):
            assert "/search?" not in href and not href.rstrip("/").endswith("/search"), href


async def test_svc_search_page_escapes_the_query(page: AsyncClient) -> None:
    response = await page.get("/search", params={"q": "<b>bins</b>"})
    assert response.status_code == 200
    assert "<b>bins</b>" not in response.text
    assert "&lt;b&gt;bins&lt;/b&gt;" in response.text


async def test_svc_search_page_a_bad_date_is_said_beside_its_field(page: AsyncClient) -> None:
    response = await page.get(
        "/search", params={"q": "parcels hallway", "kind": "changes", "since": "yesterday"}
    )
    assert response.status_code == 200
    body = main(response)
    refine = body.split('<details class="refine" open>', 1)[1].split("</details>", 1)[0]
    assert 'id="since-problem"' in refine and "The date was not read" in refine
    assert "Art. 4" in body


async def test_svc_search_page_head_is_not_logged(page: AsyncClient, ready: Db) -> None:
    response = await page.head("/search", params={"q": "eleven"})
    assert response.status_code == 200
    assert response.headers["x-robots-tag"] == "noindex, follow"
    assert await logged(ready) == []


async def test_svc_search_page_shares_the_api_limit(
    opened: ServiceSettings, clock: FixedClock, ready: Db
) -> None:
    app = create_search_app(opened, clock=clock, embedder=None, db=ready)
    one = {CLIENT_HEADER: "203.0.113.9"}
    for _ in range(PER_MINUTE):
        assert app.state.search_window.hit("203.0.113.9")
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url=SITE_URL) as client,
    ):
        refused = await client.get("/search", params={"q": "bins"}, headers=one)
        api = await client.get("/search/v1/provisions", params={"q": "bins"}, headers=one)
    assert refused.status_code == 429
    assert refused.headers["retry-after"] == "60"
    assert refused.headers["x-robots-tag"] == "noindex, follow"
    assert "Too many searches" in main(refused) and '<div class="notice">' in main(refused)
    assert api.status_code == 429
    assert await logged(ready) == []


async def test_svc_search_page_groups_a_published_twin_under_the_higher_ranked_row(
    opened: ServiceSettings, clock: FixedClock, ready: Db, tmp_path: Path
) -> None:
    assert opened.shell is not None
    shell = tmp_path / opened.shell.name
    shutil.copyfile(opened.shell, shell)
    write_map(tmp_path)
    app = create_search_app(
        opened.model_copy(update={"shell": shell}), clock=clock, embedder=FakeEmbedder(), db=ready
    )
    transport = ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=transport, base_url=SITE_URL) as client,
    ):
        body = main(await client.get("/search", params={"q": "eleven"}))
    rows = hits(body)
    assert "Best 6 provisions for “eleven”" in body and "Results 1\u20136 of the best 6" in body
    assert len(rows) == 5
    assert rows[0].count('<p class="twin">') == 1
    assert (
        '<p class="twin">Textually similar: '
        f'<a href="{SITE_URL}/acts/garden-rules/">Art. 1, Garden Rules of Flat 3B</a></p>'
    ) in rows[0]
    assert not any("Hedges" in row for row in rows)
    assert body.count("Textually similar") == 2 and str(escape(TWIN_LINE)) in body
    assert "equivalent" not in body.lower() and "same effect" not in body.lower()


async def test_svc_search_page_without_twin_maps_lists_every_row(page: AsyncClient) -> None:
    body = main(await page.get("/search", params={"q": "eleven"}))
    assert len(hits(body)) == 6 and 'class="twin"' not in body
    assert str(escape(TWIN_LINE)) not in body
