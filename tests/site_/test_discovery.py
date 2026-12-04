"""What the site tells a crawler: the sitemap and the crawl policy, checked against the tree.

Every assertion walks the built tree rather than calling a renderer, for the reason the head's
own suite gives: the property that matters is a relationship between what the sitemap says and
what the builder actually wrote, and only a walk can see both.

Parsing with `xml.etree.ElementTree` here does not touch the hardened-parser rule. That rule is
about documents that came off a socket; these bytes were produced by this same process moments
earlier, and reading them back with the stdlib parser is how the test checks that what was
assembled is a well-formed sitemap rather than a string that merely looks like one. The rule
could not be honoured on the production side in any case: no module under `site_/` may import
`emendrix.eu`, which is where the hardened parser lives.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from urllib.robotparser import RobotFileParser
from xml.etree import ElementTree

import pytest
from helpers import REPORTS, SITE_URL, WATCHLIST, build, runner
from site_entries import attributed_entry, unattributed_entry
from toy_substances import SITE_URL as TOY_URL
from toy_substances import substance_site

from emendrix.cli import app
from emendrix.eval_.readme_table import latest_report
from emendrix.eval_.runner import EvalRun
from emendrix.output import ChangelogEntry
from emendrix.site_.build import write_site
from emendrix.site_.discovery import (
    SITEMAP_INDEX,
    robots_txt,
    sitemap_index_xml,
    sitemap_xml,
)
from emendrix.site_.history import histories
from emendrix.site_.inputs import SiteInputs, collect_site
from emendrix.site_.urls import provision_href
from eu_pins import OBSERVED_ON

SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
ATOM_NS = "{http://www.w3.org/2005/Atom}"

UNUSED_DATE = date(2027, 3, 4)
"""A build date equal to no event date and no report date, so a `lastmod` cannot equal it by luck.

Later than every date the committed artifacts carry, because a build cannot stand behind a date
that is ahead of it: dated before them, the sitemap would correctly drop every `<lastmod>` and
each assertion below would hold over an empty field rather than over the dates it names.
"""


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory, changelog_repo: Path) -> Path:
    """One build with a site URL, shared by every test that needs a sitemap to exist.

    Built with `--accounts`, so the account shell is in the tree and the checks below see the
    one other page the sitemap leaves out on purpose.
    """
    return build(tmp_path_factory.mktemp("discovery") / "site", changelog_repo, "--accounts")


def _urls(site: Path) -> list[tuple[str, str | None]]:
    """Every `<url>` in the built sitemap as `(loc, lastmod or None)`, in document order."""
    root = ElementTree.fromstring((site / "sitemap.xml").read_text(encoding="utf-8"))
    assert root.tag == f"{SITEMAP_NS}urlset"
    found = []
    for url in root.findall(f"{SITEMAP_NS}url"):
        loc = url.findtext(f"{SITEMAP_NS}loc")
        assert loc is not None
        found.append((loc, url.findtext(f"{SITEMAP_NS}lastmod")))
    assert found
    return found


def _listed(path: Path) -> list[tuple[str, str | None]]:
    """Every `<url>` of one sitemap file as `(loc, lastmod or None)`; empty is allowed."""
    root = ElementTree.fromstring(path.read_text(encoding="utf-8"))
    assert root.tag == f"{SITEMAP_NS}urlset"
    return [
        (url.findtext(f"{SITEMAP_NS}loc") or "", url.findtext(f"{SITEMAP_NS}lastmod"))
        for url in root.findall(f"{SITEMAP_NS}url")
    ]


def _addresses(site: Path) -> set[str]:
    """Where every page the build wrote is served from, as its site-root-relative address."""
    pages = sorted(site.rglob("*.html"))
    assert pages
    return {page.relative_to(site).as_posix().removesuffix("index.html") for page in pages}


def _empty_site(*, site_url: str = SITE_URL) -> SiteInputs:
    """A watched-nothing site: no acts, no events, and the newest committed report."""
    return SiteInputs(
        generated_on=UNUSED_DATE,
        run=EvalRun.model_validate_json(latest_report(REPORTS).read_bytes()),
        report="r.json",
        site_url=site_url,
    )


def _blocks(document: str, tag: str) -> list[tuple[str, str | None]]:
    """Every `<url>` or `<sitemap>` in a rendered document as `(loc, lastmod or None)`."""
    root = ElementTree.fromstring(document)
    found = []
    for block in root.findall(f"{SITEMAP_NS}{tag}"):
        loc = block.findtext(f"{SITEMAP_NS}loc")
        assert loc is not None
        found.append((loc, block.findtext(f"{SITEMAP_NS}lastmod")))
    assert found
    return found


def _dated(entries: tuple[ChangelogEntry, ...], built: date) -> SiteInputs:
    """A site of exactly these events, built on `built`, with a base address."""
    return collect_site(
        generated_on=built,
        run=EvalRun.model_validate_json(latest_report(REPORTS).read_bytes()),
        report=Path("r.json"),
        entries=entries,
        site_url=SITE_URL,
    )


UNLISTED = frozenset({"404.html", "account-shell.html"})
"""Written and never listed. The not-found page asks not to be indexed; the account shell is
not a page for readers but the frame an account service renders into, and declares no
canonical, since the only address it could name is never the address of a page built on it."""


def _canonicals(site: Path) -> dict[str, str]:
    """Each built page's declared canonical, keyed by its address. `UNLISTED` is left out."""
    found: dict[str, str] = {}
    for page in sorted(site.rglob("*.html")):
        address = page.relative_to(site).as_posix().removesuffix("index.html")
        if address in UNLISTED:
            continue
        text = page.read_text(encoding="utf-8")
        marker = '<link rel="canonical" href="'
        start = text.index(marker) + len(marker)
        found[address] = text[start : text.index('"', start)]
    return found


