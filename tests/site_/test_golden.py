"""The committed golden tree, and the properties every page of it keeps.

The tree is built by the whole shipped command chain: `emendrix explain` writes a real
changelog into an output repository under a temporary directory from pinned fixtures and
committed cassettes, and `emendrix site build` renders the site from that repository, from
`watchlist.example.toml` and from the newest committed evaluation report. So the golden
changes exactly when the published artifact changes, which is when a reviewer should be made
to read a diff. It was read file by file on 2026-08-12 against the bar the site is held to:
legible with no context, honest about what is measured, and self-contained.

The dated record of every regeneration since, which files moved and by what, is the module
docstring of `golden_record.py`, split off on 2026-09-02 when it had grown to half of this
module and pushed it past the size cap. It stays a record: nothing is trimmed from it, and
every regeneration still adds one paragraph there, in the same form.

**It is deliberately wired to the newest report**, not to a pinned one, the same rule the
README's metrics table lives under: a new `reports/eval/*.json` breaks this suite until the
site is regenerated, so a figure on a page can never be stale with respect to the numbers the
repository publishes. A golden that fails because a figure moved is a finding to explain, never
a number to adjust.

To regenerate, from the repository root, with the path the failure message names::

    uv run pytest tests/site_/test_golden.py
    rm -rf tests/site_/golden && cp -R <the path the failure named> tests/site_/golden

Then read the diff, because that is the review.

**What the golden is not evidence of.** The act page carries a real model's prose, which makes
it read like the product. Nothing here asserts anything about explanation quality. What it
asserts is that the tree is deterministic, disclaimed, free of third-party requests, free of
the machine that built it, and correct about where law is quoted from.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from helpers import REPO, _tree, build, labelled, text_of, twinned

from emendrix import DISCLAIMER
from emendrix.site_.markup import escape
from emendrix.site_.pages.account_shell import DESCRIPTION_MARKER, FOOTER_NOTE_MARKER, SHELL

GOLDEN = Path(__file__).resolve().parent / "golden"

EURLEX = re.compile(
    r"^https://eur-lex\.europa\.eu/legal-content/EN/TXT/HTML/\?uri=CELEX:[0-9A-Za-z_-]+"
    r"(#(art_\d+[a-z]?|anx_[IVXLCDM0-9]+[A-Za-z]?))?$"
)
"""The citation URL shape verified against the live endpoint on 2026-08-06 (`eu/links.py`)."""

SVG_NS = 'xmlns="http://www.w3.org/2000/svg"'
"""The one absolute URL an SVG document must carry. It is an identifier, never fetched."""


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory, changelog_repo: Path) -> Path:
    """One build of the whole tree, shared by every test below.

    Built once because the properties are all properties of one tree and rebuilding it per
    assertion would buy nothing: byte-identity across builds is asserted next to the builder
    itself, over two directories built in the same test.

    Built with `--accounts`, so the review of the golden covers everything that flag adds: the
    watch links, the header's `Account` link, the sentence on About and the account shell. A
    build without it differs only by those, which `test_accounts.py` holds.

    Built over a copy of the repository holding the MDR/IVDR twin map and both acts' `labels/`
    files, so the review covers the twin notes, the provision lines and the labels the alinea
    rule shortens; the other suites build over the repository alone, where every level prints.
    """
    root = tmp_path_factory.mktemp("golden")
    held = labelled(twinned(changelog_repo, root), root)
    return build(root / "site", held, "--accounts", "--search")


def _pages(site: Path) -> list[Path]:
    pages = sorted(site.rglob("*.html"))
    assert pages
    return pages


def _asset(site: Path, suffix: str) -> str:
    """The one root-level file of that kind, under whatever name the build wrote it under.

    The stylesheet and the script carry a digest of their own bytes, so their names move with
    their content and nothing may pin one as a literal. Read off the tree rather than imported
    from the builder, because what these tests are about is the file the tree actually holds.
    """
    names = sorted(path.name for path in site.glob(f"*{suffix}"))
    assert len(names) == 1, names
    return names[0]


# ------------------------------------------------------------------ the golden


def test_the_committed_golden_tree_is_what_the_command_writes(site: Path) -> None:
    built = _tree(site)
    committed = _tree(GOLDEN)
    assert built == committed, (
        f"the generated tree differs from {GOLDEN}; if the change is intended, run "
        f"`rm -rf {GOLDEN} && cp -R {site} {GOLDEN}` and read the diff"
    )


# ------------------------------------------------------------------ the properties


def test_every_page_carries_the_disclaimer(site: Path) -> None:
    """The words, not the markup: the lead is bold, so the constant spans two nodes.

    Read over the tag-stripped page for that reason and no other. What is asserted is still
    the escaped constant, character for character, which is what stops the sentence being
    reworded on a page while the source of truth stays where every other output reads it.
    """
    for page in _pages(site):
        text = page.read_text(encoding="utf-8")
        assert escape(DISCLAIMER) in text_of(text), page
        assert "Not legal advice" in text, page


def test_external_links_leave_only_for_eur_lex_or_the_configured_repositories(
    tmp_path: Path, changelog_repo: Path
) -> None:
    """Built with both repository URLs, because those are the only other hosts a page may name.

    The two are on distinct hosts here so the allowlist below is exercised prefix by prefix
    rather than one prefix happening to cover both.
    """
    out = build(
        tmp_path / "site",
        changelog_repo,
        "--repo-url",
        "https://example.invalid/emendrix",
        "--changelogs-url",
        "https://data.example.invalid/changelogs",
    )
    for page in _pages(out):
        for link in re.findall(r'href="(https?://[^"]+)"', page.read_text(encoding="utf-8")):
            ok = (
                link.startswith("https://eur-lex.europa.eu/")
                or link.startswith("https://example.invalid/")
                or link.startswith("https://data.example.invalid/")
            )
            assert ok, f"{page}: {link}"


def test_every_link_to_eur_lex_says_it_leaves_the_site(site: Path) -> None:
    """Checked 2026-09-18 over a production-shaped build: the act page's own EUR-Lex link, the
    provision page's and the disclaimer's on every page were plain anchors, so a reader got the
    cue on a citation and not on the link beside it that goes to the same site."""
    seen = 0
    for page in _pages(site):
        for anchor in re.findall(
            r'<a [^>]*href="https://eur-lex[^"]*"[^>]*>', page.read_text(encoding="utf-8")
        ):
            assert anchor.startswith('<a class="ext" '), f"{page}: {anchor}"
            seen += 1
    assert seen


def test_every_citation_url_matches_the_verified_eur_lex_format(site: Path) -> None:
    """Pattern check, offline: the shape verified against the endpoint, not a request to it."""
    seen = 0
    for page in _pages(site):
        for link in re.findall(r'href="([^"]+)"', page.read_text(encoding="utf-8")):
            if "legal-content" in link:
                assert EURLEX.match(link.replace("&amp;", "&")), f"{page}: {link}"
                seen += 1
    assert seen


def test_the_only_script_is_the_committed_search_script(site: Path) -> None:
    """Every executable script on a built page is the one committed file, loaded by `src`.

    `type="application/ld+json"` is the one allowed exception, and it is narrow on purpose. An
    `ld+json` element is inert data: no browser executes it and it cannot fetch anything, which
    is precisely the property this rule exists to protect, so the rule is widened rather than
    broken. `tests/test_architecture.py` holds the same line over the sources and additionally
    pins `site_/seo.py` as the one module allowed to mint such an element.

    The name is read off the tree, so this stays an assertion that every page loads the one
    script the build wrote and cannot pass by matching a string nothing on disk answers to.
    """
    script = _asset(site, ".js")
    for page in _pages(site):
        text = page.read_text(encoding="utf-8")
        scripts = re.findall(r"<script[^>]*>", text)
        assert scripts, page
        for tag in scripts:
            if 'type="application/ld+json"' in tag:
                continue
            assert 'src="' in tag and script in tag, page


_SCRIPT = re.compile(r"<script\b.*?</script>", re.DOTALL)
"""Tags and their contents, for a check about words: `text_of` strips only the tags, so the
inline `application/ld+json` block every page carries would otherwise be read as prose."""


def test_no_page_carries_a_markdown_fence_in_its_words(site: Path) -> None:
    """A stored sentence reaches this site through `escape`, which is what it should do.

    So the sentences themselves carry no markup of any format: a backtick pair that reads as
    inline code in the Markdown changelog reads as two stray characters here, and the same
    string is stored verbatim in the JSON a consumer parses.

    **What this is not evidence of.** The golden corpus is the MDR postponement, which carries
    no unit the text comparison missed, so this property passed on the day the one sentence
    with a fence in it was still shipping. It is a floor under future strings; the checks that
    catch this class are the class guard in `tests/explain/test_textless_changes.py` and the
    rendering guard in `test_event_page.py`, which render the string that has one.
    """
    for page in _pages(site):
        words = text_of(_SCRIPT.sub("", page.read_text(encoding="utf-8")))
        assert "`" not in words, page


def test_no_page_reaches_a_third_party_or_counts_its_readers(site: Path) -> None:
    """The security story stays one sentence, and that sentence is the only place the word is.

    The footer promises no analytics; a second occurrence of the word on a page would mean
    something on it had grown a tracker, which is why the count is pinned rather than banned.
    The account shell carries a marker where that sentence stands, because the pages an
    account service renders into it set a cookie, and the service writes its own sentence.
    """
    for page in _pages(site):
        text = page.read_text(encoding="utf-8")
        for banned in ("http://", "@import", "<iframe", "googleapis", "google-analytics"):
            assert banned not in text, f"{page}: {banned}"
        if page.name == SHELL:
            assert text.count(FOOTER_NOTE_MARKER) == 1
            assert text.count(DESCRIPTION_MARKER) == 1
            assert "analytics" not in text
            continue
        assert text.count("analytics") == 1, page
        assert "no cookies, no analytics, no third-party requests" in text, page


def test_no_shipped_text_asset_reaches_a_third_party_either(site: Path) -> None:
    """The pages are only half the promise: a web font in the stylesheet is a request too.

    Since 2026-09-18 the sheet loads three self-hosted faces, so a `url(` is allowed in one form
    only, a relative fingerprinted `.woff2` the tree itself holds, and never to anywhere else.

    The feeds are excluded on purpose, because the one absolute `http://` in them is the Atom
    namespace, which is an identifier and never fetched. The icon's `xmlns` is stripped before
    the scan for exactly that reason: the SVG namespace names the language the document is
    written in and no browser ever resolves it.
    """
    for name in (_asset(site, ".css"), _asset(site, ".js"), "icon.svg"):
        text = (site / name).read_text(encoding="utf-8").replace(SVG_NS, "")
        for banned in ("http://", "https://", "@import"):
            assert banned not in text, f"{name}: {banned}"
        # A font is the one thing the sheet may load, and only by a bare fingerprinted name
        # that resolves beside it at the root, where the build wrote the file.
        for url in re.findall(r"url\(([^)]*)\)", text):
            assert re.fullmatch(r"[a-z0-9-]+\.[0-9a-f]{8}\.woff2", url), f"{name}: {url}"
            assert (site / url).is_file(), f"{name}: {url}"


_LARGEST_PAGE = ("acts/32017R0745/02017R0745-20200424/index.html", 51796)
"""The heaviest page in the committed golden, path and exact bytes, read off the tree the day
the act page split into a timeline and one page per event (2026-08-31). It is the MDR event
page, the one place the golden's verbatim text now lives. The full-tree comparison above
already pins every byte; this pins the one number that grew tenfold unnoticed on the live site,
so a page regaining that shape is a stated finding rather than a diff nobody weighs.

