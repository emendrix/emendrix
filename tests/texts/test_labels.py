"""`labels/`: each act's alinea sets, built from the text store and committed when they move."""

from __future__ import annotations

import json
import subprocess
from datetime import date
from pathlib import Path

import pytest
from typer.testing import CliRunner

from emendrix.cli import app
from emendrix.core import ActId, ProvisionNode, ProvisionTree, VersionId
from emendrix.diff import compute_delta
from emendrix.eu.identifiers import Celex, act_id
from emendrix.output import OutputRepo, diff_only_entry
from emendrix.output.config import OUTPUT_REPO_ENV
from emendrix.output.index import index_files
from emendrix.session import adapter_for
from emendrix.site_.entries import read_entries
from emendrix.texts.config import TEXT_STORE_ENV
from emendrix.texts.labels import (
    LabelFile,
    LabelFiles,
    NotARepository,
    build_label_file,
    kept_for,
    label_acts,
    labels_path,
    open_repository,
    read_label_files,
    render,
    write_label_file,
)
from emendrix.texts.store import TextStore
from eu_pins import FIXTURE_DIR, MDR, OBSERVED_ON
from toy_corpus import HOUSE_RULES, V1, V2, ToyCorpusAdapter

runner = CliRunner()

ALPHA = ActId(corpus="toy", key="alpha")


def _node(location: str, *children: ProvisionNode) -> ProvisionNode:
    """A placeholder node: its text is its own location's words, never legal text."""
    words = " ".join([f"w {location}", *(str(child.text) for child in children)])
    return ProvisionNode.from_plain_text(location, words, children=children)


def _points(alinea: str, *points: str) -> ProvisionNode:
    return _node(alinea, *(_node(f"{alinea} PO {point}") for point in points))


def _tree(version: str, *roots: ProvisionNode) -> ProvisionTree:
    return ProvisionTree(act=ALPHA, version=VersionId(version), language="ENG", roots=roots)


def _store(path: Path) -> TextStore:
    """Two versions: in `v1` two alineas of `AR 1` hold points, in `v2` only one does."""
    store = TextStore.create_or_open(path)
    v1 = _node("AR 1", _points("AR 1 ALN 1", "1", "2"), _points("AR 1 ALN 2", "1"))
    v2 = _node("AR 1", _points("AR 1 ALN 1", "1", "2"), _node("AR 1 ALN 2"))
    store.write(_tree("v1", v1, _node("AR 2")), version="v1")
    store.write(_tree("v2", v2, _node("AR 2")), version="v2")
    return store


def _repo(path: Path) -> OutputRepo:
    """A changelog repository emendrix created, holding one toy event and its indexes."""
    adapter = ToyCorpusAdapter(observed_on=OBSERVED_ON)
    before, after = adapter.fetch_version(HOUSE_RULES, V1), adapter.fetch_version(HOUSE_RULES, V2)
    assert isinstance(before, ProvisionTree) and isinstance(after, ProvisionTree)
    repo = OutputRepo.open(path)
    entry = diff_only_entry(compute_delta(before, after), detected_on=date(2026, 8, 6))
    assert repo.write(entry).committed
    return repo


def _log(path: Path) -> list[str]:
    listed = subprocess.run(
        ["git", "log", "--format=%s"], cwd=path, capture_output=True, text=True, check=True
    )
    return listed.stdout.splitlines()


def test_each_stored_version_gets_its_own_set_and_a_bad_file_is_counted(tmp_path: Path) -> None:
    store = _store(tmp_path / "store")
    (store.act_dir("toy", "alpha") / "v3.jsonl.gz").write_bytes(b"not gzip")
    document, unreadable = build_label_file(store, ALPHA)
    assert document.versions == {"v1": ("AR 1",), "v2": ()}
    assert unreadable == 1
    assert json.loads(render(document)) == {
        "corpus": "toy",
        "key": "alpha",
        "schema": "1.0",
        "versions": {"v1": ["AR 1"], "v2": []},
    }
    assert render(document).endswith("}\n")


def test_the_path_uses_the_twins_slug_at_the_repository_root() -> None:
    assert labels_path(ActId(corpus="eu", key="32024R1689")) == "labels/eu-32024R1689.json"


def test_a_first_write_commits_the_file_alone_and_a_rebuild_commits_nothing(
    tmp_path: Path,
) -> None:
    store, repo = _store(tmp_path / "store"), _repo(tmp_path / "changelog")
    before = len(_log(repo.path))
    document, _ = build_label_file(store, ALPHA)
    path, revision, unchanged = write_label_file(repo, document)
    assert (path, unchanged) == ("labels/toy-alpha.json", False)
    assert revision is not None
    assert _log(repo.path)[0] == "labels: toy/alpha alinea sets for 2 versions"
    assert (repo.path / path).read_text(encoding="utf-8") == render(document)
    assert write_label_file(repo, document)[1:] == (None, True)
    assert len(_log(repo.path)) == before + 1


def test_a_dry_run_writes_nothing_and_says_whether_it_would(tmp_path: Path) -> None:
    store, repo = _store(tmp_path / "store"), _repo(tmp_path / "changelog")
    before = _log(repo.path)
    dry = label_acts(store, repo, [ALPHA], dry_run=True)
    assert [(each.outcome, each.versions, each.with_alineas) for each in dry.acts] == [
        ("would_write", 2, 1)
    ]
    assert not (repo.path / "labels").exists()
    assert _log(repo.path) == before
    label_acts(store, repo, [ALPHA], dry_run=False)
    again = label_acts(store, repo, [ALPHA], dry_run=True)
    assert [each.outcome for each in again.acts] == ["unchanged"]


