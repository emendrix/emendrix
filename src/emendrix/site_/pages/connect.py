"""`/connect/`: from "what is this?" to a connected AI client and a first question.

Under the lede, one line gives the server's address, then six tiles, one per kind of client, each
opening a panel of dated steps with the values to paste; then a check that it works, example
questions, the rows an AI is handed, what it will and won't do, and a line for developers. Every
value to paste is built here from `canonical_url(site.site_url, "mcp")`, the address `/api/` and
`llms.txt` name, so the page cannot send a reader to an endpoint the deployment does not serve.
Without a site URL the address is not known: the page says so, as `/api/` does, and shows no
install value and no check at all.

Complete without the script. The tiles are in-page links over six stacked panels, every value
is a selectable `<pre>`, and every question a quotation one click selects whole. The site's one
script adds a copy button to each `[data-copy]` and turns the tiles into tabs; it adds nothing
the sheet has not already made room for, so enhancing moves nothing.

The disclaimer is the footer's, as on every page; the scope section ends with one plain
sentence rather than a second copy of it.

No clock, no network, no model call: the vendor steps carry the date they were read on as a
constant, and the questions and rows are pure functions of the build's inputs.
"""

from __future__ import annotations

import base64
import json
from typing import Final
from urllib.parse import quote

from emendrix.site_.chrome import page
from emendrix.site_.clocks import human_date
from emendrix.site_.feeds import feed_path, feed_title
from emendrix.site_.head import canonical_url
from emendrix.site_.identity import masthead
from emendrix.site_.inputs import SiteInputs
from emendrix.site_.llms import LLMS
from emendrix.site_.markup import Html, count, escape, inline, join
from emendrix.site_.pages.api_prose import NO_ENDPOINT
from emendrix.site_.pages.connect_asks import asks, receives
from emendrix.site_.pages.connect_glyph import GLYPH
from emendrix.site_.pages.connect_prose import (
    ADDRESS_LABEL,
    ADDRESS_NOTE,
    CAPTION,
    CHECKED_LINE,
    CHECKED_ON,
    CLIENTS,
    DESCRIPTION,
    HEADING,
    LEDE,
    SCOPE_SENTENCE,
    TITLE,
    WILL,
    WONT,
    Client,
    Step,
    ValueKey,
)
from emendrix.site_.trail import page_trail
from emendrix.site_.urls import depth_of, up
from emendrix.site_.wellknown import CARD_PATH

__all__ = ["cursor_link", "render_connect"]

_PATH: Final = "connect/"
_DEPTH: Final = depth_of(_PATH)


def cursor_link(endpoint: str) -> str:
    """Cursor's install link: the server's config as base64 JSON, URL-quoted for the query."""
    config = json.dumps({"url": endpoint}, separators=(",", ":")).encode("utf-8")
    encoded = quote(base64.b64encode(config).decode("ascii"), safe="")
    return f"cursor://anysphere.cursor-deeplink/mcp/install?name=emendrix&config={encoded}"


def _values(site_url: str) -> dict[ValueKey, str]:
    """Every value a panel shows, each built from the one endpoint this site serves."""
    endpoint = canonical_url(site_url, "mcp")
    server = {"type": "http", "url": endpoint}
    vscode = json.dumps({"name": "emendrix", **server}, separators=(",", ":"))
    return {
        "endpoint": endpoint,
        "claude": f"claude mcp add --transport http emendrix {endpoint}",
        "llms": f"Read {canonical_url(site_url, LLMS)} and connect to the Emendrix MCP server.",
        "cursor": json.dumps({"mcpServers": {"emendrix": {"url": endpoint}}}, indent=2),
        "vscode": f"code --add-mcp '{vscode}'",
        "config": json.dumps({"mcpServers": {"emendrix": server}}, indent=2),
    }


def _install(value: str, *, line: bool = False) -> Html:
    kind = "install install--line" if line else "install"
    return Html(f'<div class="{kind}"><pre><code data-copy>{escape(value)}</code></pre></div>')


def _step(step: Step, values: dict[ValueKey, str], *, item: bool) -> Html:
    text = inline(step.text)
    if step.button:
        button = Html(
            f'<a class="button button--big" href="{escape(cursor_link(values["endpoint"]))}">'
            f"{GLYPH}Add to Cursor</a>"
        )
        text = Html(f"{button}<br>{text}")
    # Indented under a numbered step, even the endpoint wraps beside a button on a phone.
    line = step.value == "endpoint" and not item
    box = _install(values[step.value], line=line) if step.value else Html("")
    return Html(f"<li>{text}{box}</li>" if item else f"<p>{text}</p>{box}")


