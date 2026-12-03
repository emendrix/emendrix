"""Site labels follow the alinea rule where the act's `labels/` file knows the version.

A point's label leaves out an alinea the act does not print, and only the version's alinea set,
committed under `labels/` by `emendrix texts labels`, says which those are. These tests build a
whole site over a toy event whose one change sits at a point below an alinea, once with a label
file and once without, and read the provision page, the provision feed and the search index
back off disk. The coordinates are shapes, not law: `AR 2 ALN 1 PO 42` is a point under an
article's only alinea that holds points, and `AR 5 PA 1 ALN 1 PTA (h)` one under a paragraph
whose alineas both hold points, which the set names and the label keeps.
"""

from __future__ import annotations

import json
from pathlib import Path

from helpers import REPORTS, SITE_URL, WATCHLIST, runner
from site_entries import OBSERVED_ON

from emendrix.cli import app
from emendrix.core import ProvisionLocation, ProvisionTree
from emendrix.diff import compute_delta
from emendrix.eval_.readme_table import latest_report
from emendrix.eval_.runner import EvalRun
from emendrix.output import ChangelogEntry, diff_only_entry
from emendrix.site_.act_site import NO_LABEL_FILES
from emendrix.site_.build import write_site
from emendrix.site_.inputs import collect_site
from emendrix.site_.provision_feeds import provision_feed_path
from emendrix.site_.urls import provision_href
from emendrix.texts.labels import LabelFile, LabelFiles
from toy_corpus import HOUSE_RULES, V1, V2, ToyCorpusAdapter

POINT = "AR 2 ALN 1 PO 42"
KEPT_POINT = "AR 5 PA 1 ALN 1 PTA (h)"


def _entry(canonical: str) -> ChangelogEntry:
    """The toy event, its first change moved to `canonical` and the rest dropped."""
    adapter = ToyCorpusAdapter(observed_on=OBSERVED_ON)
    before, after = adapter.fetch_version(HOUSE_RULES, V1), adapter.fetch_version(HOUSE_RULES, V2)
    assert isinstance(before, ProvisionTree) and isinstance(after, ProvisionTree)
    entry = diff_only_entry(compute_delta(before, after), detected_on=OBSERVED_ON)
    first = entry.changes[0]
    provision = first.change.provision.model_copy(
        update={"location": ProvisionLocation.parse(canonical)}
    )
    change = first.change.model_copy(update={"provision": provision})
    return entry.model_copy(update={"changes": (first.model_copy(update={"change": change}),)})


def _files(*kept: str) -> LabelFiles:
    document = LabelFile(corpus=HOUSE_RULES.corpus, key=HOUSE_RULES.key, versions={V2: kept})
    return LabelFiles(files={f"{HOUSE_RULES.corpus}/{HOUSE_RULES.key}": document})


def _built(out: Path, canonical: str, files: LabelFiles | None) -> dict[str, str]:
    """The provision page, its feed and the search index of a site holding the one change."""
    site = collect_site(
        generated_on=OBSERVED_ON,
        run=EvalRun.model_validate_json(latest_report(REPORTS).read_bytes()),
        report=Path("r.json"),
        entries=(_entry(canonical),),
        site_url=SITE_URL,
        label_files=NO_LABEL_FILES if files is None else files,
    )
    write_site(out, site)
    act = site.acts[0]
    return {
        "page": (out / provision_href(act.slug, canonical) / "index.html").read_text("utf-8"),
        "feed": (out / provision_feed_path(act, canonical)).read_text("utf-8"),
        "index": (out / "search-index.json").read_text("utf-8"),
    }


def _index_labels(index: str) -> list[str]:
    return [row["label"] for row in json.loads(index)["entries"] if row["kind"] == "provision"]


def test_a_lone_alinea_before_a_point_is_left_out_on_every_surface(tmp_path: Path) -> None:
    built = _built(tmp_path, POINT, _files())
    assert "Art. 2(42)" in built["page"]
    assert "Art. 2(1)(42)" not in built["page"]
    assert "Art. 2(42)" in built["feed"]
    assert "Art. 2(1)(42)" not in built["feed"]
    assert _index_labels(built["index"]) == [f"Art. 2(42) — {HOUSE_RULES.key}"]


def test_an_alinea_the_set_names_keeps_its_number(tmp_path: Path) -> None:
    built = _built(tmp_path, KEPT_POINT, _files("AR 5 PA 1"))
    assert "Art. 5(1)(1)(h)" in built["page"]
    assert "Art. 5(1)(1)(h)" in built["feed"]
    assert _index_labels(built["index"]) == [f"Art. 5(1)(1)(h) — {HOUSE_RULES.key}"]


def test_the_same_alinea_drops_when_the_set_does_not_name_its_parent(tmp_path: Path) -> None:
    built = _built(tmp_path, KEPT_POINT, _files("AR 9"))
    assert "Art. 5(1)(h)" in built["page"]
    assert "Art. 5(1)(1)(h)" not in built["page"]


def test_without_a_label_file_every_level_prints(tmp_path: Path) -> None:
    built = _built(tmp_path, POINT, None)
    assert "Art. 2(1)(42)" in built["page"]
    assert "Art. 2(1)(42)" in built["feed"]
    assert _index_labels(built["index"]) == [f"Art. 2(1)(42) — {HOUSE_RULES.key}"]


def test_a_version_the_file_does_not_list_prints_every_level(tmp_path: Path) -> None:
    document = LabelFile(corpus=HOUSE_RULES.corpus, key=HOUSE_RULES.key, versions={V1: ()})
    files = LabelFiles(files={f"{HOUSE_RULES.corpus}/{HOUSE_RULES.key}": document})
    built = _built(tmp_path, POINT, files)
    assert "Art. 2(1)(42)" in built["page"]


def test_the_build_names_a_label_file_that_did_not_validate(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / "labels").mkdir(parents=True)
    (repo / "labels" / "eu-32017R0745.json").write_text("{}", encoding="utf-8")
    arguments = ["site", "build", "--out", str(tmp_path / "site"), "--report-dir", str(REPORTS)]
    arguments += ["--watchlist", str(WATCHLIST), "--generated-on", OBSERVED_ON.isoformat()]
    result = runner.invoke(
        app, [*arguments, "--changelogs", str(repo)], env={"EMENDRIX_OUTPUT_REPO": ""}
    )
    assert result.exit_code == 0, result.output
    assert "label file labels/eu-32017R0745.json did not validate" in result.output
