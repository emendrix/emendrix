"""`/privacy/` and `/terms/`: what this instance keeps about a reader, and how it may be used.

Both are prose pages one rung below home, linked from every page's footer, and both are pure
functions of the build's inputs. A section the build cannot stand behind is left out rather than
hedged: the search log and the public usage counts are described with a link only on a build
with `--search`, since the search service keeps both, and the account service's notice is linked
only on a build with `--accounts`. Without a search service the MCP server counts nothing, and
the privacy page says so.

The operator's name and address are not printed here. They are deployment facts, and the rule
held by `test_site_build.py` is that exactly one page, `/about/`, names them; these pages say
whether any was configured and send a reader to that section, so a build given none says so
rather than leaving a blank where a person should be.

The disclaimer is the footer's, as on every page; "Not legal advice" on the terms page says the
same thing in its own words rather than printing the constant twice on one screen.

No clock, no network, no model call, like every other page here.
"""

from __future__ import annotations

from emendrix.site_.chrome import PageChrome, page, repository_links
from emendrix.site_.feeds import feed_path, feed_title
from emendrix.site_.identity import page_masthead
from emendrix.site_.inputs import SiteInputs
from emendrix.site_.markup import Html, escape, inline, join
from emendrix.site_.pages import legal_prose as prose
from emendrix.site_.urls import depth_of, up

__all__ = ["PRIVACY_PATH", "TERMS_PATH", "render_privacy", "render_terms"]

PRIVACY_PATH = "privacy/"
TERMS_PATH = "terms/"
_ROOT = up(depth_of(PRIVACY_PATH))
"""Both pages sit one directory down, so every internal link on them climbs once."""
_FEEDS = ((feed_path(None), feed_title(None)),)
"""The site-wide feed, which every page advertises in its head."""


def _para(text: str, **links: Html) -> Html:
    """One paragraph of `legal_prose`, escaped, its placeholders filled with the links given."""
    return Html(f"<p>{inline(text).format(**links)}</p>")


def _link(path: str, words: str) -> Html:
    return Html(f'<a href="{_ROOT}{path}">{escape(words)}</a>')


def _write_to(chrome: PageChrome) -> Html:
    """The about page's section when anything was configured, else that nothing was."""
    about = Html(f'<a href="{_ROOT}about/#who">the about page</a>')
    if chrome.contact:
        return _para(prose.WRITE_TO, about=about)
    if chrome.operator or chrome.operator_url:
        return _para(prose.WRITE_NAMED, about=about)
    return _para(prose.NOBODY)


def render_privacy(site: SiteInputs) -> Html:
    """The privacy page. Deterministic: same inputs, same bytes, no clock, no network."""
    usage = _link("usage/", "/usage/")
    counts = _para(prose.COUNTS_KEPT, usage=usage) if site.search else _para(prose.COUNTS_UNKEPT)
    search = (Html("<h2>Search</h2>"), _para(prose.SEARCH)) if site.search else ()
    accounts = (
        (
            Html("<h2>Accounts</h2>"),
            _para(prose.ACCOUNTS, notice=_link("account/privacy", "/account/privacy")),
        )
        if site.accounts
        else ()
    )
    body = join(
        (
            *page_masthead("prose", "Privacy", "What is kept about a reader", PRIVACY_PATH),
            Html(f'<p class="lede">{escape(prose.PRIVACY_LEDE)}</p>'),
            Html("<h2>This site</h2>"),
            _para(prose.PAGES),
            Html("<h2>The MCP server</h2>"),
            _para(prose.COUNTS),
            _para(prose.WINDOW),
            counts,
            *search,
            *accounts,
            Html("<h2>Who to write to</h2>"),
            _write_to(site.chrome),
            Html(
                f"<p>How the site and its services may be used is on "
                f"{_link(TERMS_PATH, 'the terms page')}.</p>"
            ),
        ),
        "\n",
    )
    return page(
        title="Privacy — emendrix",
        description=(
            "What emendrix keeps about the people and programs that read it, and for how long."
        ),
        body=body,
        path=PRIVACY_PATH,
        chrome=site.chrome,
        feeds=_FEEDS,
    )


def render_terms(site: SiteInputs) -> Html:
    """The terms page. Deterministic: same inputs, same bytes, no clock, no network."""
    chrome = site.chrome
    source, _ = repository_links(chrome)
    data = (
        (_para(prose.DATA, methodology=_link("methodology/#built", "the methodology page")),)
        if chrome.changelogs_url
        else ()
    )
    body = join(
        (
            *page_masthead("prose", "Terms", "Terms of use", TERMS_PATH),
            Html(f'<p class="lede">{escape(prose.TERMS_LEDE)}</p>'),
            Html("<h2>What this is</h2>"),
            _para(prose.WHAT_THIS_IS),
            Html("<h2>Not legal advice</h2>"),
            _para(prose.NOT_ADVICE),
            Html("<h2>Use</h2>"),
            _para(prose.USE),
            _para(prose.BUDGET),
            _para(prose.BULK),
            Html(
                f"<p>What is kept about a reader, and the counts the MCP server keeps, are on "
                f"{_link(PRIVACY_PATH, 'the privacy page')}.</p>"
            ),
            Html("<h2>Sources</h2>"),
            _para(prose.SOURCES),
            *data,
            Html("<h2>Code</h2>"),
            _para(prose.CODE, source=source),
        ),
        "\n",
    )
    return page(
        title="Terms — emendrix",
        description="The terms on which emendrix's pages, files and MCP server may be used.",
        body=body,
        path=TERMS_PATH,
        chrome=chrome,
        feeds=_FEEDS,
    )
