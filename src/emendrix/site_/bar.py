"""The header bar every page opens with: the skip link, the wordmark, the destinations, search.

Split out of `chrome` on 2026-10-17, when the shell had to learn which pages ask the script for
the substance index and that module stood at the size cap. The seam is the bar itself: this
module renders the one `<header class="bar">`, the link that offers to connect an AI client and
the account link that closes it, and knows nothing of heads, footers or the disclaimer, which
stay in the shell. `chrome` re-exports these names, so a caller may import them from either
module.
"""

from __future__ import annotations

from typing import Final

from emendrix.site_.markup import Html
from emendrix.site_.pages.connect_glyph import GLYPH
from emendrix.site_.urls import up

__all__ = ["account_link", "connect_link", "nav_links"]

_SECTIONS: Final[tuple[tuple[str, str], ...]] = (
    ("acts/", "All acts"),
    ("amendments/", "Amending acts"),
    ("dates/", "Dates ahead"),
    ("methodology/", "Methodology"),
    ("about/", "About"),
    ("feeds/", "Feeds"),
    ("api/", "API"),
)
"""The header bar's destinations as `(path, name)`, in the order the bar prints them."""


def nav_links(
    depth: int,
    section: str = "",
    root: str | None = None,
    *,
    accounts: bool = False,
    substances: bool = False,
    search: bool = False,
) -> Html:
    """The header bar: the skip link, the wordmark, seven destinations, search, connect an AI.

    The order is the decision. The first two are the site's two rosters, of acts and of the
    amending acts that changed them; the third is the only one of the three facing forward, so
    it sits with them and not among the pages that are about the site rather than about the
    corpus. Everything after it describes the tool. `API` closes the bar beside `Feeds`
    because the two are the ways to take the record away from the site.

    `section` is the path of the destination the page belongs to, and that link alone carries
    `aria-current="page"`: an act, a version and a provision all sit under `acts/`, an amending
    act under `amendments/`. The sheet marks it by weight and an underline, never by colour
    alone. Home and the not-found page belong to no section and pass nothing.

    The skip link comes first in the source because that is the only thing that makes it
    useful: it is the first stop of a keyboard tab and is off-screen until it takes focus.
    An event page carries hundreds of focusable provision links, and without it every one of
    them sits between the top of the page and the first word a reader came for. The `<nav>`
    is named, because a page whose provision index is also a `<nav>` would otherwise announce
    two landmarks of the same name and leave a screen reader to guess which is which.

    `root` overrides the climb `depth` implies, for the pages `page` documents.

    After the search mount and outside `<nav>`, `connect_link` offers every page's reader the way
    to connect an AI client, and is marked current on `/connect/` alone. It is outside the
    navigation so the nav's bytes are the same with or without it, and it comes before the
    account slot so that slot still closes the bar.

    With `accounts`, `account_link` closes the bar, after the search mount and outside `<nav>`.
    The word is `Account` because it is true whether the reader is signed in or not, and the
    address shows a signed-out reader the sign-in page. It sits after search, in a slot of its
    own, so an account service can put the reader's identity there without touching the site's
    navigation.

    With `substances`, the search mount carries `data-substances`, which tells the script to
    fetch the substance index on the first keystroke rather than only for a query that opens
    with a digit: on a page about table entries, a name typed into the box is as likely to be a
    substance's as an act's. Every other page carries no attribute and its bar is unchanged.

    With `search`, the mount is itself a `GET` form to the text search under `<root>search`,
    holding a labelled field named `q`, so the box searches without JavaScript; it carries
    `data-text-search`, which tells the script to adopt that field and to offer the text search
    as the last row of its list. The form is the mount rather than a wrapper around it, so the
    sheet's `#search` rules lay out the one field either way. The address appears only as the
    form's action: no static page links a search URL, which is always answered `noindex`.
    """
    root = up(depth) if root is None else root
    current = ' aria-current="page"'
    links = " ".join(
        f'<a href="{root}{path}"{current if path == section else ""}>{name}</a>'
        for path, name in _SECTIONS
    )
    account = account_link(root) if accounts else ""
    flag = " data-substances" if substances else ""
    mount = (
        _search_form(root, flag) if search else f'<div id="search" data-root="{root}"{flag}></div>'
    )
    return Html(
        f'<a class="skip" href="#content">Skip to content</a>'
        f'<header class="bar"><a class="wordmark" href="{root or "./"}">emendrix</a>'
        f'<nav aria-label="Site">{links}</nav>{mount}'
        f"{connect_link(root, current=section == 'connect/')}{account}</header>"
    )


def _search_form(root: str, flag: str) -> str:
    return (
        f'<form id="search" data-root="{root}"{flag} data-text-search role="search" '
        f'method="get" action="{root}search">'
        '<label class="visually-hidden" for="search-q">Search the text</label>'
        '<input id="search-q" type="search" name="q" autocomplete="off" '
        'placeholder="Search the text…"></form>'
    )


def connect_link(root: str, *, current: bool = False) -> Html:
    """The header's offer to connect an AI client, under the page's own climb `root`.

    Its accessible name is always "Connect your AI": where the sheet shows the short label, the
    long one is clipped rather than hidden, and the short one is hidden from assistive
    technology. The glyph carries no paint, for the reason `connect_glyph` gives.
    """
    mark = ' aria-current="page"' if current else ""
    return Html(
        f'<a class="connect" href="{root}connect/"{mark}>{GLYPH}'
        '<span class="connect-long">Connect your AI</span>'
        '<span class="connect-short" aria-hidden="true">Connect AI</span></a>'
    )


def account_link(root: str) -> str:
    """The header's link to the account service's root, under the page's own climb `root`.

    One string for the static pages and for the account shell, which swaps exactly this for its
    marker, so the two cannot drift apart and the swap cannot miss.
    """
    return f'<a class="account" href="{root}account/">Account</a>'
