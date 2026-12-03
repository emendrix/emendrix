"""A result's label as the site writes it, leaving out an alinea the act does not print.

An act prints the alinea that holds a list of points only when another alinea of the same parent
holds points too. Whether one does is read from the result's own version: the alinea set of its
unit's indexed tree (`emendrix_record.alineas.alinea_set`). The rule needs only the unit's own
nodes, because an alinea and its siblings always lie in the same top-level unit. A unit with no
indexed tree for that version has no known set, and its label prints every level, as before.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from emendrix_record.alineas import alinea_set
from emendrix_record.locations import site_label
from emendrix_service.db import Tx
from emendrix_service.db.search_read_labels import unit_nodes
from emendrix_service.search.query_rows import UnitVersionKey

__all__ = ["AlineaSets", "label_of", "labels_for"]

AlineaSets = Mapping[UnitVersionKey, frozenset[str]]
"""Each known unit's alinea set, by corpus, act key, version and unit."""


async def labels_for(
    tx: Tx, keys: Sequence[UnitVersionKey]
) -> dict[UnitVersionKey, frozenset[str]]:
    """The alinea set of each unit that has an indexed tree, read in one query for the page."""
    return {key: alinea_set(pairs) for key, pairs in (await unit_nodes(tx, keys)).items()}


def label_of(location: str, key: UnitVersionKey, sets: AlineaSets) -> str:
    """`location`'s label under its unit's alinea set; every level when the set is unknown."""
    return site_label(location, sets.get(key))
