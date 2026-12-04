"""`/llms.txt`: what the site offers a model, and how to fetch the record instead of the pages.

The file follows the llms.txt convention's shape: one `#` heading, a blockquote summary, then
`##` sections of `- [name](url): note` lines, the last of them `## Optional`. It is Markdown
read by a program, not a page: no shell, no navigation, and the disclaimer stated in its own
paragraph because there is no footer to carry it.

It adds no description of its own. The summary is `pitch.PITCH`, the section headings and the
one-line purposes are `take_away.DOORS`, the API's lede and the MCP section are the constants
`/api/` renders, and the install line is filled by the same three expressions `api_page._mcp` uses,
so a test can hold the two to one string. On a build with `--search` the `/api/` page's Search
paragraph follows the MCP section, naming the search endpoints without linking them. The words
written here are the headings of the link lists and their short notes, which name files and pages
and claim nothing measured. The routing paragraph, the request budget and the rule of one
provision's text per call reach the file inside the MCP section, so `/api/` says them too.
Beside the pages it links the MCP server's card and the two catalogs under `/.well-known/`,
whose addresses are `wellknown`'s constants. The MCP section reaches here
whole, so the contract test that holds its tool sentence to the server's registered tools holds
this file too.

Every link is absolute, built with `head.canonical_url`, because the file is read off the site
by an agent with no page to resolve a relative address against. So, like the sitemap,
`llms_txt` refuses without a site URL rather than inventing a base, and the builder writes the
file only with one. It is assembled as a string for byte-stability, with a fixed order and no
clock. Its bytes are ASCII because a static host serves `.txt` as `text/plain` with no charset,
and a reader left to guess one decodes ASCII the same way under every guess.
"""

from __future__ import annotations

import json
from textwrap import indent
from typing import Final

from emendrix import DISCLAIMER
from emendrix.site_.api_files import API_ROOT, CATALOGUE
from emendrix.site_.head import canonical_url
from emendrix.site_.inputs import SiteInputs
from emendrix.site_.pages.api_prose import CLIENTS, LEDE, MCP, SEARCH
from emendrix.site_.pages.take_away import DOORS
from emendrix.site_.pitch import PITCH
from emendrix.site_.substance_api import SUBSTANCES
from emendrix.site_.substance_doors import LLMS_DOOR
from emendrix.site_.wellknown import AI_CATALOG, API_CATALOG, CARD_PATH, ai_catalog

__all__ = ["LLMS", "llms_txt"]

LLMS: Final = "llms.txt"
"""Where the builder writes the file: the site root, which is where an agent looks for it."""

_MCP_HEADING: Final = "## mcp The MCP server"
_SEARCH_HEADING: Final = "## search-api Search"
"""The anchor-carrying first lines of `MCP` and `SEARCH`, which only `api_page._prose` reads;
the file gives each section a heading of its own."""

_UNCONFIGURED: Final = (
    "llms.txt links are absolute, so writing it needs a site URL; "
    "check `site.site_url` before asking for it"
)


def _link(site_url: str, name: str, path: str, note: str) -> str:
    return f"- [{name}]({canonical_url(site_url, path)}): {note}"


def _body(prose: str, heading: str) -> str:
    """A section of `/api/` without the heading line only that page reads."""
    body = prose.strip()
    if not body.startswith(heading):
        raise ValueError(f"the section no longer opens with {heading!r}")
    return body.removeprefix(heading).strip()


def _mcp(site_url: str) -> str:
    """The MCP section of `/api/`, its install lines filled exactly as that page fills them."""
    endpoint = canonical_url(site_url, "mcp")
    config = json.dumps({"mcpServers": {"emendrix": {"type": "http", "url": endpoint}}}, indent=2)
    clients = CLIENTS.replace("{endpoint}", endpoint).replace("{config}", indent(config, "    "))
    return f"{_body(MCP, _MCP_HEADING)}\n\n{clients.strip()}"


def llms_txt(site: SiteInputs) -> str:
    """The file, newline-terminated and ASCII. Refuses without a site URL, like the sitemap."""
    if not site.site_url:
        raise ValueError(_UNCONFIGURED)
    url = site.site_url
    files, mcp, ci = DOORS
    # Named, never linked: a search URL is answered live and `noindex`, and no static file
    # hands one out.
    search = ("## Search", _body(SEARCH, _SEARCH_HEADING)) if site.search else ()
    ai: tuple[str, ...] = ()
    if ai_catalog(site) is not None:
        ai = (_link(url, "AI catalog", AI_CATALOG, "AI Catalog listing the MCP server card"),)
    sections = (
        "# emendrix",
        f"> {PITCH}",
        DISCLAIMER,
        "The record is published three ways besides these pages: as JSON files, to model "
        "clients over MCP, and as feeds. Prefer them to reading the HTML.",
        f"## {files.name}",
        LEDE,
        "\n".join(
            (
                _link(url, files.name, files.href, files.purpose),
                _link(
                    url,
                    "Root index",
                    f"{API_ROOT}index.json",
                    "one row per act, naming its act index",
                ),
                _link(url, "Catalogue", CATALOGUE, "every watched act's names and page addresses"),
                _link(url, "Substances", SUBSTANCES, LLMS_DOOR),
                _link(url, "JSON Schemas", "api/#layout", "one per document the API serves"),
            )
        ),
        f"## {mcp.name}",
        _mcp(url),
        "\n".join(
            (
                _link(url, mcp.name, mcp.href, mcp.purpose),
                _link(
                    url,
                    "MCP server card",
                    CARD_PATH,
                    "the endpoint, version and transport as JSON, for a client that configures "
                    "itself",
                ),
                _link(
                    url,
                    "Connect a client",
                    "connect/",
                    "step-by-step setup for ChatGPT, Claude, Claude Code, Cursor and VS Code",
                ),
            )
        ),
        *search,
        f"## {ci.name}",
        "\n".join(
            (
                _link(url, "Example GitHub Actions workflow", ci.href, ci.purpose),
                _link(
                    url,
                    "Feeds",
                    "feeds/",
                    "Atom, one per act and one per touched provision, and OPML per act",
                ),
            )
        ),
        "## Optional",
        "\n".join(
            (
                _link(
                    url, "Methodology", "methodology/", "what every figure means and does not mean"
                ),
                _link(url, "About", "about/", "who runs this instance and what it is not"),
                _link(
                    url,
                    "Privacy",
                    "privacy/",
                    "what the pages and the MCP server keep, per day and with no address",
                ),
                _link(url, "Terms", "terms/", "free, as is, read-only, and the MCP budget"),
                _link(
                    url,
                    "API catalog",
                    API_CATALOG,
                    "RFC 9727 linkset naming the MCP endpoint and the JSON API",
                ),
                *ai,
            )
        ),
    )
    return "\n\n".join(sections) + "\n"