# ------------------------------------------------------------------ the sitemap


def test_every_page_but_the_not_found_one_is_listed_and_every_location_is_a_page(
    site: Path,
) -> None:
    """Both directions, so a failure says which one broke.

    Add an act and forget the sitemap and the first comparison fails; rename a page or list one
    the builder never writes and the second does. A membership loop in one direction would let
    the sitemap rot in the other.
    """
    found = [*_urls(site), *_listed(site / "sitemap-substances.xml")]
    listed = {loc.removeprefix(f"{SITE_URL}/") for loc, _ in found}
    written = _addresses(site) - UNLISTED
    assert _addresses(site) >= UNLISTED, "both unlisted pages are in the tree this checks"
    assert not written - listed, "pages the build wrote that the sitemap does not list"
    assert not listed - written, "locations the sitemap lists that the build did not write"


def test_the_not_found_page_is_written_and_deliberately_absent_from_the_sitemap(
    site: Path,
) -> None:
    """It asks to be kept out of results, and listing it would contradict that in the same tree."""
    assert '<meta name="robots" content="noindex">' in (site / "404.html").read_text(
        encoding="utf-8"
    )
    assert all("404" not in loc for loc, _ in _urls(site))


def test_the_account_shell_is_written_unindexed_and_absent_from_the_sitemap(site: Path) -> None:
    """The frame an account service fills: noindex for the reason the not-found page is."""
    shell = (site / "account-shell.html").read_text(encoding="utf-8")
    assert '<meta name="robots" content="noindex">' in shell
    assert '<link rel="canonical"' not in shell
    assert all("account" not in loc for loc, _ in _urls(site))


def test_a_location_is_the_same_string_as_the_canonical_on_the_page_it_names(site: Path) -> None:
    """One join builds both, and this is what makes that shared function load-bearing.

    Two addresses for one page is exactly the confusion a canonical exists to end, so a sitemap
    that disagreed with one would be worse than no sitemap.
    """
    assert {loc for loc, _ in _urls(site)} == set(_canonicals(site).values())


def test_only_pages_are_listed_and_no_feed_or_asset_is(site: Path) -> None:
    """A sitemap indexes pages. The feeds are advertised in every head as `rel="alternate"`."""
    for loc, _ in _urls(site):
        for asset in (".xml", ".css", ".js", ".json", ".png", ".svg"):
            assert not loc.endswith(asset), loc