41 bytes lighter on 2026-09-01, when a footnote stopped being run into the sentence citing it
(`eu/formex/text.py`, `DETACHED_ELEMENTS`). Two of those bytes are the line breaks the fix
inserts into the verbatim text this page quotes; the page still lost weight overall because the
one explanation on it moved key and its re-recording is shorter prose. Neither number is a
measurement of anything, which is why only the total is pinned.

75 bytes heavier on 2026-09-02, when the event page's title stopped restating the version pair
the H2 already carries and started saying what the page holds, `9 provisions changed, in force
2020-04-24`, with the description saying the same in a sentence. The title is written three
times in the head (`<title>`, `og:title` and the JSON-LD `WebPage` name, with the description
beside each), which is where all 75 bytes went; nothing below the head moved.

1120 bytes heavier on 2026-09-02, later the same day, when each of the nine change blocks
opened with an `<h3>` of three spans and its own applies paragraph, and the page gained the
`nav.touched` list above them: nine items of a fragment link and a pill, which is most of the
growth. Nothing inside a `<details>` moved.

65 bytes heavier on 2026-09-03, when the site gained an about page. The header bar's fourth
link costs 36 bytes at this depth and the footer's closing one 47, and the disclaimer gave 18
back by no longer printing `Not legal advice` twice. Every page on the site moved by those
same three edits; only the relative paths differ, and this page is three directories down.

