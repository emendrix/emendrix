"""The member's readers of the text store and the twin maps read what this package writes.

`emendrix_record.texts` and `emendrix_record.twins` cannot import `emendrix`, so each carries
its own models of files the pipeline writes: the version files, `states.json` and
`versions.json` of the text store, and the twin maps of the changelogs repository. This module
imports both sides and holds each copy to its original, over a store `TextStore` filled from the
toy corpus and a map `render` wrote.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import BaseModel

from emendrix import DISCLAIMER
from emendrix.core import ActId, ProvisionNode, ProvisionTree, VersionId
from emendrix.output.json_out import slug
from emendrix.texts import model as written
from emendrix.texts.build import build_store
from emendrix.texts.model import StatesFile, StoredVersionFile, VersionsFile
from emendrix.texts.store import TextStore
from emendrix.twins import model as twin_written
from emendrix.twins.build import render, twin_map
from emendrix.twins.model import twins_path
from emendrix_record import texts as read
from emendrix_record import twins as twin_read
from emendrix_record.reads import Unavailable
from eu_pins import OBSERVED_ON
from toy_corpus import HOUSE_RULES, ToyCorpusAdapter

MIRRORS: tuple[tuple[type[BaseModel], type[BaseModel]], ...] = (
    (read.ShelfVersion, written.StoredVersion),
    (read.ShelfNode, written.StoredNode),
    (read.ShelfState, written.StoredState),
    (read.ShelfVersionDate, written.StoredVersionDate),
    (read.ShelfVersions, written.VersionsFile),
    (twin_read.TwinMethod, twin_written.TwinMethod),
    (twin_read.TwinSide, twin_written.TwinSide),
    (twin_read.TwinAlignedChild, twin_written.AlignedChild),
    (twin_read.TwinPassage, twin_written.Passage),
    (twin_read.TwinPair, twin_written.TwinPair),
    (twin_read.TwinUnpaired, twin_written.Unpaired),
    (twin_read.TwinMap, twin_written.TwinMap),
)
"""Each reader model beside the writer model it mirrors, field for field."""

ALPHA = ActId(corpus="toy", key="alpha")
BETA = ActId(corpus="toy", key="beta")


def _words(count: int, start: int, change: dict[int, str] | None = None) -> str:
    """Numbered placeholder words, not legal text, with the words at given offsets replaced."""
    chosen = [f"w{index:03d}" for index in range(start, start + count)]
    for offset, word in (change or {}).items():
        chosen[offset] = word
    return " ".join(chosen)


def _node(location: str, body: str, *children: ProvisionNode) -> ProvisionNode:
    whole = " ".join([body, *(str(child.text) for child in children)])
    return ProvisionNode.from_plain_text(location, whole, children=children)


def _tree(act: ActId, version: str, *roots: ProvisionNode) -> ProvisionTree:
    return ProvisionTree(act=act, version=VersionId(version), language="ENG", roots=roots)


@pytest.mark.parametrize(("mine", "theirs"), MIRRORS, ids=[mine.__name__ for mine, _ in MIRRORS])
def test_every_mirrored_model_names_the_writers_fields_in_order(
    mine: type[BaseModel], theirs: type[BaseModel]
) -> None:
    assert list(mine.model_fields) == list(theirs.model_fields)


def test_the_file_names_and_the_marker_are_the_writers() -> None:
    assert (read.MARKER_FILE, read.STATES_FILE, read.VERSIONS_FILE, read.VERSION_SUFFIX) == (
        written.MARKER_FILE,
        written.STATES_FILE,
        written.VERSIONS_FILE,
        written.VERSION_SUFFIX,
    )
    assert twin_read.TWINS_DIR == twin_written.TWINS_DIR


@pytest.mark.parametrize(
    "value",
    ["02017R0745-20250110", "a/b c", "...", "", "../etc", "v1", "é", "-x-", "AR 5 PA 1"],
)
def test_slug_is_the_writers(value: str) -> None:
    assert read.slug(value) == slug(value)


@pytest.fixture
def store(tmp_path: Path) -> TextStore:
    built = TextStore.create_or_open(tmp_path / "store")
    build_store(ToyCorpusAdapter(observed_on=OBSERVED_ON), built, [HOUSE_RULES])
    return built


def test_the_shelf_reads_every_stored_version_node_for_node(store: TextStore) -> None:
    shelf = read.TextShelf(store.root)
    assert shelf.acts() == store.acts()
    assert shelf.versions("toy", "house-rules") == store.versions("toy", "house-rules") != ()
    for version in store.versions("toy", "house-rules"):
        mine = shelf.read("toy", "house-rules", version)
        theirs = store.read("toy", "house-rules", version)
        assert isinstance(mine, read.ShelfFile)
        assert isinstance(theirs, StoredVersionFile)
        assert mine.header.model_dump() == theirs.header.model_dump()
        assert [each.model_dump() for each in mine.nodes] == [
            each.model_dump() for each in theirs.nodes
        ]


def test_the_shelf_refuses_what_the_writer_refuses(store: TextStore) -> None:
    path = store.version_path("toy", "house-rules", "v1")
    path.write_bytes(path.read_bytes()[:-8])
    assert isinstance(store.read("toy", "house-rules", "v1"), written.UnreadableVersion)
    assert isinstance(read.TextShelf(store.root).read("toy", "house-rules", "v1"), Unavailable)


def test_the_shelf_reads_versions_json_as_written(store: TextStore) -> None:
    mine = read.TextShelf(store.root).dates("toy", "house-rules")
    theirs = store.version_dates("toy", "house-rules")
    assert isinstance(mine, read.ShelfVersions)
    assert isinstance(theirs, VersionsFile)
    assert mine.model_dump(mode="json") == theirs.model_dump(mode="json")
    assert mine.model_dump_json(indent=2) + "\n" == (
        store.act_dir("toy", "house-rules") / written.VERSIONS_FILE
    ).read_text(encoding="utf-8")


def test_the_shelf_reads_states_as_written(store: TextStore) -> None:
    mine = read.TextShelf(store.root).states("toy", "house-rules")
    theirs = store.states("toy", "house-rules")
    assert not isinstance(mine, Unavailable)
    assert isinstance(theirs, StatesFile)
    assert [each.model_dump() for each in mine] == [each.model_dump() for each in theirs.states]
    assert mine != ()


def test_the_twin_reader_reads_a_rendered_map_and_answers_from_both_sides(
    tmp_path: Path,
) -> None:
    alpha = _tree(
        ALPHA,
        "v1",
        _node("AR 1", _words(40, 0)),
        _node("AR 2", _words(40, 100), _node("AR 2 PA 1", _words(20, 200))),
        _node("AR 5", _words(40, 500)),
    )
    beta = _tree(
        BETA,
        "b1",
        _node("AR 1", _words(40, 100, {3: "x"}), _node("AR 1 PA 1", _words(20, 200))),
        _node("AR 3", _words(40, 0)),
        _node("AR 9", _words(40, 900)),
    )
    document = twin_map(beta, alpha)
    pair = next(each for each in document.pairs if each.passages)
    assert pair.children and document.unpaired_a, "the map exercises every part of the model"
    relative = twins_path(ALPHA, BETA)
    (tmp_path / relative).parent.mkdir()
    (tmp_path / relative).write_text(render(document), encoding="utf-8")

    (found,) = twin_read.twin_maps(tmp_path)
    assert isinstance(found, twin_read.TwinMapFile)
    assert found.path == relative
    assert found.document.model_dump(mode="json") == document.model_dump(mode="json")
    assert found.document.disclaimer == DISCLAIMER

    from_a = twin_read.twin_of(tmp_path, "toy", "alpha", pair.a)
    from_b = twin_read.twin_of(tmp_path, "toy", "beta", pair.b)
    assert isinstance(from_a, twin_read.TwinAnswer)
    assert isinstance(from_b, twin_read.TwinAnswer)
    assert from_a.twins[0].twin_unit == pair.b and from_b.twins[0].twin_unit == pair.a
    assert from_a.twins[0].pair.model_dump() == pair.model_dump()
    unpaired = twin_read.twin_of(tmp_path, "toy", "alpha", document.unpaired_a[0].unit)
    assert isinstance(unpaired, Unavailable) and "has no twin" in unpaired.reason