def test_no_changefreq_and_no_priority_are_published(site: Path) -> None:
    """Google ignores both, so publishing them would be invented precision it then discards."""
    text = (site / "sitemap.xml").read_text(encoding="utf-8")
    assert "changefreq" not in text
    assert "priority" not in text


# ------------------------------------------------------------------ where lastmod comes from


def test_every_published_lastmod_is_an_iso_date(site: Path) -> None:
    """A day, not a timestamp: the corpus dates events to the day and this invents no more."""
    for loc, lastmod in _urls(site):
        if lastmod is not None:
            assert date.fromisoformat(lastmod).isoformat() == lastmod, loc


def test_the_methodology_page_is_dated_by_the_report_its_figures_came_from(
    tmp_path: Path, changelog_repo: Path
) -> None:
    """Built on a date the report precedes, which is the order a real build runs in: a report
    is committed before the build that renders its figures, never after it."""
    run = EvalRun.model_validate_json(latest_report(REPORTS).read_bytes())
    out = build(tmp_path / "site", changelog_repo, "--generated-on", UNUSED_DATE.isoformat())
    dates = dict(_urls(out))
    assert dates[f"{SITE_URL}/methodology/"] == run.run_date.isoformat()


def test_an_act_is_dated_by_its_newest_event_and_a_quiet_one_is_not_dated_at_all(
    site: Path,
) -> None:
    """The act's own feed is the second record of the same fact, so the two are compared.

    An act nothing has happened to yet has no content date and gets no `<lastmod>` element: a
    guessed one would tell a crawler something the corpus never said.
    """
    dates = dict(_urls(site))
    quiet = busy = 0
    for feed in sorted((site / "feeds").glob("*.xml")):
        if feed.name == "all.xml":
            continue
        root = ElementTree.fromstring(feed.read_text(encoding="utf-8"))
        updated = [entry.findtext(f"{ATOM_NS}updated") for entry in root.findall(f"{ATOM_NS}entry")]
        lastmod = dates[f"{SITE_URL}/acts/{feed.stem}/"]
        if not updated:
            assert lastmod is None, feed
            quiet += 1
        else:
            newest = max(stamp for stamp in updated if stamp is not None)
            assert lastmod == newest[:10], feed
            busy += 1
    assert quiet and busy, f"{quiet} quiet and {busy} amended acts; both cases must be covered"


def test_a_provision_page_is_listed_and_dated_by_the_newest_event_that_touched_it() -> None:
    """A provision page is a rendering of the events that touched it, so it moves when the
    newest of them does, the same rule an act page and an instrument page are dated under.

    Two events one day apart, so the older one cannot supply the date by accident, and the
    build date is a third date again, which is the value this module refuses to stamp a URL
    with. The paths come from `histories`, the same function the builder writes the pages
    from, so a listed location and a written page cannot name two different things.
    """
    entry = unattributed_entry()
    older = entry.model_copy(update={"detected_on": entry.detected_on - timedelta(days=1)})
    inputs = _dated((entry, older), UNUSED_DATE)
    act = inputs.acts[0]
    listed = {
        block.split("<loc>")[1].split("</loc>")[0]: block
        for block in sitemap_xml(inputs).split("<url>")[1:]
    }
    found = 0
    for history in histories(act):
        location = f"{SITE_URL}/{provision_href(act.slug, history.location.canonical)}"
        assert location in listed, location
        assert f"<lastmod>{entry.detected_on.isoformat()}</lastmod>" in listed[location]
        found += 1
    assert found


def test_an_act_with_only_unnamed_events_still_dates_its_page() -> None:
    """`<lastmod>` answers when the page's content last moved, and an event naming no
    amending act moved it like any other; only the human-facing "newest amendment" line
    skips such events. A crawler told this page never changed would be told a lie."""
    entry = unattributed_entry()
    inputs = _dated((entry,), UNUSED_DATE)
    assert inputs.acts[0].dated is None
    rendered = sitemap_xml(inputs)
    slug = inputs.acts[0].slug
    block_start = rendered.index(f"{SITE_URL}/acts/{slug}/")
    block = rendered[block_start : rendered.index("</url>", block_start)]
    assert f"<lastmod>{entry.detected_on.isoformat()}</lastmod>" in block


