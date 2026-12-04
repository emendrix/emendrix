"""The shell every page shares: disclaimer, relative links, no third-party requests."""

from __future__ import annotations

from datetime import date

from helpers import text_of

from emendrix import DISCLAIMER
from emendrix.site_.chrome import PageChrome, account_link, connect_link, nav_links, page
from emendrix.site_.fingerprint import SCRIPT, STYLESHEET
from emendrix.site_.markup import Html, escape

GENERATED = date(2026, 8, 9)


def _page(path: str = "", repo_url: str = "", changelogs_url: str = "") -> str:
    return page(
        title="t",
        description="d",
        body=Html("<p>body</p>"),
        path=path,
        chrome=PageChrome(generated_on=GENERATED, repo_url=repo_url, changelogs_url=changelogs_url),
    )


def test_every_page_carries_the_disclaimer_and_the_generated_date() -> None:
    rendered = _page()
    assert escape(DISCLAIMER) in text_of(rendered)
    assert "Not legal advice" in rendered
    assert "2026-08-09" in rendered


def test_the_disclaimer_says_not_legal_advice_once_with_its_lead_in_bold() -> None:
    """The paragraph led with a bolded `Not legal advice.` and then printed the constant,
    which itself opens `Not legal advice:`, so a reader met the phrase twice in one line.
    Only the emphasis moved: the words are the constant's own, in its own order.
    """
    paragraph = _page().split('<p class="disclaimer">')[1].split("</p>")[0]
    assert paragraph.count("Not legal advice") == 1
    assert "<strong>Not legal advice:</strong>" in paragraph
    assert escape(DISCLAIMER) in text_of(paragraph)


def test_the_header_carries_the_seven_destinations_in_one_order() -> None:
    """Two rosters, the list of dates ahead, the two prose pages, the feeds and the API.

    Pinned as one string because the order is the decision: `Amending acts` sits beside `All
    acts` because the two are the site's two rosters, and a reader who has just met an
    amending act's name on a version page looks for it next to where the acts are. `Dates ahead`
    follows them because it is the third view of the corpus and the only one facing forward;
    everything after it is about the site rather than about the corpus. `API` closes the bar
    beside `Feeds`, the two being the ways to take the record away.
    """
    assert (
        '<nav aria-label="Site"><a href="acts/">All acts</a> '
        '<a href="amendments/">Amending acts</a> '
        '<a href="dates/">Dates ahead</a> '
        '<a href="methodology/">Methodology</a> '
        '<a href="about/">About</a> '
        '<a href="feeds/">Feeds</a> '
        '<a href="api/">API</a></nav>' in nav_links(0)
    )


def test_the_account_link_closes_the_header_after_search_and_leaves_the_nav_alone() -> None:
    """The service fills the slot after the search mount and the connect link, so the
    navigation is the same bytes."""
    linked, plain = nav_links(0, accounts=True), nav_links(0)
    assert linked.endswith(
        f'<div id="search" data-root=""></div>{connect_link("")}{account_link("")}</header>'
    )
    assert account_link("") == '<a class="account" href="account/">Account</a>'

    def nav(header: str) -> str:
        return header.split('<nav aria-label="Site">', 1)[1].split("</nav>", 1)[0]

    assert nav(linked) == nav(plain)
    assert "account/" not in plain


def test_the_connect_link_sits_outside_the_nav_on_every_page_after_search() -> None:
    """A filled pill after the search mount, linking `connect/` under the page's own climb; the
    nav's bytes do not move, because the link is not one of the seven destinations."""
    for depth, root in ((0, ""), (2, "../../")):
        header = nav_links(depth)
        assert header.endswith(f"></div>{connect_link(root)}</header>")
        assert header.count('class="connect"') == 1
        assert f'href="{root}connect/"' not in header.split("</nav>", 1)[0]
        assert header.split("</nav>", 1)[0].endswith('<a href="' + root + 'api/">API</a>')
    assert connect_link("/site/").startswith('<a class="connect" href="/site/connect/">')


def test_the_connect_link_is_current_on_the_connect_page_alone() -> None:
    """Its accessible name is the long label on every page; the short one is hidden from it."""
    marked = nav_links(1, "connect/")
    assert '<a class="connect" href="../connect/" aria-current="page">' in marked
    assert marked.count('aria-current="page"') == 1
    for section in ("", "acts/", "api/"):
        assert 'class="connect" href="../connect/">' in nav_links(1, section), section
    link = connect_link("")
    assert '<span class="connect-long">Connect your AI</span>' in link
    assert '<span class="connect-short" aria-hidden="true">Connect AI</span>' in link
    assert "#" not in link and "fill=" not in link and "stroke=" not in link


def test_the_api_link_marks_itself_on_the_api_page_and_nowhere_else() -> None:
    marked = nav_links(1, "api/")
    assert marked.count('aria-current="page"') == 1
    assert '<a href="../api/" aria-current="page">API</a>' in marked
    for section in ("", "acts/", "amendments/", "dates/", "methodology/", "about/", "feeds/"):
        assert '<a href="../api/">API</a>' in nav_links(1, section), section


