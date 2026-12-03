"""Search labels: a lone alinea before a point is left out, read from the result's own version.

The seeds are two indexed units, written straight into `units` and `trees`. `AR 2` holds one
alinea with a point under it, the shape where the act prints no alinea; `AR 43 PA 1` holds points
under two alineas, the shape where it prints both. A unit with no indexed tree keeps every level.
"""

from __future__ import annotations

from typing import Final

import pytest

from emendrix_service.db import Db
from emendrix_service.db.tables import Tree, Unit
from emendrix_service.search.query_labels import label_of, labels_for
from emendrix_service.search.query_rows import UnitVersionKey

pytestmark = pytest.mark.anyio

LONE: Final[UnitVersionKey] = ("eu", "32017R0745", "02017R0745-20260110", "AR 2")
LONE_NODES: Final = (
    ("AR 2", None),
    ("AR 2 ALN 1", "AR 2"),
    ("AR 2 ALN 1 PO 42", "AR 2 ALN 1"),
)

TWO: Final[UnitVersionKey] = ("eu", "32024R1689", "02024R1689-20260727", "AR 43")
TWO_NODES: Final = (
    ("AR 43", None),
    ("AR 43 PA 1", "AR 43"),
    ("AR 43 PA 1 ALN 1", "AR 43 PA 1"),
    ("AR 43 PA 1 ALN 1 PTA (a)", "AR 43 PA 1 ALN 1"),
    ("AR 43 PA 1 ALN 2", "AR 43 PA 1"),
    ("AR 43 PA 1 ALN 2 PTA (a)", "AR 43 PA 1 ALN 2"),
)

UNINDEXED: Final[UnitVersionKey] = ("eu", "32017R0745", "02017R0745-20230320", "AR 2")


async def seed_trees(db: Db) -> None:
    """Index `LONE` and `TWO`, each under a tree of its own."""
    async with db.transaction() as tx:
        for key, nodes in ((LONE, LONE_NODES), (TWO, TWO_NODES)):
            corpus, act_key, version, unit = key
            tree_key = f"{act_key}-{unit}"
            tx.add(
                Unit(
                    corpus=corpus,
                    act_key=act_key,
                    version=version,
                    unit=unit,
                    heading=None,
                    tree_key=tree_key,
                )
            )
            for location, parent in nodes:
                tx.add(
                    Tree(
                        tree_key=tree_key,
                        location=location,
                        parent=parent,
                        depth=len(location.split()) // 2 - 1,
                        heading=None,
                        digest="0" * 64,
                        verbatim_key="0" * 64,
                        document=parent is None,
                    )
                )


async def test_svc_labels_leave_out_a_lone_alinea_and_keep_two(db: Db) -> None:
    await seed_trees(db)
    async with db.transaction() as tx:
        sets = await labels_for(tx, [LONE, TWO, UNINDEXED])
    assert sets == {LONE: frozenset(), TWO: frozenset({"AR 43 PA 1"})}
    assert label_of("AR 2 ALN 1 PO 42", LONE, sets) == "Art. 2(42)"
    assert label_of("AR 43 PA 1 ALN 1 PTA (a)", TWO, sets) == "Art. 43(1)(1)(a)"
    assert label_of("AR 43 PA 1 ALN 2 PTA (a)", TWO, sets) == "Art. 43(1)(2)(a)"


async def test_svc_labels_of_a_unit_with_no_indexed_tree_keep_every_level(db: Db) -> None:
    await seed_trees(db)
    async with db.transaction() as tx:
        sets = await labels_for(tx, [UNINDEXED])
        nothing = await labels_for(tx, [])
    assert sets == {} and nothing == {}
    assert label_of("AR 2 ALN 1 PO 42", UNINDEXED, sets) == "Art. 2(1)(42)"
