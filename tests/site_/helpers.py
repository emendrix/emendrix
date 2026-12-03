"""Driving the shipped command from a test, and reading back what it wrote.

Imported by name rather than injected as fixtures: `build` and `_tree` are plain functions
over a temporary directory, and a fixture would only hide which arguments a test ran under.
`tests/` has one conftest and no `__init__.py`, so pytest's prepend import mode puts this
directory on `sys.path` and sibling modules import from here the way they import `eu_pins`.

Every invocation pins the generated-on date and the report directory, because a site built
against the clock or against whatever report happened to be newest on the machine would make
the assertions below untestable rather than lenient.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from typer.testing import CliRunner

from emendrix.cli import app
from emendrix.core import ActId, ProvisionTree, VersionId
from emendrix.session import adapter_for
from emendrix.texts.labels import build_label_file, write_label_file
from emendrix.texts.store import TextStore
from emendrix.twins.build import twin_map
from emendrix.twins.write import open_repository, write_twin_map
from eu_pins import FIXTURE_DIR, IVDR, IVDR_TWIN, MDR, MDR_TWIN, MDR_V1, MDR_V2, OBSERVED_ON

runner = CliRunner()

REPO = Path(__file__).resolve().parents[2]
REPORTS = REPO / "reports" / "eval"
WATCHLIST = REPO / "watchlist.example.toml"

SITE_URL = "https://example.invalid/site"
"""A reserved-by-RFC domain: absolute enough to render feeds, never resolvable."""


def build(out: Path, repo: Path | None, *extra: str) -> Path:
    """`emendrix site build` through the shipped command line, offline. Returns `out`."""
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
        "--site-url",
        SITE_URL,
        *extra,
    ]
    if repo is not None:
        arguments.extend(("--changelogs", str(repo)))
    result = runner.invoke(app, arguments, env={"EMENDRIX_OUTPUT_REPO": ""})
    assert result.exit_code == 0, result.output
    return out


def twinned(repo: Path, into: Path) -> Path:
    """A copy of `repo` with the MDR/IVDR twin map committed into it, as `twins build` does.

    The map is built from the pinned fixtures of both acts by the shipped code and written by
    its own writer. A copy, because other suites read `repo` and must not see the map.
    """
    copy = into / "repo"
    shutil.copytree(repo, copy)
    trees: list[ProvisionTree] = []
    with adapter_for(FIXTURE_DIR, OBSERVED_ON) as adapter:
        for key, version in ((MDR, MDR_TWIN), (IVDR, IVDR_TWIN)):
            fetched = adapter.fetch_version(ActId(corpus="eu", key=key), VersionId(version))
            assert isinstance(fetched, ProvisionTree), fetched
            trees.append(fetched)
    written = write_twin_map(open_repository(copy), twin_map(*trees))
    assert written.revision, written
    return copy


LABELLED: tuple[tuple[str, tuple[str, ...]], ...] = (
    (MDR, (MDR_V1, MDR_V2, MDR_TWIN)),
    (IVDR, (IVDR_TWIN,)),
)
"""Every version the golden build labels a coordinate at: the transition's two and the twins'."""


def labelled(repo: Path, into: Path) -> Path:
    """`repo` with the `labels/` files `texts labels` commits, built from the pinned fixtures.

    The trees go into a text store under `into` and the shipped `build_label_file` reads the
    alinea sets back off it, so the files are the ones the command would write. `repo` is
    changed in place: pass a copy, as `twinned` returns, never a repository another suite reads.
    """
    store = TextStore.create_or_open(into / "texts")
    with adapter_for(FIXTURE_DIR, OBSERVED_ON) as adapter:
        for key, versions in LABELLED:
            act = ActId(corpus="eu", key=key)
            for version in versions:
                fetched = adapter.fetch_version(act, VersionId(version))
                assert isinstance(fetched, ProvisionTree), fetched
                store.write(fetched, version=version)
            document, unreadable = build_label_file(store, act)
            assert unreadable == 0 and set(document.versions) == set(versions), document
            _, revision, _ = write_label_file(open_repository(repo), document)
            assert revision, document
    return repo


_TAG = re.compile(r"<[^>]+>")


def text_of(rendered: str) -> str:
    """A page's words with its tags removed, and its character references left alone.

    For assertions about a sentence the markup emphasises part of. The disclaimer's lead is
    bold, so the constant it is built from is no longer one substring of the HTML while still
    being one substring of what a reader sees. Escaping is deliberately not undone: the escaped
    form is what the page must carry, and `escape(DISCLAIMER)` is what the assertions compare
    against.
    """
    return _TAG.sub("", rendered)


def _tree(out: Path) -> dict[str, bytes]:
    """Every file under a directory, keyed by its relative path. Bytes, so nothing is normalised."""
    return {
        str(path.relative_to(out)): path.read_bytes()
        for path in sorted(out.rglob("*"))
        if path.is_file()
    }