28 bytes heavier on 2026-09-03, later the same day, when the event's opening became its date.
The `<h2>` held the version pair in two `<code>` elements and now holds the dated words, with
the pair below it in `<p class="ident">` inside one `<code>`: 78 bytes of heading became 28,
and the new paragraph costs 78 including the line break. It is the whole markup change of that
pass on this page, paid once for the event rather than once for each of its nine blocks, which
is why the page grew by less than the heading of a single change block cost it the day before.
Nothing inside a `<details>` moved, and no anchor did.

102 bytes heavier on 2026-09-03, later again: 82 of chrome that every page on the site gained,
a skip link, the header navigation's name and the id it skips to, plus 43 for the class that
keeps `EUR-Lex` off a line break at 390px, less 23 given back by a dates line that no longer
restates the clock its own heading names.

618 bytes heavier on 2026-09-03, later again, when the event started naming the instrument
that made it. 233 of those are the `p.amending` line, the number linked to EUR-Lex with the
CELEX beside it, and 224 the recorded official title of `32020R0561` printed verbatim under it,
which is the one place on the site the words of that title appear. The rest is the head: the
title and the description each name the instrument now, and each is written three times there
(`<title>`, `og:title` and the JSON-LD `WebPage` name, with the description beside each). No
change block moved and nothing inside a `<details>` did.

