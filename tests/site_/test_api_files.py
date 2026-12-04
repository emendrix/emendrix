"""The half of the API the site writes: the catalogue, the schemas, and nothing of the record.

Walked over built trees, because what the catalogue promises is a relationship between its
addresses and the files the same build wrote: an address that names no page is worse than no
catalogue at all, since the hosted MCP server hands those addresses to a model as permalinks.
"""

from __future__ import annotations

import json
import tomllib
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest
from helpers import REPO, REPORTS, SITE_URL, WATCHLIST, build, runner, twinned
from toy_substances import SITE_URL as TOY_URL
from toy_substances import substance_site

from emendrix import DISCLAIMER
from emendrix.cli import app
from emendrix.output import ChangelogEntry
from emendrix.output.schemas import SUFFIX, schema_document, schema_documents
from emendrix.site_.amending_api import AmendingFile
from emendrix.site_.api_files import CATALOGUE, PROVENANCE, Catalogue
from emendrix.site_.build import write_site
from emendrix.site_.substance_api import (
    SUBSTANCES,
    SubstanceFile,
    SubstanceIndex,
    substance_file_path,
)
from emendrix.watch.state import PendingConsolidation, WatchState
from eu_pins import OBSERVED_ON

SCHEMA_DIR = REPO / "docs" / "schema"

_REGENERATE = (
    "uv run python -c 'from pathlib import Path; from emendrix.site_.api_files import Catalogue; "
    "from emendrix.output.schemas import schema_document; "
    'Path("docs/schema/catalogue.schema.json").write_text('
    'schema_document("catalogue", Catalogue), encoding="utf-8")\''
)


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory, changelog_repo: Path) -> Path:
    return build(tmp_path_factory.mktemp("api") / "site", changelog_repo)


