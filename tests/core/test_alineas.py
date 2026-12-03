"""The alinea set: parents where an act holds points under more than one alinea."""

from __future__ import annotations

from emendrix.core import (
    POINT_CODES,
    LocationCode,
    ProvisionNode,
    ProvisionTree,
    VersionId,
    alinea_set,
)
from emendrix.eu.identifiers import Celex, act_id
from emendrix.session import adapter_for
from eu_pins import AI_ACT, AI_ACT_V2, FIXTURE_DIR, OBSERVED_ON


def _pairs(*locations: str) -> list[tuple[str, str | None]]:
    """Each location with its parent, the location less its last segment, as a store holds it."""
    found: list[tuple[str, str | None]] = []
    for location in locations:
        tokens = location.split(" ")
        found.append((location, " ".join(tokens[:-2]) or None))
    return found


def test_the_point_codes_are_the_four_point_levels() -> None:
    assert {LocationCode.PO, LocationCode.PTA, LocationCode.PTI, LocationCode.TIRE} == POINT_CODES


def test_two_alineas_holding_points_keep_their_parent() -> None:
    pairs = _pairs(
        "AR 43 PA 1 ALN 1",
        "AR 43 PA 1 ALN 1 PTA (a)",
        "AR 43 PA 1 ALN 1 PTA (b)",
        "AR 43 PA 1 ALN 2",
        "AR 43 PA 1 ALN 2 PTA (a)",
        "AR 43 PA 1 ALN 2 PTA (b)",
    )
    assert alinea_set(pairs) == frozenset({"AR 43 PA 1"})


def test_one_alinea_holding_points_gives_an_empty_set() -> None:
    pairs = _pairs("AR 2 ALN 1", "AR 2 ALN 1 PO 1", "AR 2 ALN 1 PO 42")
    assert alinea_set(pairs) == frozenset()


def test_further_alineas_without_points_do_not_count() -> None:
    pairs = _pairs(
        "AR 2 ALN 1",
        "AR 2 ALN 1 PO 1",
        "AR 2 ALN 1 PO 2",
        *(f"AR 2 ALN {index}" for index in range(2, 11)),
    )
    assert alinea_set(pairs) == frozenset()


def test_a_point_under_something_other_than_an_alinea_does_not_count() -> None:
    pairs = _pairs("AR 5 PA 1", "AR 5 PA 1 PTA (a)", "AR 5 PA 2", "AR 5 PA 2 PTA (a)")
    assert alinea_set(pairs) == frozenset()


def test_a_pair_that_does_not_parse_or_does_not_extend_its_parent_is_skipped() -> None:
    pairs: list[tuple[str, str | None]] = [
        ("", "AR 1 ALN 1"),
        ("AR 1 ALN 1 PO 1", ""),
        ("AR 1 ALN 2 PO 1", "AR 1 ALN 1"),
        ("AR 1 ALN 1 PO 2", "AR 1 ALN 1"),
        ("ALN 2 PO 1", "ALN 2"),
        ("ALN 3 PO 1", "ALN 3"),
    ]
    assert alinea_set(pairs) == frozenset()


def test_the_ai_act_keeps_exactly_the_one_parent_measured() -> None:
    """Measured 2026-12-03 over the pinned consolidation: 87 parents hold points under an
    alinea, and only `AR 43 PA 1` holds them under two, `(a)` and `(b)` under each."""
    with adapter_for(FIXTURE_DIR, OBSERVED_ON) as adapter:
        tree = adapter.fetch_version(act_id(Celex.parse(AI_ACT)), VersionId(AI_ACT_V2))
    assert isinstance(tree, ProvisionTree)
    pairs: list[tuple[str, str | None]] = []
    stack: list[tuple[ProvisionNode, str | None]] = [(root, None) for root in tree.roots]
    while stack:
        node, parent = stack.pop()
        pairs.append((node.location.canonical, parent))
        stack.extend((child, node.location.canonical) for child in node.children)
    assert alinea_set(pairs) == frozenset({"AR 43 PA 1"})