157 bytes heavier on 2026-09-03, later again, when the instrument that made the event gained a
page of its own. 111 of those are the line under the act's facts, one link per named
instrument to everything that instrument amended, and 46 are the header bar's fifth link, to
the roster of those instruments, which every page on the site gained at whatever its own depth
costs. This event is the act's only one, so it carries no pager; an act with a history gains
two dated links at the foot of each of its event pages.

102 bytes heavier on 2026-09-03, later again, when each of the nine coordinates in a change
heading became a link to that provision's own page: about 11 bytes a block, a span traded for
an anchor and a relative path one directory up. This page is still the largest in the golden
and by a wide margin, which is the shape the provision pages were designed to keep: the nine
new pages weigh 6124 to 11 225 bytes each, because a provision page carries the verbatim text
of its newest step only. Nothing inside a `<details>` moved and no anchor did.

491 bytes heavier on 2026-09-03, later again, and it is two changes pulling against each
other. The page gained about 1050 bytes of wayfinding: a permalink on each of the nine change
headings (69 bytes plus the anchor it repeats), the grid wrapper and the section that holds
the blocks, the count line above the index, and the link back to the top. It gave back about
559, because the citations moved out of the sentences and into one row per change: eighteen
inline pairs became nine rows of the distinct citations, and Art. 59, whose three sentences
each cited the same single anchor, now prints that anchor once. The saving grows with the
prose, so the pages this pin exists to watch, the ones carrying hundreds of explained
changes, pay proportionally less of the 1053 than this one does.

