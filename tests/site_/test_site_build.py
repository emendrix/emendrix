"""The shipped command chain writes the whole tree, deterministically.

The tree is built the way a deployment builds it: `emendrix explain` writes a real changelog
into an output repository under `tmp_path` from pinned fixtures and committed cassettes, and
`emendrix site build` renders the site from that repository and from the newest committed
evaluation report. Nothing here asserts anything about explanation quality; what it asserts is
that the command writes every surface, twice over, to the same bytes.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from pathlib import Path

import pytest
from helpers import REPORTS, WATCHLIST, _tree, build, runner

from emendrix.cli import app
from emendrix.core import ActId, ProvisionTree, VersionId
from emendrix.diff import compute_delta
from emendrix.eval_.readme_table import latest_report
from emendrix.eval_.runner import EvalRun
from emendrix.output import ChangelogEntry, diff_only_entry
from emendrix.site_ import collect_site, write_site
from emendrix.site_.assets import font_files
from emendrix.site_.boundary import eurlex_urls, version_dates
from emendrix.site_.fingerprint import FONTS, SCRIPT, STYLESHEET
from emendrix.watch.state import PendingConsolidation, WatchState
from eu_pins import OBSERVED_ON
from toy_corpus import HOUSE_RULES, V1, V2, ToyCorpusAdapter


def _toy_entry() -> ChangelogEntry:
    adapter = ToyCorpusAdapter(observed_on=OBSERVED_ON)
    before = adapter.fetch_version(HOUSE_RULES, V1)
    after = adapter.fetch_version(HOUSE_RULES, V2)
    assert isinstance(before, ProvisionTree) and isinstance(after, ProvisionTree)
    return diff_only_entry(compute_delta(before, after), detected_on=OBSERVED_ON)


def _eu_entry(
    to_version: str, *, in_force: tuple[date, ...] = (), detected_on: date = OBSERVED_ON
) -> ChangelogEntry:
    """A committed-shaped event reworded onto an EU act, for the CLI's EU-only resolvers."""
    return _toy_entry().model_copy(
        update={
            "act": ActId(corpus="eu", key="32017R0745"),
            "to_version": VersionId(to_version),
            "in_force": in_force,
            "detected_on": detected_on,
        }
    )


def test_version_dates_read_the_consolidated_versions_own_tag() -> None:
    entry = _eu_entry("02017R0745-20200424")
    assert version_dates((entry,)) == {(entry.act, entry.to_version): date(2020, 4, 24)}


def test_version_dates_skip_what_no_tag_answers() -> None:
    """The OJ act itself, another corpus, and an unreadable tag all fall back, not fail."""
    oj_act = _eu_entry("32017R0745")
    other_corpus = _toy_entry()
    unreadable = _eu_entry("not-a-version")
    assert version_dates((oj_act, other_corpus, unreadable)) == {}


def test_the_eurlex_url_ranks_by_the_version_date_not_the_detection_date() -> None:
    """A backfilled old version detected later may not pick the link an act shows."""
    newest = _eu_entry("02017R0745-20200424", in_force=(date(2020, 4, 24),))
    backfilled = _eu_entry("02017R0745-20170505", detected_on=date(2026, 8, 13))
    entries = (newest, backfilled)
    (url,) = eurlex_urls(entries, version_dates(entries)).values()
    assert "02017R0745-20200424" in url


def test_the_command_writes_every_surface(tmp_path: Path, changelog_repo: Path) -> None:
    out = build(tmp_path / "site", changelog_repo)
    tree = _tree(out)
    for expected in (
        "index.html",
        "404.html",
        STYLESHEET,
        SCRIPT,
        "icon.svg",
        "og.png",
        "robots.txt",
        "llms.txt",
        "search-index.json",
        "sitemap.xml",
        "acts/index.html",
        "dates/index.html",
        "methodology/index.html",
        "about/index.html",
        "feeds/index.html",
        "feeds/all.xml",
        "api/index.html",
        "api/v1/catalogue.json",
        "connect/index.html",
    ):
        assert expected in tree, expected
    assert any(name.startswith("acts/") and name.endswith("/index.html") for name in tree)