def test_the_build_date_reaches_no_lastmod(tmp_path: Path, changelog_repo: Path) -> None:
    """A rebuild must not restamp every URL and tell a crawler the whole site changed.

    Built on a date that is neither an event date nor the report's, so the absence is evidence
    rather than a coincidence of two dates agreeing.
    """
    out = build(tmp_path / "site", changelog_repo, "--generated-on", UNUSED_DATE.isoformat())
    assert UNUSED_DATE.isoformat() in (out / "index.html").read_text(encoding="utf-8")
    assert UNUSED_DATE.isoformat() not in (out / "sitemap.xml").read_text(encoding="utf-8")


# ------------------------------------------------------------------ without a base address


def _bare(out: Path, changelog_repo: Path) -> Path:
    """The same build with no `--site-url`, which is the mode that publishes no absolute URL."""
    result = runner.invoke(
        app,
        [
            "site",
            "build",
            "--out",
            str(out),
            "--report-dir",
            str(REPORTS),
            "--watchlist",
            str(WATCHLIST),
            "--generated-on",
            OBSERVED_ON.isoformat(),
            "--changelogs",
            str(changelog_repo),
        ],
        env={"EMENDRIX_OUTPUT_REPO": ""},
    )
    assert result.exit_code == 0, result.output
    return out


def test_no_sitemap_is_written_without_a_base_address(tmp_path: Path, changelog_repo: Path) -> None:
    out = _bare(tmp_path / "site", changelog_repo)
    assert not (out / "sitemap.xml").exists()


def test_rendering_a_sitemap_without_a_base_address_refuses() -> None:
    """A location is absolute by definition, so there is no partial answer to give."""
    with pytest.raises(ValueError, match="needs a site URL"):
        sitemap_xml(_empty_site(site_url=""))


# ------------------------------------------------------------------ robots.txt


def test_the_crawl_policy_is_written_on_every_build_and_keeps_out_only_the_service(
    site: Path, tmp_path: Path, changelog_repo: Path
) -> None:
    """It is about paths, so it needs no base address and is published either way.

    Every published page stays open; only the account service's prefixes are closed, because
    each provision page links its own `/account/watch` address and none of them is a page.
    """
    bare = _bare(tmp_path / "bare", changelog_repo)
    for out in (site, bare):
        text = (out / "robots.txt").read_text(encoding="utf-8")
        assert text.startswith("User-agent: *\nDisallow: /account/\nDisallow: /u/\nAllow: /\n"), out
        assert text.endswith("\n"), out
        assert text.count("Disallow") == 2, out


def test_a_first_match_parser_reads_the_service_as_closed_and_every_page_as_open(
    site: Path,
) -> None:
    """`urllib.robotparser` applies the first rule that matches rather than the longest, as many
    scrapers do, so the order of the lines is what this checks."""
    parser = RobotFileParser()
    parser.parse((site / "robots.txt").read_text(encoding="utf-8").splitlines())
    for closed in ("/account/watch?act=x&loc=AR%201", "/account/signin", "/u/feed/x"):
        assert not parser.can_fetch("AnyBot", closed), closed
    for opened in ("/", "/acts/", "/sitemap_index.xml"):
        assert parser.can_fetch("AnyBot", opened), opened


def test_the_sitemap_line_appears_only_with_a_base_address_and_is_absolute(
    site: Path, tmp_path: Path, changelog_repo: Path
) -> None:
    """The line names the index, which is the address a crawler is meant to keep."""
    assert f"Sitemap: {SITE_URL}/{SITEMAP_INDEX}\n" in (site / "robots.txt").read_text(
        encoding="utf-8"
    )
    bare = _bare(tmp_path / "bare", changelog_repo)
    assert "Sitemap" not in (bare / "robots.txt").read_text(encoding="utf-8")