def test_an_act_with_nothing_stored_writes_nothing(tmp_path: Path) -> None:
    store, repo = _store(tmp_path / "store"), _repo(tmp_path / "changelog")
    result = label_acts(store, repo, [ActId(corpus="toy", key="beta")], dry_run=False)
    assert [each.outcome for each in result.acts] == ["nothing_stored"]
    assert not (repo.path / "labels").exists()


def test_the_files_read_back_and_unknown_means_none(tmp_path: Path) -> None:
    store, repo = _store(tmp_path / "store"), _repo(tmp_path / "changelog")
    label_acts(store, repo, [ALPHA], dry_run=False)
    (repo.path / "labels" / "toy-broken.json").write_text("{}", encoding="utf-8")
    files = read_label_files(repo.path)
    assert list(files.files) == ["toy/alpha"]
    assert isinstance(files.files["toy/alpha"], LabelFile)
    assert files.unreadable == ("labels/toy-broken.json",)
    assert kept_for(files, ALPHA, "v1") == frozenset({"AR 1"})
    assert kept_for(files, ALPHA, "v2") == frozenset()
    assert kept_for(files, ALPHA, "v9") is None
    assert kept_for(files, ActId(corpus="toy", key="beta"), "v1") is None
    assert read_label_files(tmp_path / "elsewhere") == LabelFiles()


def test_no_index_or_page_reader_sees_the_labels_directory(tmp_path: Path) -> None:
    store, repo = _store(tmp_path / "store"), _repo(tmp_path / "changelog")
    indexes, entries = index_files(repo.path), read_entries(repo.path)
    label_acts(store, repo, [ALPHA], dry_run=False)
    assert (repo.path / "labels" / "toy-alpha.json").is_file()
    assert index_files(repo.path) == indexes
    assert read_entries(repo.path) == entries


def test_a_path_with_no_repository_is_refused_rather_than_created(tmp_path: Path) -> None:
    with pytest.raises(NotARepository, match="not a git repository yet"):
        open_repository(tmp_path / "nowhere")
    assert not (tmp_path / "nowhere").exists()


# ------------------------------------------------------------------ the command


def _watchlist(tmp_path: Path) -> Path:
    path = tmp_path / "watchlist.toml"
    path.write_text(f'[[acts]]\ncelex = "{MDR}"\n', encoding="utf-8")
    return path


def _labels(watchlist: Path, *flags: str) -> list[str]:
    return ["texts", "labels", "--watchlist", str(watchlist), *flags]


@pytest.fixture
def no_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(TEXT_STORE_ENV, raising=False)
    monkeypatch.delenv(OUTPUT_REPO_ENV, raising=False)


@pytest.mark.usefixtures("no_env")
def test_the_command_commits_once_and_then_finds_nothing_to_do(tmp_path: Path) -> None:
    version = "02017R0745-20260101"
    with adapter_for(FIXTURE_DIR, OBSERVED_ON) as adapter:
        tree = adapter.fetch_version(act_id(Celex.parse(MDR)), VersionId(version))
    assert isinstance(tree, ProvisionTree)
    store = TextStore.create_or_open(tmp_path / "store")
    store.write(tree, version=version)
    repo = _repo(tmp_path / "changelog")
    flags = ("--text-store", str(store.root), "--output-repo", str(repo.path))
    watchlist = _watchlist(tmp_path)
    dry = runner.invoke(app, _labels(watchlist, *flags, "--dry-run"))
    assert dry.exit_code == 0, dry.output
    assert "would write labels/eu-32017R0745.json" in dry.stderr
    assert not (repo.path / "labels").exists()
    first = runner.invoke(app, _labels(watchlist, *flags, "--summary", "json"))
    assert first.exit_code == 0, first.output
    [act] = json.loads(first.stderr.strip().splitlines()[-1])["acts"]
    assert (act["outcome"], act["versions"], act["unreadable"]) == ("written", 1, 0)
    written = json.loads((repo.path / "labels" / "eu-32017R0745.json").read_bytes())
    assert written["versions"] == {version: []}
    second = runner.invoke(app, _labels(watchlist, *flags))
    assert second.exit_code == 0, second.output
    assert "unchanged labels/eu-32017R0745.json" in second.stderr


@pytest.mark.usefixtures("no_env")
def test_the_command_refuses_without_a_store_or_a_repository(tmp_path: Path) -> None:
    watchlist = _watchlist(tmp_path)
    no_store = runner.invoke(app, _labels(watchlist, "--output-repo", str(tmp_path / "r")))
    assert no_store.exit_code == 2
    assert "no text store is configured" in no_store.stderr
    store = TextStore.create_or_open(tmp_path / "store").root
    no_repo = runner.invoke(app, _labels(watchlist, "--text-store", str(store)))
    assert no_repo.exit_code == 2
    assert "no changelog repository is configured" in no_repo.stderr
    flags = ("--text-store", str(store), "--output-repo", str(tmp_path / "nowhere"))
    not_a_repo = runner.invoke(app, _labels(watchlist, *flags))
    assert not_a_repo.exit_code == 2
    assert "not a git repository yet" in not_a_repo.stderr
    not_a_store = runner.invoke(
        app, _labels(watchlist, "--text-store", str(tmp_path), "--output-repo", str(tmp_path))
    )
    assert not_a_store.exit_code == 2
