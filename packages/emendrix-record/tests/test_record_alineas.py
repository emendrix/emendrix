"""The record's alinea sets and its reader of the published `labels/` files."""

from __future__ import annotations

from pathlib import Path

from emendrix_record.alineas import LabelFile, alinea_set, kept_for, read_label_file
from emendrix_record.reads import Unavailable


def _pairs(*locations: str) -> list[tuple[str, str | None]]:
    """Each location with its parent, the location less its last segment."""
    return [(location, " ".join(location.split(" ")[:-2]) or None) for location in locations]


def test_two_alineas_holding_points_keep_their_parent() -> None:
    pairs = _pairs(
        "AR 43 PA 1 ALN 1",
        "AR 43 PA 1 ALN 1 PTA (a)",
        "AR 43 PA 1 ALN 2",
        "AR 43 PA 1 ALN 2 PTA (a)",
    )
    assert alinea_set(pairs) == frozenset({"AR 43 PA 1"})


def test_one_alinea_holding_points_gives_an_empty_set() -> None:
    pairs = _pairs("AR 2 ALN 1", "AR 2 ALN 1 PO 1", "AR 2 ALN 1 PO 42")
    assert alinea_set(pairs) == frozenset()


def test_further_alineas_without_points_do_not_count() -> None:
    pairs = _pairs(
        "AR 2 ALN 1",
        "AR 2 ALN 1 PO 1",
        *(f"AR 2 ALN {index}" for index in range(2, 11)),
    )
    assert alinea_set(pairs) == frozenset()


def test_a_pair_that_names_nothing_or_does_not_extend_its_parent_is_skipped() -> None:
    pairs: list[tuple[str, str | None]] = [
        ("", "AR 1 ALN 1"),
        ("AR 1 ALN 1 PO 1", ""),
        ("AR 1 ALN 2 PO 1", "AR 1 ALN 1"),
        ("AR 1 ALN 1 PO 2", "AR 1 ALN 1"),
        ("ALN 2 PO 1", "ALN 2"),
        ("ALN 3 PO 1", "ALN 3"),
    ]
    assert alinea_set(pairs) == frozenset()


GOOD = (
    '{"corpus": "eu", "key": "32024R1689", "schema": "1.0", '
    '"versions": {"02024R1689-20260727": ["AR 43 PA 1"], "02024R1689-20240712": []}}'
)


def test_a_good_file_answers_each_version_it_lists(tmp_path: Path) -> None:
    path = tmp_path / "eu-32024R1689.json"
    path.write_text(GOOD, encoding="utf-8")
    read = read_label_file(path)
    assert isinstance(read, LabelFile)
    assert read.label_schema == "1.0"
    assert kept_for(read, "02024R1689-20260727") == frozenset({"AR 43 PA 1"})
    assert kept_for(read, "02024R1689-20240712") == frozenset()
    assert kept_for(read, "02024R1689-20990101") is None


def test_a_missing_file_is_unavailable_and_unknown(tmp_path: Path) -> None:
    read = read_label_file(tmp_path / "eu-32024R1689.json")
    assert isinstance(read, Unavailable)
    assert "eu-32024R1689.json" in read.reason
    assert kept_for(read, "02024R1689-20260727") is None


def test_a_malformed_file_is_unavailable_and_unknown(tmp_path: Path) -> None:
    path = tmp_path / "eu-32024R1689.json"
    path.write_text('{"corpus": "eu", "versions": 3}', encoding="utf-8")
    read = read_label_file(path)
    assert isinstance(read, Unavailable)
    assert "unreadable" in read.reason
    assert kept_for(read, "02024R1689-20260727") is None
