"""The whole tree, written out. One table of files, one loop, no decisions.

```
index.html                      the front door
404.html                        what an address that matches nothing gets
style.<digest>.css              the one stylesheet every page links, named for its bytes
search.<digest>.js              the one script, copied from the package as committed
sans-400.<digest>.woff2         the sans face, regular, self-hosted and loaded by the stylesheet
sans-600.<digest>.woff2         the sans face, semibold
serif-400.<digest>.woff2        the serif face the law's own words are set in
icon.svg                        the favicon every head links
og.png                          the link-preview card, the one raster image published
robots.txt                      the crawl policy, and where the sitemap is
llms.txt                        what the site offers a model, and how to fetch the record instead
.well-known/api-catalog         the RFC 9727 catalog naming the MCP endpoint and the JSON API
.well-known/ai-catalog.json     the AI Catalog naming the MCP server's card
search-index.json               what that script fetches, prebuilt
substance-index.json            what it fetches for a number: every CAS, EC and Index No
sitemap.xml                     every page, with the date its content last moved
sitemap-substances.xml          every canonical substance page and every act's list of numbers
sitemap-twins.xml               the twins index, every pair of acts' index and every twin page
sitemap_index.xml               the one address a search engine is given, naming the sitemaps
acts/index.html                 the roster
acts/<slug>/index.html          one page per watched act: its timeline and index
acts/<slug>/<key>/index.html    one page per event: the changes and the verbatim text
acts/<slug>/<prov>/index.html   one page per touched provision: its history, newest first
amendments/index.html           every instrument a committed event names, newest first
amendments/<slug>/index.html    one page per instrument: every watched act it amended
dates/index.html                every date the amended texts name that is still ahead
methodology/index.html          what the numbers mean
about/index.html                who runs the site, and what it does on the reader's machine
feeds/index.html                what feeds exist
feeds/all.xml                   every event, newest first
feeds/<slug>.xml                one feed per act, quiet acts included
feeds/acts/<slug>/<prov>.xml    one feed per touched provision: its changes, newest first
feeds/acts/<slug>/provisions.opml  every provision feed of one act, for a feed reader's import
substances/index.html           every act whose entries print a CAS or EC number, counted
substances/acts/<slug>/index.html  one act's numbers, sorted, continued under `2/`, `3/` ...
substances/<scheme>-<value>/index.html  one number: where it appears now, and its history
twins/index.html                every pair of acts whose provisions are compared, if any is
twins/<pair>/index.html         one pair of acts: every pair of units, and the units with none
twins/<pair>/<prov>/index.html  one pair of units differing beyond numbering: where they differ
api/index.html                  the JSON API: its layout, its fields, and an example for CI
api/v1/catalogue.json           every watched act's names and the addresses of its pages
api/v1/amending.json            every amending act the record names, with its number and page
api/v1/schema/<name>.schema.json  the JSON Schema of each document the API serves
api/v1/substances.json          every number with a page, and every Index No landing on one
api/v1/substances/<scheme>-<value>.json  one number's page as data
api/v1/twins/<pair>.json        one committed twin map, its bytes unaltered
connect/index.html              how to connect an AI client to the MCP server, and what to ask it
privacy/index.html              what is kept about a reader, by the pages and by the MCP server
terms/index.html                the terms of use: free, as is, read-only, the MCP budget
```

The stylesheet, the script and the icon live at the site root because `chrome.page` links them
relative to it, and the script reads the index back from the root it was handed; move any of
them and every page below the root loads nothing. The first two carry a digest of their own
bytes in the name, and `fingerprint` is the module that says why; both names are read from
there rather than spelled again here, so what a page links and what this table writes cannot
be two strings. The font files carry a digest too and sit at the root beside the stylesheet,
because the sheet loads them by a bare relative `url()`, which resolves against the sheet and
so works from every page depth, from `file://` and from a subpath. `robots.txt`, `sitemap.xml`
and `sitemap_index.xml` sit at the root because that is the only place a crawler looks for any
of them. `llms.txt` sits there for the same reason: it is where an agent looks.

The feeds, the sitemap and `llms.txt` are the one conditional, and it is one rule rather than
three: a feed's links, a sitemap's locations and `llms.txt`'s links are all absolute, so without
a site URL `render_feed`, `sitemap_xml`, `llms_txt` and `well_known_files` refuse and no `.xml`,
`.opml`, `llms.txt` or `.well-known/` file is written. The feeds page then says so in words
rather than listing files that are not there, and `robots.txt` loses only its `Sitemap:` line,
because a crawl policy is about paths and needs no base to state one. The icon and the card are
written unconditionally: what needs a base address is the reference to an asset, never the asset,
and an unreferenced image costs a few kilobytes where a conditional costs a rule a reader has to
hold.

Determinism is the property this module exists to keep. The table is written in sorted path
order, every string arrives already newline-terminated from the renderer that made it, and
`newline="\\n"` pins the line ending so a build on Windows produces the bytes a build on Linux
produces. Nothing here reads a clock, a socket or a model: `generated_on` came in at the CLI
boundary, and everything else is a pure function of the committed artifacts.

Nothing already in `out` is read, moved or deleted. The directory belongs to the operator, who
may well keep a `CNAME`, a `.nojekyll` or the leftovers of another build in it; a generator that
tidies is a generator that eventually deletes something it did not write. So a build into a
directory a previous build wrote leaves the previous stylesheet and script sitting beside the
new ones, unreferenced by any page and a few kilobytes each. That is the deliberate cost of the
rule above, and it is also what lets a reader who is mid-request keep loading the file the page
they already have names; `docs/site.md` tells the operator when to sweep them.
"""