def test_the_two_cached_assets_are_named_for_the_bytes_they_hold(
    tmp_path: Path, changelog_repo: Path
) -> None:
    """The digest in each name is a digest of the file that was written, not of a rendering.

    The edge caches an asset for a day, so a name that did not move with the bytes served
    readers a stale stylesheet against fresh pages, as it did on 2026-09-04. Recomputed here
    over the bytes on disk rather than over the constant they came from, because the writer
    encodes and pins the line ending and the name has to survive both.

    The pages are checked in the same test: a file nothing links is as broken as a link to a
    file nothing wrote, and the two can only be asserted together.
    """
    out = build(tmp_path / "site", changelog_repo)
    for name in (STYLESHEET, SCRIPT):
        stem, digest, suffix = name.split(".")
        assert len(digest) == 8, name
        assert hashlib.sha256((out / name).read_bytes()).hexdigest().startswith(digest), name
        assert not (out / f"{stem}.{suffix}").exists(), name
    home = (out / "index.html").read_text(encoding="utf-8")
    assert f'href="{STYLESHEET}"' in home
    assert f'src="{SCRIPT}"' in home


def test_the_fonts_are_written_at_the_root_under_their_own_digests(
    tmp_path: Path, changelog_repo: Path
) -> None:
    """Each face lands beside the stylesheet, named for its bytes, and byte for byte as committed.

    The stylesheet loads them by a bare relative `url()`, which resolves against the sheet, so
    the root is the one place they work from every page depth. The digest is recomputed over the
    written file, like the stylesheet's, and the bytes are compared with the committed ones
    because a font decoded to text and back is a font no browser will load.
    """
    out = build(tmp_path / "site", changelog_repo)
    committed = dict(font_files())
    assert set(FONTS) == set(committed)
    for source, name in FONTS.items():
        stem, digest, suffix = name.split(".")
        assert (stem, suffix) == tuple(source.split(".")), name
        assert len(digest) == 8, name
        written = (out / name).read_bytes()
        assert written == committed[source], name
        assert hashlib.sha256(written).hexdigest().startswith(digest), name
        assert not (out / source).exists(), source


