"""The twin index the search page groups by: both directions of every pair, read from a site's
`api/v1/twins/`, an unreadable map skipped and logged once, no site an empty index, and a
change to the maps picked up without a restart."""

from __future__ import annotations

import logging
import os
from pathlib import Path

import pytest

from emendrix_record import DISCLAIMER
from emendrix_record.twins import TWINS_DIR, TwinMap, TwinMethod, TwinPair, TwinSide
from emendrix_service.search.twins import API_DIR, TwinIndex, TwinSource, load_twins

HOUSE = ("toy", "house-rules", "AR 1")
GARDEN = ("toy", "garden-rules", "AR 1")
NAME = "toy-garden-rules--toy-house-rules.json"


def write_map(
    site: Path,
    a: tuple[str, str, str] = GARDEN,
    b: tuple[str, str, str] = HOUSE,
    name: str = NAME,
) -> Path:
    """One published map under `site`, pairing unit `a` with unit `b`."""
    document = TwinMap(
        twins_schema="1.0",
        disclaimer=DISCLAIMER,
        method=TwinMethod(measure="word-ratio", floor=0.8, verified_on="2026-10-19"),
        a=TwinSide(corpus=a[0], key=a[1], version="v2"),
        b=TwinSide(corpus=b[0], key=b[1], version="v3"),
        pairs=(
            TwinPair(
                a=a[2],
                b=b[2],
                ratio=0.9,
                identical=False,
                children=(),
                passages=(),
                passages_omitted=0,
                passages_withheld=False,
                headings_equal=False,
            ),
        ),
        unpaired_a=(),
        unpaired_b=(),
    )
    directory = site / API_DIR / TWINS_DIR
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(document.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return path


def test_svc_search_twins_index_holds_both_directions(tmp_path: Path) -> None:
    write_map(tmp_path)
    index = load_twins(tmp_path)
    assert index.of(HOUSE) == frozenset({GARDEN})
    assert index.of(GARDEN) == frozenset({HOUSE})
    assert index.of(("toy", "house-rules", "AR 2")) == frozenset()
    assert index.unreadable == ()


def test_svc_search_twins_no_site_or_no_maps_is_an_empty_index(tmp_path: Path) -> None:
    assert load_twins(None) == TwinIndex()
    assert load_twins(tmp_path).twins == {}
    assert TwinSource(None).get().of(HOUSE) == frozenset()


def test_svc_search_twins_an_unreadable_map_is_skipped_and_logged_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    write_map(tmp_path)
    (tmp_path / API_DIR / TWINS_DIR / "broken.json").write_text("{", encoding="utf-8")
    source = TwinSource(tmp_path)
    with caplog.at_level(logging.WARNING, logger="emendrix_service.search.twins"):
        index = source.get()
        write_map(tmp_path, name="toy-a--toy-b.json")
        source.get()
    assert index.of(HOUSE) == frozenset({GARDEN})
    assert len(index.unreadable) == 1 and "twins/broken.json" in index.unreadable[0]
    warnings = [record for record in caplog.records if "broken.json" in record.getMessage()]
    assert len(warnings) == 1


def test_svc_search_twins_a_changed_map_is_read_again(tmp_path: Path) -> None:
    path = write_map(tmp_path)
    source = TwinSource(tmp_path)
    first = source.get()
    assert source.get() is first
    other = ("toy", "house-rules", "AR 2")
    write_map(tmp_path, b=other)
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))
    assert source.get().of(GARDEN) == frozenset({other})
    path.unlink()
    assert source.get() == TwinIndex()