2310 bytes heavier on 2026-09-03, later again, when every change started saying how much of
its provision moved. Eighteen figures at about 128 bytes each: one in each of the nine change
headings and one in each of the nine index items, the bulk of it the `title` sentence saying
what the characters are, repeated per figure because a title is where a reader asks. The index
items carry a weight class as well, and the count line above them gained the event's totals.
This is the most expensive markup per change the page has ever gained, and it is spent on the
one fact the type pill cannot carry: six of these nine changes are date moves of 4 to 50
characters and three are prose, which a reader could previously tell apart only by opening
nine `<details>`. Nothing inside one moved and no anchor did.

769 bytes heavier on 2026-09-04, when every change whose text moved a machine-readable date
started printing those dates under its applies line. All nine of this event's changes moved
one, so the page pays nine paragraphs of about 85 bytes: this is the postponement, and the
dates are the whole of what it did. The line is a fact about the text and never a schedule,
which is the wording `pages/prose.py` holds and the act page's own list repeats at length. No
measured figure moved with it; nothing inside a `<details>` and no anchor moved.

18 bytes heavier on 2026-09-04, when the stylesheet and the script gained a digest of their own
bytes in their names: nine characters in each of the two asset links, paid identically by every
page on the site. It buys a cache that cannot serve yesterday's stylesheet beside today's
markup, which is what the edge did serve that day, holding 14 424 bytes of it against the
origin's 22 056 under a one-day asset lifetime. No measured figure moved with it, and on this
page nothing else moved at all.

16 bytes heavier on 2026-09-05, when the count line started printing the units carrying no text
on either side as their own bucket. It is one clause of the facts line, `0 with no text`, and
this event has none of them: the three-way split is what moved, not any number on this page.
Nothing else on it moved.

42 bytes heavier on 2026-09-05, later the same day, when the header bar gained a sixth link, to
the cross-act list of the dates the amended texts name that have not arrived yet. That is the
whole of the move on this page, `<a href="../../../dates/">Dates ahead</a> ` at this depth, and
every page in the tree paid the same link at whatever its own depth costs. No measured figure
moved with it and nothing below the header did.

464 bytes heavier on 2026-09-18, when every page below home began by saying what it is and where
it sits. This page opens with a masthead: a four-rung breadcrumb ending on the version's own
name, a caption naming the page a version and linking its act, and an H1 that is the version,
`Version in force 24 April 2020` with the date inside `<time>`, where it was the act's name. The
card opening under it no longer prints the date as an H2, the H1 now saying it, which gives 30
bytes back. The header bar marks `All acts` as the current section and says `Amending acts`
where it said `Amendments`, and the JSON-LD breadcrumb names the version by those same words
instead of its pair of version codes, a few bytes shorter. No anchor, no id and no measured
figure moved, and nothing inside a `<details>` did.

332 bytes heavier on 2026-09-18, when the version page stopped opening with the card its act's
timeline prints and gained a masthead of its own. It holds `Made by` linking the amending act's
page here with EUR-Lex after it, marked as leaving the site, the official title as a lede, a
status sentence, the first-seen line in words, the tally as `9 changes in this version` with
three tags and a link to the glossary, and the two identifiers with `v1` and `v2` named once;
a `What changed` heading opens the changes and the index is labelled as changes in this
version. The facts line naming the act's key and EUR-Lex, the count run-on and the citation
mapping in the closing sentence are gone. The version's key stays the masthead's `id`, and no
anchor, no other id and no measured figure moved.

5292 bytes heavier on 2026-09-18, later again, when one change started reading as the law's
words and the machine's in two registers. Each of the nine blocks leads its heading with the
coordinate and its title, then the kind as a sentence-case tag with a comma read aloud before
it, where it opened on an uppercase pill and the characters; the characters open a facts line
beside `Applies from:`. The sentences sit under the label `Explanation, written by a model and
checked against the cited text`, each citation is marked as leaving the site for EUR-Lex and is
followed by the line saying what `v1` and `v2` are, the evidence's summary says it is text from
EUR-Lex, and its strip names both sides by role, this one dated, each code a small identifier.
The index names each provision's title after its coordinate. No anchor, no id and no measured
figure moved, and the stored text inside each `<details>` did not.