def test_the_crawl_policy_states_no_ai_crawler_directive(site: Path) -> None:
    """One policy for every crawler: the site is published to be found."""
    text = (site / "robots.txt").read_text(encoding="utf-8")
    assert text.count("User-agent") == 1
    for named in ("GPTBot", "CCBot", "Google-Extended", "ClaudeBot"):
        assert named not in text


def test_the_crawl_policy_carries_no_comment_of_its_own(site: Path) -> None:
    """A host may append a managed comment block of its own, and two of them is noise."""
    assert "#" not in (site / "robots.txt").read_text(encoding="utf-8")


# ------------------------------------------------------------------ determinism


def test_a_site_with_no_events_at_all_still_has_a_sitemap() -> None:
    """A checkout with a watchlist and an empty changelog repository is a real state.

    The nine fixed pages are still published, so they are still listed, and the only date
    anything has is the report's: the about and API pages' content moves with the build rather
    than with the corpus, so neither carries a `<lastmod>` on any site, and the list of dates ahead
    carries none for the same reason, its own split being made against the build date.
    `/amendments/` is dated by the newest event on the site like the home page, the roster and
    the feeds page, because it lists every instrument a committed event names and so moves
    whenever an event does; on a site with no events at all that date does not exist, which is
    why it carries no `<lastmod>` here either. `/substances/` carries none on any site: its
    content moves with the registers, which no single event dates. Two renderings of one input
    agree, which is the
    module's half of the byte-stability the whole tree is held to.
    """
    inputs = _empty_site()
    document = sitemap_xml(inputs)
    assert document == sitemap_xml(inputs)
    assert robots_txt(inputs) == robots_txt(inputs)
    root = ElementTree.fromstring(document)
    locations = [url.findtext(f"{SITEMAP_NS}loc") for url in root.findall(f"{SITEMAP_NS}url")]
    assert locations == [
        f"{SITE_URL}/",
        f"{SITE_URL}/acts/",
        f"{SITE_URL}/methodology/",
        f"{SITE_URL}/about/",
        f"{SITE_URL}/feeds/",
        f"{SITE_URL}/api/",
        f"{SITE_URL}/connect/",
        f"{SITE_URL}/privacy/",
        f"{SITE_URL}/terms/",
        f"{SITE_URL}/amendments/",
        f"{SITE_URL}/dates/",
        f"{SITE_URL}/substances/",
    ]
    assert document.count("<lastmod>") == 1


# ------------------------------------------------------ a date the build cannot vouch for


def test_a_date_a_text_only_starts_to_apply_on_reaches_no_lastmod() -> None:
    """`event_dated` reads clock 1, the day an amendment takes effect, and a consolidation is
    notified before it applies. A page's content cannot have moved after the build that wrote
    it, so such a date is omitted rather than published: a crawler handed a `<lastmod>` in the
    future either discards it or stops trusting the field across the whole sitemap, and the
    omission is the same answer an act with no events gets.
    """
    built = OBSERVED_ON
    ahead = built + timedelta(days=30)
    entry = attributed_entry().model_copy(update={"in_force": (ahead,)})
    document = sitemap_xml(_dated((entry,), built))
    assert ahead.isoformat() not in document
    for loc, lastmod in _blocks(document, "url"):
        if lastmod is not None:
            assert date.fromisoformat(lastmod) <= built, loc


def test_a_page_is_dated_by_the_newest_event_the_build_can_vouch_for() -> None:
    """Two events on one act, one in force before the build and one only after it.

    The page has moved, so dropping its date entirely would tell a crawler less than the
    corpus knows. It keeps the newest date the build can stand behind instead.
    """
    built = OBSERVED_ON
    settled = built - timedelta(days=10)
    entry = attributed_entry()
    inputs = _dated(
        (
            entry.model_copy(update={"in_force": (built + timedelta(days=30),)}),
            entry.model_copy(update={"in_force": (settled,)}),
        ),
        built,
    )
    dates = dict(_blocks(sitemap_xml(inputs), "url"))
    assert dates[f"{SITE_URL}/acts/{inputs.acts[0].slug}/"] == settled.isoformat()


# ------------------------------------------------------------------ the sitemap index