def test_the_committed_assets_are_copied_and_not_re_encoded(
    tmp_path: Path, changelog_repo: Path
) -> None:
    """The card is a raster image: decoding it to text and back would corrupt it silently.

    The signature check is the cheap proof that the bytes branch of the writer ran, and the
    icon's opening tag is the same proof for the text one.
    """
    out = build(tmp_path / "site", changelog_repo)
    assert (out / "og.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert "<svg" in (out / "icon.svg").read_text(encoding="utf-8")


def test_every_watched_act_gets_a_page_and_a_feed_including_the_quiet_ones(
    tmp_path: Path, changelog_repo: Path
) -> None:
    """A quiet act is a real answer, so a link to its feed may not resolve to nothing."""
    out = build(tmp_path / "site", changelog_repo)
    tree = _tree(out)
    slugs = {
        name.split("/")[1] for name in tree if name.startswith("acts/") and name.count("/") > 1
    }
    assert len(slugs) == 5, slugs
    for act_slug in slugs:
        assert f"feeds/{act_slug}.xml" in tree, act_slug


def test_every_committed_event_gets_its_own_page(tmp_path: Path, changelog_repo: Path) -> None:
    """One page per changelog document, nested under its act: where the evidence now lives.

    Two kinds of page sit at that depth, an event's and a provision's, and they are told apart
    by the entry key rather than by counting: the second is the same act's directory addressed
    by a location slug, and a set membership check is what makes the two namespaces visibly
    disjoint here as well as refused in `collect_site`.
    """
    out = build(tmp_path / "site", changelog_repo)
    tree = _tree(out)
    committed = sorted(changelog_repo.glob("*/*/changes/*.json"))
    assert committed
    keys = {path.stem for path in committed}
    nested = {name for name in tree if name.startswith("acts/") and name.count("/") == 3}
    event_pages = {name for name in nested if name.split("/")[2] in keys}
    assert len(event_pages) == len(committed)
    assert nested - event_pages, "the provision pages share that depth and are not events"
    for name in nested:
        assert name.endswith("/index.html"), name


def test_two_builds_of_one_set_of_artifacts_are_byte_identical(
    tmp_path: Path, changelog_repo: Path
) -> None:
    first = _tree(build(tmp_path / "a", changelog_repo))
    second = _tree(build(tmp_path / "b", changelog_repo))
    assert first == second


def _watch_state(path: Path) -> Path:
    """A state file as the poller writes one, two windows and one consolidation short of text."""
    state = WatchState(
        last_window_end=datetime(2026, 9, 11, 0, 0, 0),
        pending=(
            PendingConsolidation(
                act_key="eu:32017R0745",
                celex="32017R0745",
                version="02017R0745-20260719",
                first_seen=date(2026, 9, 3),
                last_checked=date(2026, 9, 11),
            ),
        ),
    )
    path.write_text(state.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return path


def test_a_state_file_on_the_command_line_reaches_the_about_page(
    tmp_path: Path, changelog_repo: Path
) -> None:
    """The whole path, from the flag to the sentence: a deployment mounts the file the poller
    writes and the page says how far the corpus has been read. Without the flag the page says
    nothing at all, which is what a clone and a fresh checkout get."""
    state = _watch_state(tmp_path / "watch-state.json")
    out = build(tmp_path / "site", changelog_repo, "--watch-state", str(state))
    about = (out / "about" / "index.html").read_text(encoding="utf-8")
    assert "The corpus was last checked for changes published up to 2026-09-11." in about
    assert "1 consolidation has been announced and is waiting for its text" in about
    quiet = build(tmp_path / "quiet", changelog_repo)
    assert "last checked" not in (quiet / "about" / "index.html").read_text(encoding="utf-8")


def test_a_state_file_that_is_not_there_builds_the_site_anyway(
    tmp_path: Path, changelog_repo: Path
) -> None:
    """Handed a path with nothing behind it the build says nothing rather than failing: the
    site is the last thing that should go down because a volume was mounted late."""
    out = build(tmp_path / "site", changelog_repo, "--watch-state", str(tmp_path / "absent.json"))
    assert "last checked" not in (out / "about" / "index.html").read_text(encoding="utf-8")


def test_two_builds_with_a_state_file_are_byte_identical_too(
    tmp_path: Path, changelog_repo: Path
) -> None:
    """The file is read once at the boundary and passed down as a value, so it buys the site
    no clock and no second reading."""
    state = _watch_state(tmp_path / "watch-state.json")
    first = _tree(build(tmp_path / "a", changelog_repo, "--watch-state", str(state)))
    second = _tree(build(tmp_path / "b", changelog_repo, "--watch-state", str(state)))
    assert first == second


def test_the_search_index_is_valid_json_at_the_site_root(
    tmp_path: Path, changelog_repo: Path
) -> None:
    """The script fetches it relative to `data-root`, so the path is part of the contract."""
    out = build(tmp_path / "site", changelog_repo)
    payload = json.loads((out / "search-index.json").read_text(encoding="utf-8"))
    assert payload["entries"]
    assert (out / SCRIPT).read_text(encoding="utf-8").strip()


def test_no_changelog_repository_is_a_site_that_says_so(tmp_path: Path) -> None:
    out = build(tmp_path / "site", None)
    home = (out / "index.html").read_text(encoding="utf-8")
    assert "No changelog repository was configured" in home


def test_the_builder_leaves_everything_else_in_the_directory_alone(
    tmp_path: Path, changelog_repo: Path
) -> None:
    """The operator owns the output directory; the builder writes its own files and no others."""
    out = tmp_path / "site"
    out.mkdir()
    kept = out / "CNAME"
    kept.write_text("example.invalid\n", encoding="utf-8")
    build(out, changelog_repo)
    assert kept.read_text(encoding="utf-8") == "example.invalid\n"


def test_without_a_site_url_no_feed_files_are_written(tmp_path: Path, changelog_repo: Path) -> None:
    """The crawl policy is written either way, because it needs no absolute address.

    The `.xml` sweep below guards two artifacts rather than one: a sitemap's locations are
    absolute for the same reason a feed's links are, so neither file is written without a base,
    and nor are `llms.txt` and the documents under `.well-known/`, whose links are absolute too.
    """
    arguments = [
        "site",
        "build",
        "--out",
        str(tmp_path / "site"),
        "--report-dir",
        str(REPORTS),
        "--watchlist",
        str(WATCHLIST),
        "--generated-on",
        OBSERVED_ON.isoformat(),
        "--changelogs",
        str(changelog_repo),
    ]
    result = runner.invoke(app, arguments, env={"EMENDRIX_OUTPUT_REPO": ""})
    assert result.exit_code == 0, result.output
    assert not (tmp_path / "site" / "feeds" / "all.xml").exists()
    assert not list((tmp_path / "site").rglob("*.xml"))
    assert not (tmp_path / "site" / "llms.txt").exists()
    assert not (tmp_path / "site" / ".well-known").exists()
    robots = (tmp_path / "site" / "robots.txt").read_text(encoding="utf-8")
    assert robots.startswith("User-agent: *")
    assert "Sitemap:" not in robots
    feeds_page = (tmp_path / "site" / "feeds" / "index.html").read_text(encoding="utf-8")
    assert "no site URL was configured" in feeds_page


def test_without_a_site_url_the_root_assets_and_the_not_found_page_are_still_written(
    tmp_path: Path, changelog_repo: Path
) -> None:
    """What needs a base address is a reference to an asset, never the asset itself.

    The icon is linked relatively from every head and the not-found page is served by the host
    for an address that matched nothing, so neither depends on the site knowing where it lives.
    """
    result = runner.invoke(
        app,
        [
            "site",
            "build",
            "--out",
            str(tmp_path / "site"),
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
    for expected in ("404.html", "icon.svg", "og.png"):
        assert (tmp_path / "site" / expected).exists(), expected


def test_the_command_refuses_a_non_https_site_url(tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        [
            "site",
            "build",
            "--out",
            str(tmp_path / "s"),
            "--report-dir",
            str(REPORTS),
            "--site-url",
            "http://example.invalid",
        ],
        env={"EMENDRIX_OUTPUT_REPO": ""},
    )
    assert result.exit_code == 2
    assert "https://" in result.output


def test_the_command_refuses_a_repo_url_that_is_not_https(tmp_path: Path) -> None:
    """A `javascript:` or `http://` value would put an attacker-shaped link on a public site."""
    result = runner.invoke(
        app,
        [
            "site",
            "build",
            "--out",
            str(tmp_path / "s"),
            "--report-dir",
            str(REPORTS),
            "--repo-url",
            "javascript:alert(1)",
        ],
        env={"EMENDRIX_OUTPUT_REPO": ""},
    )
    assert result.exit_code == 2
    assert "must be an https:// URL" in result.output


def test_the_command_refuses_a_changelogs_url_that_is_not_https(tmp_path: Path) -> None:
    """The same rule `--repo-url` lives under: only https:// may reach a public footer."""
    result = runner.invoke(
        app,
        [
            "site",
            "build",
            "--out",
            str(tmp_path / "s"),
            "--report-dir",
            str(REPORTS),
            "--changelogs-url",
            "http://example.invalid/changelogs",
        ],
        env={"EMENDRIX_OUTPUT_REPO": ""},
    )
    assert result.exit_code == 2
    assert "must be an https:// URL" in result.output


def test_the_command_refuses_an_operator_url_that_is_not_https(tmp_path: Path) -> None:
    """The operator's own page is a link on a public page, so it is held to the same rule."""
    result = runner.invoke(
        app,
        [
            "site",
            "build",
            "--out",
            str(tmp_path / "s"),
            "--report-dir",
            str(REPORTS),
            "--operator-url",
            "http://example.invalid/who",
        ],
        env={"EMENDRIX_OUTPUT_REPO": ""},
    )
    assert result.exit_code == 2
    assert "must be an https:// URL" in result.output


def test_the_command_refuses_a_contact_that_is_not_shaped_like_an_address(
    tmp_path: Path,
) -> None:
    """A shape check and nothing more: one `@`, no whitespace.

    What a generator can usefully refuse is a value that would render a broken `mailto:`.
    Whether the address receives mail is a question only a message can answer, so nothing
    here pretends to validate one.
    """
    for bad in ("not-an-address", "two@at@example.invalid", "spaced out@example.invalid"):
        result = runner.invoke(
            app,
            [
                "site",
                "build",
                "--out",
                str(tmp_path / "s"),
                "--report-dir",
                str(REPORTS),
                "--contact",
                bad,
            ],
            env={"EMENDRIX_OUTPUT_REPO": ""},
        )
        assert result.exit_code == 2, bad
        assert "must be an address with one @ and no spaces" in result.output


def test_the_operator_flags_reach_the_about_page_and_nowhere_else(
    tmp_path: Path, changelog_repo: Path
) -> None:
    """They are deployment facts, so exactly one page may name them and none may be committed."""
    out = build(
        tmp_path / "site",
        changelog_repo,
        "--operator",
        "A. Person",
        "--operator-url",
        "https://example.invalid/who",
        "--contact",
        "hello@example.invalid",
    )
    named = [
        path.relative_to(out).as_posix()
        for path in sorted(out.rglob("*"))
        if path.is_file() and b"hello@example.invalid" in path.read_bytes()
    ]
    assert named == ["about/index.html"]
    assert "A. Person" in (out / "about/index.html").read_text(encoding="utf-8")


def test_the_environment_variable_is_the_second_source_of_the_changelog_repository(
    tmp_path: Path, changelog_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`--changelogs` > `EMENDRIX_OUTPUT_REPO` > `watchlist.toml`, the same order `run` uses."""
    monkeypatch.setenv("EMENDRIX_OUTPUT_REPO", str(changelog_repo))
    out = tmp_path / "site"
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
        ],
    )
    assert result.exit_code == 0, result.output
    assert "No changelog repository was configured" not in (out / "index.html").read_text(
        encoding="utf-8"
    )


def test_a_trailing_slash_on_the_site_url_does_not_reach_the_feeds(
    tmp_path: Path, changelog_repo: Path
) -> None:
    """`{site_url}/{path}` is joined once, so the base may not carry a separator of its own."""
    out = build(tmp_path / "site", changelog_repo, "--site-url", "https://example.invalid/site/")
    feed = (out / "feeds" / "all.xml").read_text(encoding="utf-8")
    assert "//acts/" not in feed
    assert "https://example.invalid/site/acts/" in feed


def test_the_summary_names_the_report_the_numbers_came_from(
    tmp_path: Path, changelog_repo: Path
) -> None:
    result = runner.invoke(
        app,
        [
            "site",
            "build",
            "--out",
            str(tmp_path / "site"),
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
    assert "pages" in result.output
    assert "5 acts" in result.output
    assert "numbers from" in result.output


def test_the_builder_runs_on_a_corpus_that_is_not_law_at_all(tmp_path: Path) -> None:
    """`write_site` is a plain function of its inputs, and the toy corpus is a whole site.

    The paths come back relative and sorted, which is what the summary line counts and what a
    caller would have to compare against a committed tree.
    """
    entry = _toy_entry()
    site = collect_site(
        generated_on=OBSERVED_ON,
        run=EvalRun.model_validate_json(latest_report(REPORTS).read_bytes()),
        report=Path("r.json"),
        entries=(entry,),
        configured=True,
        site_url="https://example.invalid",
    )
    written = write_site(tmp_path / "site", site)
    assert list(written) == sorted(written)
    assert all(not path.is_absolute() for path in written)
    assert Path("feeds/all.xml") in written
    assert Path(f"acts/{site.acts[0].slug}/index.html") in written
