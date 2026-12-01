"""What the search page's example searches read off the record beyond its acts and units."""

from __future__ import annotations

from sqlalchemy import select

from emendrix_service.db.engine import Tx
from emendrix_service.db.tables_content import TableHit

__all__ = ["first_identifier"]


async def first_identifier(tx: Tx, scheme: str = "cas") -> str | None:
    """The smallest `scheme:` identifier a recorded table row carries, `cas:50-00-0`, else None.

    Identifier order is text order, so the example is stable for a given record.
    """
    found: str | None = await tx.scalar(
        select(TableHit.identifier)
        .where(TableHit.identifier.like(f"{scheme}:%"))
        .order_by(TableHit.identifier)
        .limit(1)
    )
    return found
