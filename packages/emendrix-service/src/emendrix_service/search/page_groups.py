"""Rows of one page gathered under a higher-ranked row: the same unit's changes, and twins.

Presentation only: the engine's ranking, `matches` and the pager's span are untouched, and
nothing is gathered across pages. A row gathered under another becomes one line under it,
linking its own page.
"""

from __future__ import annotations

from collections.abc import Sequence

from emendrix_service.search.page_rows import Row, TwinLine
from emendrix_service.search.twins import TwinIndex, UnitKey

__all__ = ["group_twins", "group_units"]


def _pairable(row: Row) -> UnitKey | None:
    """The unit a row stands for: a provision on its unit's own node, or a change's unit."""
    if row.kind == "provision" and not row.whole_unit:
        return None
    if not row.unit:
        return None
    return (row.unit_key[0], row.unit_key[1], row.unit)


def _lowered(text: str) -> str:
    return text[:1].lower() + text[1:]


def group_units(rows: Sequence[Row]) -> tuple[Row, ...]:
    """`rows` with each later change to a unit already listed moved under that unit's first row.

    Only change rows are gathered, and only those that name their unit; the line under the first
    row carries the later change's label, its page and its facts.
    """
    kept: list[Row] = []
    listed: dict[UnitKey, int] = {}
    for row in rows:
        unit = (row.unit_key[0], row.unit_key[1], row.unit)
        if row.kind != "change" or not row.unit:
            kept.append(row)
            continue
        host = listed.get(unit)
        if host is None:
            listed[unit] = len(kept)
            kept.append(row)
            continue
        facts = _lowered(" · ".join(row.facts))
        line = TwinLine(label=row.label, caption=row.caption, page_url=row.page_url, facts=facts)
        kept[host] = kept[host].model_copy(update={"also": (*kept[host].also, line)})
    return tuple(kept)


def group_twins(rows: Sequence[Row], index: TwinIndex) -> tuple[Row, ...]:
    """`rows` with each twin of an earlier row moved under that row, the rest in rank order.

    The maps pair units, by `(corpus, act, unit)`, so a provision row is compared only when it
    is on its unit's own node, and a change row by the unit it changed: its line then says the
    two changed units are textually similar, never that the two changes are. A change joins only
    a change and a provision only a provision, and a row joins the highest-ranked row it is a
    twin of that is itself listed, so no line names a pair the maps do not hold. A row that
    already gathers its unit's other changes stays a row, so those lines are never lost.
    """
    kept: list[Row] = []
    listed: dict[tuple[str, str, str, str], int] = {}
    for row in rows:
        unit = _pairable(row)
        host = None
        if unit is not None and not row.also:
            hosts = [
                listed[(row.kind, *twin)] for twin in index.of(unit) if (row.kind, *twin) in listed
            ]
            host = min(hosts) if hosts else None
        if host is None:
            if unit is not None:
                listed.setdefault((row.kind, *unit), len(kept))
            kept.append(row)
            continue
        facts = " · ".join(row.facts) if row.kind == "change" else ""
        line = TwinLine(label=row.label, caption=row.caption, page_url=row.page_url, facts=facts)
        kept[host] = kept[host].model_copy(update={"twins": (*kept[host].twins, line)})
    return tuple(kept)
