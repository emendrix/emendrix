"""`emendrix_record.texts.TextShelf` over a store written here by hand, as gzipped JSON lines.

These tests import nothing of `emendrix`: the files are built line by line in the layout the
pipeline's writer uses, so they pin the member's reader on its own. They live here rather than
in the member's own tests because a module named `test_record_texts` there would share its
name with `tests/output/test_record_texts.py`, which holds the two sides equal over a store the
pipeline itself wrote, and the suite collects every test module by its bare name.
"""

from __future__ import annotations

import gzip
import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from emendrix_record.reads import Unavailable
from emendrix_record.texts import (
    MARKER_FILE,
    STATES_FILE,
    VERSIONS_FILE,
    ShelfFile,
    ShelfVersions,
    TextShelf,
    slug,
)


def _node(location: str, parent: str | None, text: str) -> dict[str, Any]:
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return {
        "location": location,
        "parent": parent,
        "heading": None,
        "text": text,
        "comparison_text": text,
        "digest": digest,
    }


_NODES = [
    _node("AR 1", None, "first words"),
    _node("AR 1 PA 1", "AR 1", "first"),
    _node("AN I", None, "an annex"),
]


def _header(**overrides: Any) -> dict[str, Any]:
    header = {
        "store_schema": "1.0",
        "corpus": "toy",
        "key": "house-rules",
        "version": "v1",
        "served_version": "v1",
        "language": "ENG",
        "nodes": len(_NODES),
        "units": 2,
    }
    return {**header, **overrides}


def _lines(header: dict[str, Any], nodes: list[dict[str, Any]]) -> bytes:
    body = "".join(json.dumps(line) + "\n" for line in [header, *nodes])
    return gzip.compress(body.encode("utf-8"), mtime=0)


@pytest.fixture
def store(tmp_path: Path) -> Path:
    (tmp_path / MARKER_FILE).write_text("emendrix text store\n", encoding="utf-8")
    act = tmp_path / "toy" / "house-rules"
    act.mkdir(parents=True)
    (act / "v1.jsonl.gz").write_bytes(_lines(_header(), _NODES))
    return tmp_path


def _write(store: Path, version: str, data: bytes) -> None:
    (store / "toy" / "house-rules" / f"{version}.jsonl.gz").write_bytes(data)


def test_a_version_reads_whole_with_its_header_and_nodes(store: Path) -> None:
    shelf = TextShelf(store)
    assert shelf.acts() == (("toy", "house-rules"),)
    assert shelf.versions("toy", "house-rules") == ("v1",)
    read = shelf.read("toy", "house-rules", "v1")
    assert isinstance(read, ShelfFile)
    assert read.header.served_version == "v1"
    assert [node.location for node in read.nodes] == ["AR 1", "AR 1 PA 1", "AN I"]
    assert read.nodes[1].parent == "AR 1"


def test_a_directory_without_the_marker_is_not_a_store(tmp_path: Path) -> None:
    shelf = TextShelf(tmp_path)
    read = shelf.read("toy", "house-rules", "v1")
    assert isinstance(read, Unavailable)
    assert "not a text store" in read.reason
    assert shelf.acts() == ()
    assert isinstance(shelf.dates("toy", "house-rules"), Unavailable)
    assert isinstance(shelf.states("toy", "house-rules"), Unavailable)


def test_a_missing_version_is_unavailable(store: Path) -> None:
    read = TextShelf(store).read("toy", "house-rules", "v9")
    assert isinstance(read, Unavailable)
    assert "not in the text store" in read.reason


@pytest.mark.parametrize(
    ("data", "said"),
    [
        (b"not gzip at all", "does not decompress"),
        (gzip.compress(b'{"store_schema": "1.0"}', mtime=0), "complete line"),
        (_lines(_header(version="v2"), _NODES), "the header names v2"),
        (_lines(_header(nodes=5), _NODES), "counts 5 nodes"),
        (_lines(_header(units=3), _NODES), "counts 3 units"),
        (
            _lines(_header(), [*_NODES[:2], {**_NODES[2], "digest": "0" * 64}]),
            "the digest of AN I",
        ),
        (_lines(_header(store_schema="2.0"), _NODES), "does not validate"),
        (_lines(_header(), [{"location": "AR 1"}]), "does not validate"),
    ],
    ids=[
        "bad-gzip",
        "no-final-newline",
        "wrong-version",
        "wrong-node-count",
        "wrong-unit-count",
        "bad-digest",
        "unknown-schema",
        "bad-node",
    ],
)
def test_every_corruption_the_writer_refuses_is_unavailable(
    store: Path, data: bytes, said: str
) -> None:
    _write(store, "v1", data)
    read = TextShelf(store).read("toy", "house-rules", "v1")
    assert isinstance(read, Unavailable)
    assert said in read.reason


def test_a_missing_versions_json_is_unavailable_with_a_reason(store: Path) -> None:
    read = TextShelf(store).dates("toy", "house-rules")
    assert isinstance(read, Unavailable)
    assert VERSIONS_FILE in read.reason and "no version dates" in read.reason


def test_versions_json_reads_dates_and_anchors(store: Path) -> None:
    document = {
        "anchors": {"AN I": "an-i", "AR 1": "ar-1"},
        "corpus": "toy",
        "key": "house-rules",
        "versions": [
            {"document_url": "u1", "version": "v1", "version_date": "2026-01-15"},
            {"document_url": "u3", "version": "v3", "version_date": None},
        ],
        "versions_schema": "1.0",
    }
    path = store / "toy" / "house-rules" / VERSIONS_FILE
    path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    read = TextShelf(store).dates("toy", "house-rules")
    assert isinstance(read, ShelfVersions)
    assert read.anchors == {"AN I": "an-i", "AR 1": "ar-1"}
    assert [(entry.version, entry.version_date) for entry in read.versions] == [
        ("v1", date(2026, 1, 15)),
        ("v3", None),
    ]
    path.write_text("{", encoding="utf-8")
    assert isinstance(TextShelf(store).dates("toy", "house-rules"), Unavailable)


def test_states_read_as_recorded_and_none_when_none_were(store: Path) -> None:
    shelf = TextShelf(store)
    assert shelf.states("toy", "house-rules") == ()
    document = {
        "store_schema": "1.0",
        "states": [{"version": "v3", "state": "consolidation_pending", "detail": "later"}],
    }
    path = store / "toy" / "house-rules" / STATES_FILE
    path.write_text(json.dumps(document), encoding="utf-8")
    states = shelf.states("toy", "house-rules")
    assert not isinstance(states, Unavailable)
    assert [(state.version, state.state) for state in states] == [("v3", "consolidation_pending")]
    path.write_text("[]", encoding="utf-8")
    assert isinstance(shelf.states("toy", "house-rules"), Unavailable)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("02017R0745-20250110", "02017R0745-20250110"), ("a/b c", "a_b_c"), ("...", "unnamed")],
)
def test_slug_files_a_name_the_way_the_writer_does(value: str, expected: str) -> None:
    assert slug(value) == expected


def test_a_climbing_name_stays_inside_the_store(store: Path) -> None:
    read = TextShelf(store).read("../..", "house-rules", "v1")
    assert isinstance(read, Unavailable)
