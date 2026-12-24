"""Whether a version's source marks a unit as deleted, and which older version holds its text."""

from __future__ import annotations

from sqlalchemy import and_, select

from emendrix_service.db.engine import Tx
from emendrix_service.db.tables_search import Unit, Version
from emendrix_service.search.query_rows import DeletedAnswer, UnitKey

__all__ = ["deleted_unit"]


async def deleted_unit(tx: Tx, unit_key: UnitKey, version: str) -> DeletedAnswer | None:
    """What `version` says of a unit it lists as deleted; `None` when it lists no such unit, or
    when its stored file predates the list."""
    corpus, act_key, unit = unit_key
    of_act = and_(Version.corpus == corpus, Version.act_key == act_key)
    asked = (
        await tx.execute(
            select(Version.deleted, Version.version_date).where(of_act, Version.version == version)
        )
    ).first()
    listed = [] if asked is None or asked.deleted is None else asked.deleted
    gone = next((each for each in listed if each["location"] == unit), None)
    if asked is None or gone is None:
        return None
    last: str | None = None
    if asked.version_date is not None:
        holds = and_(
            Unit.corpus == Version.corpus,
            Unit.act_key == Version.act_key,
            Unit.version == Version.version,
            Unit.unit == unit,
        )
        last = await tx.scalar(
            select(Version.version)
            .join(Unit, holds)
            .where(of_act, Version.version_date < asked.version_date)
            .order_by(Version.version_date.desc(), Version.version.desc())
            .limit(1)
        )
    return DeletedAnswer(
        unit=unit,
        deleted_by=gone["deleted_by"],
        version=version,
        dated=asked.version_date is not None,
        last_version=last,
    )
