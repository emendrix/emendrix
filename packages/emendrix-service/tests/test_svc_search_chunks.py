"""Which nodes are documents, and the key a unit's tree is stored under."""

from __future__ import annotations

from emendrix_service.search.chunks import (
    BUDGET_CHARS,
    documents,
    subtrees,
    tree_key,
    truncated,
)
from tests.search_store import node

SHORT = "A rule that fits."
SPACED = "word" + " " * 12
"""Sixteen characters as stored, five once whitespace collapses."""


def test_svc_search_a_unit_within_the_budget_is_one_document() -> None:
    unit = node("AR 1", None, "Heading", SHORT)
    child = node("AR 1 PA 1", "AR 1", None, SHORT)
    assert documents((unit, child)) == frozenset({"AR 1"})


def test_svc_search_the_budget_is_inclusive() -> None:
    exactly = node("AR 1", None, None, "y" * BUDGET_CHARS)
    over = node("AR 2", None, None, "y" * (BUDGET_CHARS + 1))
    assert documents((exactly,)) == frozenset({"AR 1"})
    assert truncated((exactly,), documents((exactly,))) == frozenset()
    assert truncated((over,), documents((over,))) == frozenset({"AR 2"})


def test_svc_search_a_unit_over_the_budget_gives_way_to_its_children() -> None:
    first = node("AN I PT 1", "AN I", None, "a" * 5_000)
    second = node("AN I PT 2", "AN I", None, "b" * 5_000)
    unit = node("AN I", None, "Annex", first.text + "\n" + second.text)
    chosen = documents((unit, first, second))
    assert chosen == frozenset({"AN I PT 1", "AN I PT 2"})
    assert truncated((unit, first, second), chosen) == frozenset()


def test_svc_search_the_rule_recurses_and_an_over_budget_leaf_is_counted() -> None:
    leaf = node("AN I PT 1 PO 1", "AN I PT 1", None, "c" * 8_000)
    small = node("AN I PT 1 PO 2", "AN I PT 1", None, SHORT)
    part = node("AN I PT 1", "AN I", None, leaf.text + "\n" + small.text)
    other = node("AN I PT 2", "AN I", None, SHORT)
    unit = node("AN I", None, None, part.text + "\n" + other.text)
    nodes = (unit, part, leaf, small, other)
    chosen = documents(nodes)
    assert chosen == frozenset({"AN I PT 1 PO 1", "AN I PT 1 PO 2", "AN I PT 2"})
    assert truncated(nodes, chosen) == frozenset({"AN I PT 1 PO 1"})


def test_svc_search_the_budget_reads_the_comparison_text() -> None:
    spaced = node("AR 1", None, None, SPACED * 1_000)
    assert len(spaced.text) > BUDGET_CHARS >= len(spaced.comparison_text)
    assert documents((spaced,)) == frozenset({"AR 1"})


def test_svc_search_a_version_splits_into_its_units_in_order() -> None:
    first = node("AR 1", None, None, SHORT)
    inner = node("AR 1 PA 1", "AR 1", None, SHORT)
    second = node("AR 2", None, None, SHORT)
    assert subtrees((first, inner, second)) == ((first, inner), (second,))
    assert subtrees(()) == ()


def test_svc_search_the_tree_key_is_stable_and_moves_with_location_and_text() -> None:
    key = tree_key("AR 1", SHORT)
    assert key == tree_key("AR 1", SHORT)
    assert len(key) == 64
    assert key != tree_key("AR 2", SHORT)
    assert key != tree_key("AR 1", SHORT + " ")
    assert tree_key("AR 1", "0") != tree_key("AR 10", "")