def test_the_footer_links_the_api_page_from_whatever_depth_the_page_sits_at() -> None:
    """One sentence, inside the paragraph that already says what the site does, so the
    footer stays one paragraph after the disclaimer."""
    for path, root in (("", ""), ("about/", "../"), ("acts/x/y/", "../../../")):
        footer = _page(path=path).split("<footer>")[1]
        assert f'served as <a href="{root}api/">JSON and to model clients over MCP</a>.' in footer
        assert footer.count("<p>") == 1
    assert '<a href="/sub/api/">JSON and to model clients over MCP</a>' in _at("404.html", "/sub/")


def test_the_header_marks_the_section_a_page_belongs_to_and_only_that_one() -> None:
    """An act, a version and a provision all sit under `acts/`, so the roster link is marked;
    a page in no section, home or the not-found page, marks nothing."""
    marked = nav_links(2, "acts/")
    assert marked.count('aria-current="page"') == 1
    assert '<a href="../../acts/" aria-current="page">All acts</a>' in marked
    assert 'aria-current="page"' not in nav_links(0)


def test_the_footer_links_the_about_page_from_whatever_depth_the_page_sits_at() -> None:
    assert 'href="about/">About this site</a>' in _page()
    assert 'href="../../about/">About this site</a>' in _page(path="acts/x/")
    assert 'href="../about/">About</a>' in nav_links(1)


def test_the_footer_links_the_privacy_and_terms_pages_from_whatever_depth() -> None:
    """Beside "About this site", in the one paragraph after the disclaimer, on every page."""
    for path, root in (("", ""), ("about/", "../"), ("acts/x/y/", "../../../")):
        footer = _page(path=path).split("<footer>")[1]
        assert (
            f'<a href="{root}about/">About this site</a>, <a href="{root}privacy/">privacy</a> '
            f'and <a href="{root}terms/">terms of use</a>.</p>'
        ) in footer
        assert footer.count("<p>") == 1
    assert '<a href="/sub/privacy/">privacy</a>' in _at("404.html", "/sub/")


def test_the_path_prefixes_every_internal_link_and_asset() -> None:
    """The two content-addressed names come from `fingerprint`, never from a literal here.

    A hard-coded digest would be a second spelling of the one name the builder writes, and it
    would pass on the day somebody changed the naming and forgot this file.
    """
    rendered = _page(path="acts/x/")
    assert f'<link rel="stylesheet" href="../../{STYLESHEET}">' in rendered
    assert f'<script defer src="../../{SCRIPT}"></script>' in rendered
    assert 'href="../../acts/"' in rendered
    assert 'data-root="../../"' in nav_links(2)


def test_no_external_asset_and_no_analytics() -> None:
    rendered = _page()
    for banned in ("http://", "@import", "<iframe", "googleapis", "google-analytics"):
        assert banned not in rendered
    # The word itself does appear, exactly once, in the footer's promise that there is none
    # of it; a second occurrence would mean something on the page had grown a tracker.
    assert rendered.count("analytics") == 1
    assert "no cookies, no analytics, no third-party requests" in rendered


def test_repo_url_is_a_link_only_when_configured() -> None:
    assert "<a href" not in _page().split("<footer>")[1].split("Not legal advice")[0]
    assert "the emendrix repository" in _page()
    linked = _page(repo_url="https://example.invalid/emendrix")
    assert '<a href="https://example.invalid/emendrix">' in linked


def test_changelogs_url_is_a_link_only_when_configured() -> None:
    assert "<a href" not in _page().split("<footer>")[1].split("Not legal advice")[0]
    assert "the changelog repository" in _page()
    linked = _page(changelogs_url="https://example.invalid/changelogs")
    assert '<a href="https://example.invalid/changelogs">' in linked


def _at(path: str, root: str | None) -> str:
    return page(
        title="t",
        description="d",
        body=Html("<p>body</p>"),
        path=path,
        chrome=PageChrome(generated_on=GENERATED),
        root=root,
    )


def test_an_unset_root_is_the_relative_climb_the_path_implies() -> None:
    """Only the not-found page passes a root; every other page must render as it did before
    the parameter existed, which is the relative climb its own path implies."""
    default = _page(path="acts/x/y/")
    assert _at("acts/x/y/", None) == default
    assert _at("acts/x/y/", "../../../") == default
    assert 'href="/' not in default
    assert 'src="/' not in default
    assert nav_links(3) == nav_links(3, "", None) == nav_links(3, "", "../../../")


def test_a_root_given_reaches_every_reference_the_shell_writes() -> None:
    rendered = _at("404.html", "/sub/")
    assert f'<link rel="stylesheet" href="/sub/{STYLESHEET}">' in rendered
    assert f'<script defer src="/sub/{SCRIPT}"></script>' in rendered
    assert '<link rel="icon" href="/sub/icon.svg"' in rendered
    assert '<a class="wordmark" href="/sub/">' in rendered
    assert 'data-root="/sub/"' in rendered
    assert 'href="/sub/about/">About this site</a>' in rendered