from __future__ import annotations

from pathlib import Path

from emendrix.site_.amending import resolve
from emendrix.site_.amending_api import amending_files
from emendrix.site_.api_files import api_files
from emendrix.site_.assets import font_files, icon_svg, og_png, search_js
from emendrix.site_.comparisons import NO_COMPARISONS, Comparisons
from emendrix.site_.discovery import (
    ROBOTS,
    SITEMAP,
    SITEMAP_INDEX,
    SITEMAP_SUBSTANCES,
    SITEMAP_TWINS,
    robots_txt,
    sitemap_index_xml,
    sitemap_substances_xml,
    sitemap_twins_xml,
    sitemap_xml,
)
from emendrix.site_.feeds import feed_path, render_feed
from emendrix.site_.fingerprint import FONTS, SCRIPT, STYLESHEET
from emendrix.site_.history import histories
from emendrix.site_.inputs import ActSite, SiteInputs
from emendrix.site_.instruments import amended_by
from emendrix.site_.llms import LLMS, llms_txt
from emendrix.site_.pages.about import render_about
from emendrix.site_.pages.account_shell import SHELL, render_account_shell
from emendrix.site_.pages.act import render_act
from emendrix.site_.pages.acts_index import render_acts_index
from emendrix.site_.pages.amendment import render_amendment_page
from emendrix.site_.pages.amendments_index import render_amendments_index
from emendrix.site_.pages.api_page import render_api_page
from emendrix.site_.pages.connect import render_connect
from emendrix.site_.pages.dates import render_dates
from emendrix.site_.pages.event import render_event_page
from emendrix.site_.pages.feeds_page import render_feeds_page
from emendrix.site_.pages.home import render_home
from emendrix.site_.pages.legal import render_privacy, render_terms
from emendrix.site_.pages.methodology import render_methodology
from emendrix.site_.pages.not_found import render_not_found
from emendrix.site_.pages.provision import render_provision_page
from emendrix.site_.pages.substance import Drawn, render_substance
from emendrix.site_.pages.substances_index import (
    PER_PAGE,
    act_lists,
    render_substance_list,
    render_substances_index,
)
from emendrix.site_.pages.texts import text_blocks
from emendrix.site_.provision_feeds import provision_feed_files
from emendrix.site_.search_index import SUBSTANCE_INDEX, search_index_json, substance_index_json
from emendrix.site_.style import STYLE
from emendrix.site_.substance_api import substance_files
from emendrix.site_.twin_pages import twin_pages
from emendrix.site_.urls import (
    act_href,
    amendment_href,
    amendments_href,
    dates_href,
    event_href,
    provision_href,
    substance_href,
    substance_list_href,
    substances_href,
)
from emendrix.site_.wellknown import well_known_files

__all__ = ["act_pages", "substance_pages", "write_site"]

INDEX = "search-index.json"
"""What the script fetches, at the root the script is handed as `data-root`. A fixed name: it
changes on every build and is served with the short lifetime the pages carry."""

ICON = "icon.svg"
CARD = "og.png"
"""The favicon and the link-preview card, both at the root every page links relative to."""


def act_pages(
    site: SiteInputs, act: ActSite, *, comparisons: Comparisons = NO_COMPARISONS
) -> dict[str, str]:
    """One act's whole page tree, path -> contents: its timeline, its events, its provisions.

    Factored out of `_files` because the scale suite needs exactly this slice, one act's index
    beside the pages it links into, without assembling the rest of the site around it, for the
    reason `entry_anchors` is one function rather than one counter per caller: the pages that
    must agree are built by the one code path the builder itself runs.

    The evidence blocks are computed here, once per entry, and handed to both kinds of page.
    An event page shows every one of its entry's blocks and a provision page shows the one
    belonging to its newest step, so a diff that would otherwise be built twice is built once
    however many pages carry it. That is the whole reason the cache exists: the texts are the
    expensive part of this tree by orders of magnitude. With a table of `comparisons` from an
    earlier build, most of those diffs are not computed at all.
    """
    blocks = {
        entry.key: text_blocks(entry, act.entries, comparisons=comparisons) for entry in act.entries
    }
    files: dict[str, str] = {f"{act_href(act.slug)}index.html": render_act(site, act)}
    for entry in act.entries:
        files[f"{event_href(act.slug, entry.key)}index.html"] = render_event_page(
            site, act, entry, blocks[entry.key]
        )
    for history in histories(act):
        path = provision_href(act.slug, history.location.canonical)
        files[f"{path}index.html"] = render_provision_page(
            site, act, history, blocks[history.steps[0].entry.key]
        )
    return files


