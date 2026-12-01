"""What a reader gets when the address does not match anything the site publishes.

`404.html` at the site root, which is the file a static host serves for an unmatched path. It
is a real page rather than the host's generic one: it carries the shell, so it has the header
bar, the search box, the disclaimer and four links back into the site. A reader who mistyped
an act's identifier is one search away from the page they wanted, and search is the useful
thing here because the address they guessed is the one piece of information the page has.

On a build with a text search, the page also carries a form of its own to it, under one sentence,
empty however the reader arrived: the address they typed is not a query, and a field prefilled
with a path would search for the path.

It is the one page that asks not to be indexed. A search result reading "page not found" tells
a reader nothing about this site, and the page holds no content of its own to be found by.

The page names no specific act and reads no artifact. Only the shell's own footer varies with
the build, so nothing on it can go stale with respect to the corpus.

Its references are the one exception to the site's rule that every link is relative. A host
serves this file's contents under the address the reader actually typed, and leaves the browser
at that address, so a relative link, stylesheet or script resolves against it: the deeper the
mistyped path, the further everything points from where it means, and the page renders unstyled.
So when the build has a site URL, every root-bound reference on this page, the shell's included,
starts from that URL's path, `/` for a domain root and `/sub/` for a subpath, which is right from
any address on the host and from `/404.html` itself. Without a site URL they stay relative,
because such a build has no base to write them against and relative is the only form that works
at all in that mode, from `file://` included. No other page follows this one: an address it
publishes is the address it is served at, and relative is what lets the tree move.
"""

from __future__ import annotations

from urllib.parse import quote, urlsplit

from emendrix.site_.chrome import page
from emendrix.site_.feeds import feed_path, feed_title
from emendrix.site_.identity import masthead
from emendrix.site_.inputs import SiteInputs
from emendrix.site_.markup import Html, escape, join
from emendrix.site_.pages.take_away import DOORS
from emendrix.site_.substance_doors import not_found_door
from emendrix.site_.urls import depth_of, up

__all__ = ["not_found_root", "render_not_found"]

_PATH = "404.html"
_DEPTH = depth_of(_PATH)
"""The file sits at the site root, so nothing on it climbs a directory first."""

_SEARCH_FORM = (
    '<form class="stack" role="search" method="get" action="{root}search" '
    'aria-label="Search the text">\n'
    '<label for="not-found-q">Or search the text of the watched acts.</label>\n'
    '<input id="not-found-q" type="search" name="q" autocomplete="off">\n'
    '<button type="submit">Search</button>\n'
    "</form>"
)
"""A second search landmark on this page, so it is named apart from the header's."""

_PATH_SAFE = "/%:@!$()*+,;=-._~"
"""RFC 3986 path characters left as written, minus `&` and `'`, which `escape` would rewrite."""


def not_found_root(site_url: str) -> str:
    """Where this page's root-bound references start: the site URL's path, or the relative climb.

    Pure string work on the configured address; nothing is fetched or resolved. The path is
    percent-encoded apart from the characters a path may carry as they are, so the result can
    be written into an attribute with no escaping and survives `head`'s own escape unchanged.
    """
    if not site_url:
        return up(_DEPTH)
    return quote(urlsplit(site_url).path.rstrip("/") + "/", safe=_PATH_SAFE)


def render_not_found(site: SiteInputs) -> Html:
    """The not-found page. Deterministic: same inputs, same bytes, no clock, no network."""
    root = not_found_root(site.chrome.site_url)
    lines = [
        # No trail: an address that matches nothing has no place in the tree to show.
        *masthead("prose", (), _DEPTH, Html("Error 404"), Html("Page not found")),
        Html(
            '<p class="lede muted">This address does not match anything the site publishes. '
            "An act's own page carries its whole watched history, every version recorded for it "
            "in one place, so that is usually the page worth reaching for.</p>"
        ),
        not_found_door(root),
        Html("<ul>"),
        Html(f'<li><a href="{root}acts/">All watched acts</a>, the full roster</li>'),
        Html(f'<li><a href="{root}methodology/">Methodology</a>, what the numbers mean</li>'),
        Html(f'<li><a href="{root}feeds/">Feeds</a>, one per act and one for everything</li>'),
        Html(
            f'<li><a href="{root}{DOORS[0].href}">{escape(DOORS[0].name)}</a>, the record as '
            "files and over MCP</li>"
        ),
        Html("</ul>"),
    ]
    if site.search:
        lines.append(Html(_SEARCH_FORM.format(root=root)))
    return page(
        title="Page not found — emendrix",
        description=(
            "This address does not match anything emendrix publishes; the watched acts, the "
            "methodology and the feeds are all one link away."
        ),
        body=join(lines, "\n"),
        path=_PATH,
        chrome=site.chrome,
        noindex=True,
        feeds=((feed_path(None), feed_title(None)),),
        root=root,
    )
