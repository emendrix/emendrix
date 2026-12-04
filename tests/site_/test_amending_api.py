"""`api/v1/amending.json`: every amending act the record names, as the site names it.

What it promises is a relationship with the rest of the build: one row per amending act the site
resolved, the watched acts its own pages list under it, and a page address the same build wrote.
The names are the site's resolution handed through unchanged, so a row is checked against
`SiteInputs.amending`, never against a reading of the key.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from helpers import REPORTS, SITE_URL, WATCHLIST, build, runner
from site_entries import attributed_entry

from emendrix import DISCLAIMER
from emendrix.cli import app
from emendrix.core import ActId
from emendrix.eval_.readme_table import latest_report
from emendrix.eval_.runner import EvalRun
from emendrix.output.schemas import SUFFIX, schema_document
from emendrix.site_.amending import AmendingAct
from emendrix.site_.amending_api import (
    AMENDING,
    PROVENANCE,
    AmendingFile,
    amending_document,
    amending_files,
)
from emendrix.site_.api_files import API_ROOT
from emendrix.site_.inputs import SiteInputs, collect_site
from emendrix.site_.instruments import amended_by
from eu_pins import OBSERVED_ON
from toy_corpus import AMENDMENT

SECOND = ActId(corpus="toy", key="second-house")
BARE = "toy-claim-only"
"""A key the site resolved but no change of a watched act names, so it has no page."""


def _toy(site_url: str = "https://example.invalid/site") -> SiteInputs:
    first = attributed_entry()
    site = collect_site(
        generated_on=date(2026, 8, 9),
        run=EvalRun.model_validate_json(latest_report(REPORTS).read_bytes()),
        report=Path("r.json"),
        entries=(first, first.model_copy(update={"act": SECOND})),
        site_url=site_url,
        amending_numbers={AMENDMENT.key: "Rule change 1"},
    )
    named = site.amending[AMENDMENT.key].model_copy(update={"label": "June rule change"})
    return site.model_copy(update={"amending": {AMENDMENT.key: named, BARE: AmendingAct(key=BARE)}})


def test_one_row_per_resolved_act_sorted_with_the_names_as_the_site_resolved_them() -> None:
    site = _toy()
    document = amending_document(site)
    assert document.disclaimer == DISCLAIMER
    assert document.provenance == PROVENANCE
    assert [row.key for row in document.acts] == sorted(site.amending)
    for row in document.acts:
        act = site.amending[row.key]
        assert (row.number, row.title, row.label, row.eurlex_url) == (
            act.number,
            act.title,
            act.label,
            act.eurlex_url,
        )


def test_amends_is_what_the_amending_pages_list_and_a_claim_only_key_is_kept() -> None:
    site = _toy()
    found = amended_by(site)
    rows = {row.key: row for row in amending_document(site).acts}
    assert rows[AMENDMENT.key].amends == ("toy/house-rules", "toy/second-house")
    assert rows[AMENDMENT.key].amends == tuple(
        sorted({f"{act.act.corpus}/{act.act.key}" for act, _ in found[AMENDMENT.key]})
    )
    assert rows[AMENDMENT.key].url == (f"https://example.invalid/site/amendments/{AMENDMENT.key}/")
    assert BARE not in found
    assert (rows[BARE].url, rows[BARE].amends, rows[BARE].number) == ("", (), "")


def test_without_a_site_url_the_page_address_is_root_relative() -> None:
    rows = {row.key: row for row in amending_document(_toy(site_url="")).acts}
    assert rows[AMENDMENT.key].url == f"amendments/{AMENDMENT.key}/"


def test_the_file_and_its_schema_are_written_in_the_model_s_own_key_order() -> None:
    files = amending_files(_toy())
    assert set(files) == {AMENDING, f"{API_ROOT}schema/amending{SUFFIX}"}
    text = files[AMENDING]
    assert text.endswith("}\n")
    assert list(json.loads(text)) == ["amending_schema", "disclaimer", "provenance", "acts"]
    assert AmendingFile.model_validate_json(text) == amending_document(_toy())
    assert files[f"{API_ROOT}schema/amending{SUFFIX}"] == schema_document("amending", AmendingFile)


# ------------------------------------------------------------------ over a built tree


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory, changelog_repo: Path) -> Path:
    return build(tmp_path_factory.mktemp("amending") / "site", changelog_repo)


def _file(site: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((site / AMENDING).read_text(encoding="utf-8"))
    return loaded


def test_every_page_address_is_a_page_the_same_build_wrote(site: Path) -> None:
    acts = _file(site)["acts"]
    assert acts, "the fixture corpus names no amending act"
    assert [act["key"] for act in acts] == sorted(act["key"] for act in acts)
    for act in acts:
        if act["url"]:
            assert act["url"].startswith(f"{SITE_URL}/"), act["url"]
            page = site / act["url"].removeprefix(f"{SITE_URL}/") / "index.html"
            assert page.is_file(), act["url"]
            assert act["amends"]
        else:
            assert act["amends"] == []
        assert act["amends"] == sorted(act["amends"])


def test_two_builds_write_the_same_bytes(tmp_path: Path, changelog_repo: Path) -> None:
    first = build(tmp_path / "one", changelog_repo)
    second = build(tmp_path / "two", changelog_repo)
    assert (first / AMENDING).read_bytes() == (second / AMENDING).read_bytes()


def test_a_build_without_a_site_url_writes_relative_addresses(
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
    for act in _file(out)["acts"]:
        assert not act["url"].startswith(("https://", "/")), act["url"]
        if act["url"]:
            assert (out / act["url"] / "index.html").is_file(), act["url"]
