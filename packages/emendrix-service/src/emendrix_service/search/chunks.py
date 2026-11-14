"""Which nodes of a stored unit are documents, and the key a unit's tree is stored under.

A document is what the semantic half embeds and ranks: one text short enough for the embedder
to read whole. A top-level unit is a document when its comparison text fits `BUDGET_CHARS`;
otherwise each of its children is tried under the same rule, and so on down. A node over the
budget with no child is a document anyway: the embedder reads its opening and drops the rest,
and the node is counted as truncated. Nothing here reads a file or the database.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from typing import Final

from emendrix_record.texts import ShelfNode

__all__ = [
    "BUDGET_CHARS",
    "documents",
    "sha256_hex",
    "subtrees",
    "tree_key",
    "truncated",
]

BUDGET_CHARS: Final = 7_200
"""About 1,800 tokens at four characters a token, leaving room for the prompt inside the
embedder's 2,048."""


def sha256_hex(text: str) -> str:
    """The hex sha256 of `text` in UTF-8."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def tree_key(location: str, verbatim: str) -> str:
    """The key a unit's tree is stored under: its location, a NUL, and its verbatim text.

    A unit unchanged between versions keeps its key and is stored once; a renumbered unit is
    stored again under its new location.
    """
    return sha256_hex(f"{location}\0{verbatim}")


def subtrees(nodes: Sequence[ShelfNode]) -> tuple[tuple[ShelfNode, ...], ...]:
    """Each top-level unit with every node below it, in file order.

    The store writes nodes in pre-order, so a unit's subtree runs from the unit to the next node
    that has no parent.
    """
    found: list[list[ShelfNode]] = []
    for node in nodes:
        if node.parent is None or not found:
            found.append([node])
        else:
            found[-1].append(node)
    return tuple(tuple(subtree) for subtree in found)


def documents(nodes: Sequence[ShelfNode]) -> frozenset[str]:
    """The locations of the documents in one unit's subtree, the unit first in `nodes`."""
    if not nodes:
        return frozenset()
    children: dict[str, list[ShelfNode]] = {}
    for node in nodes[1:]:
        if node.parent is not None:
            children.setdefault(node.parent, []).append(node)
    chosen: set[str] = set()
    pending = [nodes[0]]
    while pending:
        node = pending.pop()
        below = children.get(node.location, [])
        if len(node.comparison_text) <= BUDGET_CHARS or not below:
            chosen.add(node.location)
        else:
            pending.extend(below)
    return frozenset(chosen)


def truncated(nodes: Sequence[ShelfNode], chosen: frozenset[str]) -> frozenset[str]:
    """The documents among `chosen` the embedder will read only the opening of."""
    return frozenset(
        node.location
        for node in nodes
        if node.location in chosen and len(node.comparison_text) > BUDGET_CHARS
    )