def test_the_index_names_the_three_sitemaps_and_nothing_else() -> None:
    """One entry point for a crawler, and the sitemaps it names are the ones the build writes:
    the pages, then the substance pages and the twin pages, named even where they list
    nothing."""
    document = sitemap_index_xml(_empty_site())
    root = ElementTree.fromstring(document)
    assert root.tag == f"{SITEMAP_NS}sitemapindex"
    assert [loc for loc, _ in _blocks(document, "sitemap")] == [
        f"{SITE_URL}/sitemap.xml",
        f"{SITE_URL}/sitemap-substances.xml",
        f"{SITE_URL}/sitemap-twins.xml",
    ]


def test_the_index_is_dated_by_the_newest_date_the_sitemap_publishes() -> None:
    """The index says when the sitemap it names last moved, and that is the newest date in it."""
    inputs = _dated((attributed_entry(),), OBSERVED_ON)
    newest = max(
        date.fromisoformat(lastmod)
        for _, lastmod in _blocks(sitemap_xml(inputs), "url")
        if lastmod is not None
    )
    assert dict(_blocks(sitemap_index_xml(inputs), "sitemap")) == {
        f"{SITE_URL}/sitemap.xml": newest.isoformat(),
        f"{SITE_URL}/sitemap-substances.xml": None,
        f"{SITE_URL}/sitemap-twins.xml": None,
    }


def test_the_index_is_written_beside_the_sitemap_and_only_with_a_base_address(
    site: Path, tmp_path: Path, changelog_repo: Path
) -> None:
    """A location is absolute in an index exactly as it is in a sitemap, so the two travel."""
    assert (site / SITEMAP_INDEX).exists()
    assert not (_bare(tmp_path / "bare", changelog_repo) / SITEMAP_INDEX).exists()


def test_rendering_an_index_without_a_base_address_refuses() -> None:
    with pytest.raises(ValueError, match="needs a site URL"):
        sitemap_index_xml(_empty_site(site_url=""))


def test_the_crawl_policy_points_a_crawler_at_the_index(site: Path) -> None:
    """One entry point rather than two: the index names the sitemap, so naming both here
    would publish the same file under two addresses and invite a crawler to fetch it twice."""
    text = (site / "robots.txt").read_text(encoding="utf-8")
    assert f"Sitemap: {SITE_URL}/{SITEMAP_INDEX}\n" in text
    assert text.count("Sitemap:") == 1


# ------------------------------------------------------------------ the substance sitemap


def test_substance_pages_are_listed_in_their_own_sitemap_dated_by_their_changes(
    tmp_path: Path,
) -> None:
    """Every canonical number page and each act's list, and nothing else; a page only a register
    names carries no date, and one a change named is dated by that change's in-force date. The
    EC page that defers to a CAS page is written and deliberately left out."""
    write_site(tmp_path, substance_site())
    dated = dict(_listed(tmp_path / "sitemap-substances.xml"))
    base = f"{TOY_URL}/substances/"
    assert list(dated) == [
        f"{base}acts/house-rules/",
        f"{base}cas-toy-1/",
        f"{base}cas-toy-2/",
        f"{base}cas-toy-4/",
        f"{base}cas-toy-9/",
        f"{base}ec-toy-e2/",
    ]
    assert (tmp_path / "substances" / "ec-toy-e1" / "index.html").is_file()
    assert dated[f"{base}cas-toy-1/"] == dated[f"{base}cas-toy-9/"] == "2026-06-01"
    assert dated[f"{base}cas-toy-2/"] is None and dated[f"{base}cas-toy-4/"] is None
    assert dated[f"{base}acts/house-rules/"] == "2026-06-01"
    index = dict(_blocks((tmp_path / SITEMAP_INDEX).read_text(encoding="utf-8"), "sitemap"))
    assert index[f"{TOY_URL}/sitemap-substances.xml"] == "2026-06-01"
    main = {loc for loc, _ in _listed(tmp_path / "sitemap.xml")}
    assert f"{base}" in main and not any(loc.startswith(f"{base}cas-") for loc in main)
    assert "Disallow: /substances" not in (tmp_path / "robots.txt").read_text(encoding="utf-8")