def substance_pages(site: SiteInputs) -> dict[str, str]:
    """The substance surface, path -> contents: the index, each act's lists, each number's page,
    the second search file and the API's two kinds of file. Written whether or not any act has
    a register, so every door on the site leads to a page that says what it holds."""
    files = {
        f"{substances_href()}index.html": render_substances_index(site),
        SUBSTANCE_INDEX: substance_index_json(site),
    }
    for act, numbers in act_lists(site):
        for number in range(1, -(-len(numbers) // PER_PAGE) + 1):
            path = substance_list_href(act.slug, number)
            files[f"{path}index.html"] = render_substance_list(site, act, numbers, number)
    drawn: Drawn = {}
    for substance in site.substances.substances:
        path = substance_href(substance.scheme, substance.value)
        files[f"{path}index.html"] = render_substance(site, substance, drawn)
    files.update(substance_files(site))
    return files


def _files(site: SiteInputs, home_limit: int, comparisons: Comparisons) -> dict[str, str | bytes]:
    """Every file the site is, as `relative path -> contents`. Pure; writes nothing."""
    files: dict[str, str | bytes] = {
        "index.html": render_home(site, limit=home_limit),
        "404.html": render_not_found(site),
        STYLESHEET: STYLE,
        SCRIPT: search_js(),
        ICON: icon_svg(),
        CARD: og_png(),
        ROBOTS: robots_txt(site),
        INDEX: search_index_json(site),
        "acts/index.html": render_acts_index(site),
        f"{amendments_href()}index.html": render_amendments_index(site),
        f"{dates_href()}index.html": render_dates(site),
        "methodology/index.html": render_methodology(site),
        "about/index.html": render_about(site),
        "feeds/index.html": render_feeds_page(site),
        "api/index.html": render_api_page(site),
        "connect/index.html": render_connect(site),
        "privacy/index.html": render_privacy(site),
        "terms/index.html": render_terms(site),
    }
    files.update(api_files(site))
    files.update(amending_files(site))
    files.update(substance_pages(site))
    files.update(twin_pages(site))
    for name, content in font_files():
        files[FONTS[name]] = content
    for act in site.acts:
        files.update(act_pages(site, act, comparisons=comparisons))
    # Only an instrument a committed event names gets a page: a declared short name for one
    # nothing has been attributed to would be a page about work the corpus has not recorded.
    for key, amended in amended_by(site).items():
        files[f"{amendment_href(key)}index.html"] = render_amendment_page(
            site, resolve(site.amending, key), amended
        )
    if site.site_url:
        files[SITEMAP] = sitemap_xml(site)
        files[SITEMAP_SUBSTANCES] = sitemap_substances_xml(site)
        files[SITEMAP_TWINS] = sitemap_twins_xml(site)
        files[SITEMAP_INDEX] = sitemap_index_xml(site)
        files[LLMS] = llms_txt(site)
        files.update(well_known_files(site))
        files[feed_path(None)] = render_feed(site, None)
        for act in site.acts:
            files[feed_path(act)] = render_feed(site, act)
        files.update(provision_feed_files(site))
        if (shell := render_account_shell(site)) is not None:
            files[SHELL] = shell
    return files


def write_site(
    out: Path,
    site: SiteInputs,
    *,
    home_limit: int = 20,
    comparisons: Comparisons = NO_COMPARISONS,
) -> tuple[Path, ...]:
    """Write the site into `out` and return the relative paths written, sorted.

    Directories are created as needed and nothing else in `out` is touched: the operator owns
    that directory. Deleting the files a build did not write is the opt-in `site build --prune`,
    done after this returns by `site_.prune`. Two calls with one `SiteInputs` write
    byte-identical files, whatever table of `comparisons` either is handed.

    Bytes and text take separate branches because `write_bytes` accepts no newline argument and
    the card and the fonts must reach the tree exactly as committed, neither decoded nor
    re-encoded.
    """
    written: list[Path] = []
    for name, content in sorted(_files(site, home_limit, comparisons).items()):
        target = out / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8", newline="\n")
        written.append(Path(name))
    return tuple(written)
