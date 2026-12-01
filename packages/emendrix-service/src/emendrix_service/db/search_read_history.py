"""When a provision changed: the dates of the stored versions its recorded changes produced.

A recorded change belongs to an event, and the event names the version it produced; the version's
date is the one the text store holds. One batched read serves a whole page of results.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from datetime import date

from sqlalchemy import select
from sqlalchemy import tuple_ as row

from emendrix_service.db.engine import Tx
from emendrix_service.db.tables_content import Change, Event
from emendrix_service.db.tables_search import Version
from emendrix_service.search.query_rows import UnitKey

__all__ = ["change_dates"]


async def change_dates(tx: Tx, units: Sequence[UnitKey]) -> dict[UnitKey, tuple[date, ...]]:
    """Each unit's change dates: the dates of the stored versions its recorded changes produced.

    Ascending and distinct per unit. A version with no stored date is left out, and a unit with
    no dated change is absent, so a unit may list fewer dates than it has recorded changes.
    """
    if not units:
        return {}
    statement = (
        select(Event.corpus, Event.act_key, Change.unit, Version.version_date)
        .distinct()
        .select_from(Change)
        .join(Event, Event.event_key == Change.event_key)
        .join(
            Version,
            row(Version.corpus, Version.act_key, Version.version)
            == row(Event.corpus, Event.act_key, Event.to_version),
        )
        .where(row(Event.corpus, Event.act_key, Change.unit).in_(list(units)))
        .where(Version.version_date.is_not(None))
        .order_by(Event.corpus, Event.act_key, Change.unit, Version.version_date)
    )
    found: defaultdict[UnitKey, list[date]] = defaultdict(list)
    for corpus, act_key, unit, day in await tx.execute(statement):
        if day is not None:
            found[(corpus, act_key, unit)].append(day)
    return {unit: tuple(days) for unit, days in found.items()}