794 bytes heavier on 2026-09-18, later again, when a long version page learned to keep its
place. Its nine changes pass the six that give a page an index, so it gains the three devices
keyed to the same threshold: 208 bytes of context bar under the masthead, naming the Medical
Devices Regulation as a link to its page, `Version in force 24 April 2020` and `Index`; 19 bytes
of `id="changes-index"` on the index; and 63 bytes of `↑ Index` closing each of the nine change
blocks, 567 in all. No anchor moved, no id went, and nothing inside a `<details>` did.

69 bytes heavier on 2026-09-18, later again, when the disclaimer's EUR-Lex link started saying
it leaves the site, as every citation already did: 12 bytes of `class="ext"` and 57 of the
visually hidden ` (external, EUR-Lex)` its screen-reader words live in. Every page on the site
gained the same 69 bytes in its footer. Nothing else on this page moved.

278 bytes heavier on 2026-09-19, when an annex whose stored heading is only its coordinate
started taking its subject from the first line of its own text. MDR Annex IX is stored as
`ANNEX IX` and its text opens with `CONFORMITY ASSESSMENT BASED ON A QUALITY MANAGEMENT SYSTEM
AND ON ASSESSMENT OF TECHNICAL DOCUMENTATION`, which this page now prints twice, in the change
heading and in the index, each time 139 bytes: a space, `<span class="ttl ttl--caps">`, the
103 characters and the closing tag. No anchor moved, no id went, and nothing inside a
`<details>` did.

335 bytes heavier on 2026-09-19, later again, when the arrows beside a link's words moved into
the sheet with empty alternative text, so a screen reader names each link by its words alone.
Each of the nine permalinks gained a `title` naming it as its `aria-label` does, 28 bytes each
and 252 in all; each of the nine `Index` links closing a change gained `class="up"` and lost
`↑ `, 7 bytes each and 63 in all; `Back to top` gained `class="up-after"` and lost ` ↑`, 13; and
`What these mean` gained `class="go"` and lost ` →`, 7. No anchor moved, no id went, and nothing
inside a `<details>` did.

186 bytes lighter on 2026-09-19, later again, when the parser started storing Annex IX's subject
as its heading. That heading is in the explain prompt, so Annex IX's explanation is a new
recording: its sentence is 3 bytes longer and its citation row names the new version alone, 189
bytes shorter than the pair it replaced. The printed title did not move, because the site already
read it from the text. Neither number is a measurement of anything.

125 bytes heavier on 2026-10-08, when every page started pointing at the API: the header bar's
seventh link, `API`, costs 32 bytes at this depth with the space before it, and the footer's
sentence naming `JSON and to model clients over MCP` 93. Every page on the site gained the same
two edits at its own depth, and the stylesheet's fingerprinted name kept its length. Nothing in
the page's own body moved, no anchor did and no id went.