def _catalogue(site: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((site / CATALOGUE).read_text(encoding="utf-8"))
    return loaded


def _entries(repo: Path) -> list[ChangelogEntry]:
    payloads = sorted(repo.glob("*/*/changes/*.json"))
    assert payloads
    return [ChangelogEntry.model_validate_json(path.read_bytes()) for path in payloads]


def _page(site: Path, url: str) -> Path:
    assert url.startswith(f"{SITE_URL}/"), url
    return site / url.removeprefix(f"{SITE_URL}/") / "index.html"


def test_the_catalogue_lists_every_watched_act_sorted_quiet_ones_included(site: Path) -> None:
    catalogue = _catalogue(site)
    assert catalogue["catalogue_schema"] == "1.1"
    assert catalogue["checked_through"] is None, "this build was handed no poller record"
    assert all(act["waiting"] == [] for act in catalogue["acts"])
    assert catalogue["disclaimer"] == DISCLAIMER
    assert catalogue["provenance"] == PROVENANCE
    acts = catalogue["acts"]
    keys = [(act["corpus"], act["key"]) for act in acts]
    assert keys == sorted(keys)
    watched = tomllib.loads(WATCHLIST.read_text(encoding="utf-8"))["acts"]
    assert {key for _, key in keys} == {act["celex"] for act in watched}
    assert any(not act["events"] and not act["provisions"] for act in acts), "no quiet act"
    Catalogue.model_validate(catalogue)


def test_every_address_names_a_page_or_feed_the_same_build_wrote(site: Path) -> None:
    for act in _catalogue(site)["acts"]:
        assert _page(site, act["url"]).is_file(), act["url"]
        assert (site / act["feed"].removeprefix(f"{SITE_URL}/")).is_file(), act["feed"]
        for url in (*act["provisions"].values(), *act["events"].values()):
            assert _page(site, url).is_file(), url


def test_one_provision_per_touched_location_and_one_event_per_entry(
    site: Path, changelog_repo: Path
) -> None:
    entries = _entries(changelog_repo)
    rows = {act["key"]: act for act in _catalogue(site)["acts"]}
    for key in {entry.act.key for entry in entries}:
        mine = [entry for entry in entries if entry.act.key == key]
        touched = {emitted.change.location.canonical for entry in mine for emitted in entry.changes}
        assert set(rows[key]["provisions"]) == touched
        assert set(rows[key]["events"]) == {entry.key for entry in mine}
    assert "AN I" not in rows["32017R0745"]["provisions"], "an untouched annex has no page"


def test_the_api_files_are_byte_identical_across_two_builds(
    tmp_path: Path, changelog_repo: Path
) -> None:
    first = build(tmp_path / "one", changelog_repo)
    second = build(tmp_path / "two", changelog_repo)
    written = sorted(path.relative_to(first) for path in (first / "api").rglob("*.json"))
    assert written
    for name in written:
        assert (first / name).read_bytes() == (second / name).read_bytes(), name


def test_every_schema_the_site_writes_is_the_committed_file(site: Path) -> None:
    written = sorted((site / "api" / "v1" / "schema").iterdir())
    expected = {
        *schema_documents(),
        f"catalogue{SUFFIX}",
        f"amending{SUFFIX}",
        f"substance{SUFFIX}",
    }
    assert {path.name for path in written} == expected
    for path in written:
        assert path.read_bytes() == (SCHEMA_DIR / path.name).read_bytes(), path.name


def test_the_committed_catalogue_schema_is_what_the_model_generates() -> None:
    committed = (SCHEMA_DIR / f"catalogue{SUFFIX}").read_text(encoding="utf-8")
    assert committed == schema_document("catalogue", Catalogue), (
        f"docs/schema/catalogue{SUFFIX} differs from the model; if the change is intended, run "
        f"`{_REGENERATE}` from the repository root and read the diff"
    )


def test_the_site_writes_nothing_of_the_record(site: Path) -> None:
    """The record is served from the changelogs volume; a copy here would shadow it or go stale.

    The substance files are derived, like the catalogue: their list, and one file per number
    under `substances/`, which no path of the record uses. So is the list of amending acts."""
    under = sorted(
        path.relative_to(site / "api" / "v1").as_posix()
        for path in (site / "api" / "v1").rglob("*")
    )
    assert not (site / "api" / "v1" / "index.json").exists()
    derived = ("catalogue.json", "amending.json", "substances.json")
    assert all(name in derived or name.startswith(("schema", "substances/")) for name in under), (
        under
    )


def test_without_a_site_url_addresses_are_relative_and_no_feed_is_named(
    tmp_path: Path, changelog_repo: Path
) -> None:
    out = tmp_path / "site"
    arguments = [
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
    ]
    result = runner.invoke(app, arguments, env={"EMENDRIX_OUTPUT_REPO": ""})
    assert result.exit_code == 0, result.output
    for act in _catalogue(out)["acts"]:
        assert act["feed"] is None
        for url in (act["url"], *act["provisions"].values(), *act["events"].values()):
            assert not url.startswith("https://"), url
            assert (out / url / "index.html").is_file(), url


def _pending(
    act_key: str, version: str | None, state: str, first_seen: date
) -> PendingConsolidation:
    return PendingConsolidation(
        act_key=act_key,
        celex=act_key.split(":")[1],
        version=version,
        state=state,
        first_seen=first_seen,
        last_checked=date(2026, 9, 11),
    )


def test_the_poller_record_reaches_the_catalogue_per_act_oldest_first(
    tmp_path: Path, changelog_repo: Path
) -> None:
    """`checked_through` at the root, and each watched act's waiting rows on its own row.

    The state file is written by the poller's own model. One row names an act the watchlist
    does not hold, and it reaches no row: there is no act in the catalogue to hang it on.
    """
    state = WatchState(
        last_window_end=datetime(2026, 9, 11),
        pending=(
            _pending(
                "eu:32017R0745", "02017R0745-20260801", "consolidation_pending", date(2026, 9, 9)
            ),
            _pending("eu:32017R0745", None, "english_unavailable", date(2026, 9, 2)),
            _pending(
                "eu:31999R9999", "01999R9999-20260801", "consolidation_pending", date(2026, 9, 1)
            ),
        ),
    )
    path = tmp_path / "watch-state.json"
    path.write_text(state.model_dump_json(indent=2) + "\n", encoding="utf-8")
    out = build(tmp_path / "site", changelog_repo, "--watch-state", str(path))
    catalogue = _catalogue(out)
    assert catalogue["checked_through"] == "2026-09-11"
    rows = {act["key"]: act["waiting"] for act in catalogue["acts"]}
    assert rows["32017R0745"] == [
        {"version": None, "state": "english_unavailable", "first_seen": "2026-09-02"},
        {
            "version": "02017R0745-20260801",
            "state": "consolidation_pending",
            "first_seen": "2026-09-09",
        },
    ]
    assert "31999R9999" not in rows
    assert all(waiting == [] for key, waiting in rows.items() if key != "32017R0745")
    Catalogue.model_validate(catalogue)


# ------------------------------------------------------------------ the substance files

_REGENERATE_SUBSTANCE = (
    "uv run python -c 'from pathlib import Path; from emendrix.site_.substance_api import "
    "SubstanceFile; from emendrix.output.schemas import schema_document; "
    'Path("docs/schema/substance.schema.json").write_text('
    'schema_document("substance", SubstanceFile), encoding="utf-8")\''
)


@pytest.fixture(scope="module")
def substances(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("substance-api") / "site"
    write_site(out, substance_site())
    return out


def _local(site: Path, url: str) -> Path:
    path = site / url.removeprefix(f"{TOY_URL}/").split("#", 1)[0]
    return path / "index.html" if url.endswith("/") or "#" in url else path


def test_the_substance_list_names_every_number_and_the_index_no_landing_on_one(
    substances: Path,
) -> None:
    document = json.loads((substances / SUBSTANCES).read_text(encoding="utf-8"))
    SubstanceIndex.model_validate(document)
    assert document["substance_schema"] == "1.0"
    assert document["disclaimer"] == DISCLAIMER
    rows = {(row["scheme"], row["value"]): row for row in document["substances"]}
    assert list(rows)[-1] == ("index", "toy-i1")
    assert rows[("index", "toy-i1")]["page"] == rows[("cas", "toy-1")]["page"]
    assert rows[("index", "toy-i1")]["file"] == rows[("cas", "toy-1")]["file"]
    assert rows[("ec", "toy-e1")]["canonical"] == rows[("cas", "toy-1")]["page"]
    assert rows[("ec", "toy-e2")]["canonical"] == rows[("ec", "toy-e2")]["page"]
    for row in rows.values():
        assert _local(substances, row["page"]).is_file(), row
        assert _local(substances, row["file"]).is_file(), row


def test_a_substance_file_holds_its_entries_and_history_with_addresses_that_resolve(
    substances: Path,
) -> None:
    text = (substances / substance_file_path("cas", "toy-1")).read_text(encoding="utf-8")
    document = json.loads(text)
    SubstanceFile.model_validate(document)
    assert document["disclaimer"] == DISCLAIMER
    (entry,) = document["entries"]
    assert entry["entry"]["key"] == "k1" and entry["header"]
    (change,) = document["history"]
    assert change["kind"] == "amended" and change["dated"] == "2026-06-01"
    assert change["in_force"] is True
    assert entry["last_changed"] == change["event"]
    for url in (entry["act_page"], entry["provision_page"], change["event"]):
        page = _local(substances, url)
        assert page.is_file(), url
        if "#" in url:
            assert f'id="{url.split("#", 1)[1]}"' in page.read_text(encoding="utf-8")
    assert change["file"].endswith("/api/v1/toy/house-rules/changes/v2.json")


def test_the_committed_substance_schema_is_what_the_model_generates() -> None:
    committed = (SCHEMA_DIR / f"substance{SUFFIX}").read_text(encoding="utf-8")
    assert committed == schema_document("substance", SubstanceFile), (
        f"docs/schema/substance{SUFFIX} differs from the model; if the change is intended, run "
        f"`{_REGENERATE_SUBSTANCE}` from the repository root and read the diff"
    )


_REGENERATE_AMENDING = (
    "uv run python -c 'from pathlib import Path; from emendrix.site_.amending_api import "
    "AmendingFile; from emendrix.output.schemas import schema_document; "
    'Path("docs/schema/amending.schema.json").write_text('
    'schema_document("amending", AmendingFile), encoding="utf-8")\''
)


def test_the_committed_amending_schema_is_what_the_model_generates() -> None:
    committed = (SCHEMA_DIR / f"amending{SUFFIX}").read_text(encoding="utf-8")
    assert committed == schema_document("amending", AmendingFile), (
        f"docs/schema/amending{SUFFIX} differs from the model; if the change is intended, run "
        f"`{_REGENERATE_AMENDING}` from the repository root and read the diff"
    )


def test_a_twin_map_is_served_as_its_committed_bytes(tmp_path: Path, changelog_repo: Path) -> None:
    """The site copies the map; a re-serialisation would be a second document with one name."""
    repo = twinned(changelog_repo, tmp_path)
    built = build(tmp_path / "site", repo)
    name = "eu-32017R0745--eu-32017R0746.json"
    served = built / "api" / "v1" / "twins" / name
    assert served.read_bytes() == (repo / "twins" / name).read_bytes()
    assert sorted(p.name for p in (built / "api" / "v1" / "twins").iterdir()) == [name]
