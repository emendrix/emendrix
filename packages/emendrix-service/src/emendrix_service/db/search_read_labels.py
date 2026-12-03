"""The nodes of each result's unit, as its own version stores them, for the label rule to read.

A unit's tree is shared by every version whose unit text is the same, so its nodes are exactly
that unit's in each of those versions. One batched read serves a whole page of results.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy import tuple_ as row

from emendrix_service.db.engine import Tx
from emendrix_service.db.tables_search import Tree, Unit
from emendrix_service.search.query_rows import UnitVersionKey

__all__ = ["unit_nodes"]


async def unit_nodes(
    tx: Tx, units: Sequence[UnitVersionKey]
) -> dict[UnitVersionKey, tuple[tuple[str, str | None], ...]]:
    """Each unit's `(location, parent)` pairs, the unit itself included, in location order.

    A unit with no indexed tree for that version is absent.
    """
    if not units:
        return {}
    statement = (
        select(Unit.corpus, Unit.act_key, Unit.version, Unit.unit, Tree.location, Tree.parent)
        .join(Tree, Tree.tree_key == Unit.tree_key)
        .where(row(Unit.corpus, Unit.act_key, Unit.version, Unit.unit).in_(list(set(units))))
        .order_by(Unit.corpus, Unit.act_key, Unit.version, Unit.unit, Tree.location)
    )
    found: defaultdict[UnitVersionKey, list[tuple[str, str | None]]] = defaultdict(list)
    for corpus, act_key, version, unit, location, parent in await tx.execute(statement):
        found[(corpus, act_key, version, unit)].append((location, parent))
    return {unit: tuple(pairs) for unit, pairs in found.items()}