40 bytes heavier on 2026-10-09, when the golden began to be built with `--accounts` and the
header bar gained its last link, `Sign in`, to the account service's root: ` <a
href="../../../account/">Sign in</a>` at this depth. The stylesheet gained the form rules and
its fingerprinted name moved at the same length. This page links no provision of its own, so no
watch link reached it; nothing in its body moved, no anchor did and no id went.

15 bytes heavier on 2026-10-09, later the same day, when the header's account link moved out of
the navigation to sit after the search mount, as `Account` with `class="account"`: `<a
class="account" href="../../../account/">Account</a>` at this depth, 55 bytes, where the link
inside the navigation and the space before it were 40. Every page on the site paid the same 15.
The stylesheet gained the account pages' rules and its fingerprinted name moved at the same
length. Nothing in the page's own body moved, no anchor did and no id went.

388 bytes heavier on 2026-10-19, when the golden began to be built over a repository holding the
MDR/IVDR twin map and the one change whose unit has a twin, Article 113, gained the line naming
it: IVDR Article 106(1), textually similar (0.958), linked to EUR-Lex, with the dates of the
paired texts and the sentence that the record holds no IVDR version made by the same amending act.
Nothing else in the page moved, no anchor did and no id went.

98 bytes heavier on 2026-10-19, later the same day, when that line gained its last sentence, a
link to the pair's own page, `See where the two texts differ`. The twin pages that joined the
golden that day weigh 6 959 to 20 542 bytes each, well under this one, because a twin page shows
only the capped passages where the two texts differ and never either provision whole. Nothing
else in the page moved, no anchor did and no id went.

217 bytes heavier on 2026-11-14, when the golden began to be built with `--search` as well and
the header's search mount became a form to the text search: `<form id="search" ...
action="../../../search">` holding a visually hidden label and a field named `q`, where the
mount was an empty `<div>`. Every page paid the same, less three bytes for each directory it
sits nearer the root. The script and the stylesheet moved under new fingerprinted names of the
same length. Nothing in the page's own body moved, no anchor did and no id went.

1271 bytes heavier on 2026-11-30, when every page's header gained the link to connect an AI
client and the content pages gained the card that offers a reader two questions to ask it. The
link is 383 bytes here (the shared glyph and two labels), the card 870 and its line break 1
(two questions naming the act in full, and the glyph again), and the footer's sentence about the
script grew by 17 to say it also copies. Nothing in the evidence moved, no anchor did and no id
went; `ask-h` is the one new id.

122 bytes lighter on 2026-11-30, later the same day, when the card moved from under the
masthead to after the list of what changed and kept one question where its two would wrap to a
second chip row: the dropped chip, `Show Medical Devices Regulation Art. 1 before and after 24
April 2020 on Emendrix.` in its `li` and `q`, is all 122 bytes; the card's line moved whole
and unchanged otherwise. The script and the stylesheet moved under new fingerprinted names of
the same length. Nothing in the evidence moved, no anchor did and no id went.

19 bytes heavier on 2026-12-01, when the header bar's search box stopped offering the browser's
history of earlier entries: ` autocomplete="off"` on its input is all 19 bytes, and every page
on the site moved by that one attribute. Nothing in the evidence moved, no anchor did and no id
went.

88 bytes heavier on 2026-12-04, when every page's footer gained links to the new privacy and
terms pages: `, <a href="../../../privacy/">privacy</a> and <a href="../../../terms/">terms of
use</a>` after "About this site" is all 88 bytes, and every page paid the same less six bytes for
each directory it sits nearer the root. Nothing in the evidence moved, no anchor did and no id
went.

282 bytes heavier on 2026-12-24, when a consolidation began to be read without the text its
source marks as deleted. All of it is in Article 122: the redline shows the deleted closing
"and" as deleted, and the explanation, recorded again over that text, is longer prose.
"""


def test_the_largest_page_is_a_reviewed_number() -> None:
    """The heaviest page, named and weighed, updated only with the golden itself.

    Asserted over the committed tree rather than the built one because the two are already
    asserted equal above, and a reviewer updating the golden should see this number move in
    the same diff.
    """
    pages = [(page.relative_to(GOLDEN).as_posix(), page.stat().st_size) for page in _pages(GOLDEN)]
    heaviest = max(pages, key=lambda item: (item[1], item[0]))
    assert heaviest == _LARGEST_PAGE, (
        f"the largest page is now {heaviest[0]} at {heaviest[1]} bytes; if the change is "
        "intended, update _LARGEST_PAGE with the golden and say why in the docstring above"
    )


def test_no_absolute_path_of_this_machine_reaches_the_tree(
    site: Path, changelog_repo: Path
) -> None:
    """A build in a checkout and a build in a container must publish the same provenance.

    Every file, not only the pages: an absolute path in the search index or a feed would be
    committed into the golden and would then fail on the next machine that ran the suite. The
    site names the repository-relative place each artifact is committed, and nothing else.

    The comparison is over bytes rather than decoded text, which is strictly stronger and is
    also the only form that works on the link-preview card, the one file the site publishes
    that is not text at all.
    """
    for path in sorted(site.rglob("*")):
        if not path.is_file():
            continue
        data = path.read_bytes()
        assert str(REPO).encode() not in data, path
        assert str(changelog_repo).encode() not in data, path