def _panel(client: Client, values: dict[ValueKey, str], checked: str) -> Html:
    lines = [
        Html(
            f'<section class="client" id="{client.slug}" aria-labelledby="{client.slug}-h">'
            f'\n<h3 id="{client.slug}-h">{escape(client.heading)}</h3>'
        )
    ]
    if client.note:
        lines.append(
            Html(f'<p class="client-note">{inline(client.note.format(checked=checked))}</p>')
        )
    if client.steps:
        items = join((_step(step, values, item=True) for step in client.steps), "\n")
        lines.append(Html(f'<ol class="how">\n{items}\n</ol>'))
    lines.extend(_step(step, values, item=False) for step in client.then)
    if client.dated:
        lines.append(Html(f'<p class="checked">{escape(CHECKED_LINE.format(checked=checked))}</p>'))
    lines.append(Html("</section>"))
    return join(lines, "\n")


def _picker(values: dict[ValueKey, str]) -> list[Html]:
    checked = human_date(CHECKED_ON)
    tiles = join(
        (
            Html(
                f'<li><a href="#{client.slug}"><b>{escape(client.name)}</b>'
                f"<span>{escape(client.line)}</span></a></li>"
            )
            for client in CLIENTS
        ),
        "",
    )
    return [
        Html('<h2 id="pick">Which AI do you use?</h2>'),
        Html(f'<nav class="picker" aria-label="Choose your AI"><ul>{tiles}</ul></nav>'),
        *(_panel(client, values, checked) for client in CLIENTS),
    ]


def _address(values: dict[ValueKey, str]) -> Html:
    return Html(
        f'<div class="endpoint"><span class="endpoint-label">{escape(ADDRESS_LABEL)}</span>'
        f"{_install(values['endpoint'], line=True)}"
        f'<span class="endpoint-note">{escape(ADDRESS_NOTE)}</span></div>'
    )


def _listed(anchor: str, heading: str, items: tuple[str, ...]) -> str:
    lis = "".join(f"<li>{escape(item)}</li>" for item in items)
    return (
        f'<section aria-labelledby="{anchor}"><h3 id="{anchor}">{escape(heading)}</h3>'
        f"<ul>{lis}</ul></section>"
    )


def _scope() -> list[Html]:
    return [
        Html('<h2 id="scope">' + escape("What it will and won't do") + "</h2>"),
        Html(
            '<div class="scope2">'
            + _listed("will", "It will", WILL)
            + _listed("wont", "It won't", WONT)
            + "</div>"
        ),
        Html(f'<p class="scope-note">{escape(SCOPE_SENTENCE)}</p>'),
    ]


def _developers(site: SiteInputs, root: str) -> Html:
    api = f'<a href="{root}api/#mcp">the API page</a>'
    if not site.site_url:
        return Html(
            f'<h2 id="developers">For developers</h2>\n<p>The server, its tools and its '
            f"resources are described on {api}.</p>"
        )
    llms = f'<a href="{root}{LLMS}">{LLMS}</a>'
    card = f'<a href="{root}{CARD_PATH}">the server card</a>'
    return Html(
        f'<h2 id="developers">For developers</h2>\n<p>The server, its tools and its resources '
        f"are described on {api}, in {llms} and in {card}.</p>"
    )


def render_connect(site: SiteInputs) -> Html:
    """The page at `connect/`. Same inputs, same bytes, no clock, no network."""
    root = up(_DEPTH)
    soon = " in about a minute" if site.site_url else ""
    lede = LEDE.format(soon=soon, acts=count(len(site.acts), "watched EU act"))
    lines = [
        *masthead("prose", page_trail(CAPTION, _PATH), _DEPTH, escape(CAPTION), escape(HEADING)),
        Html(f'<p class="lede cx-lede">{escape(lede)}</p>'),
    ]
    endpoint: str | None = None
    if site.site_url:
        values = _values(site.site_url)
        endpoint = values["endpoint"]
        lines.extend((_address(values), *_picker(values)))
    else:
        lines.append(Html(f'<p class="none">{escape(NO_ENDPOINT)}</p>'))
    lines.extend(asks(site, endpoint))
    if site.site_url:
        lines.extend(receives(site, root))
    lines.extend((*_scope(), _developers(site, root)))
    return page(
        title=TITLE,
        description=DESCRIPTION,
        body=join(lines, "\n"),
        path=_PATH,
        chrome=site.chrome,
        section=_PATH,
        feeds=((feed_path(None), feed_title(None)),),
    )
