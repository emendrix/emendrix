"""The query's words marked in texts already shown, with the keyword half's own parser.

`ts_headline` with `HighlightAll` returns its whole input rather than a fragment, so an excerpt
already cut comes back as itself with each word the query matches, stemmed as the keyword half
stems it, between the two sentinels.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from sqlalchemy import Text, bindparam, func, select
from sqlalchemy.dialects.postgresql import ARRAY

from emendrix_service.db.engine import Tx
from emendrix_service.db.search_read import _ENGLISH, _tsquery
from emendrix_service.search.query_rows import MARK_START, MARK_STOP

__all__ = ["ALL", "marked_texts"]

ALL: Final = f'HighlightAll=true, StartSel="{MARK_START}", StopSel="{MARK_STOP}"'
"""`ts_headline` options: the whole text, each matched word between the two sentinels."""


async def marked_texts(tx: Tx, query: str, texts: Sequence[str]) -> tuple[str, ...]:
    """Each text with every word `query` matches between the two sentinels, in input order."""
    if not texts:
        return ()
    given = bindparam("texts", list(texts), type_=ARRAY(Text))
    rows = func.unnest(given).table_valued("body", with_ordinality="at").render_derived()
    marked = func.ts_headline(_ENGLISH, rows.c.body, _tsquery(query), ALL)
    statement = select(marked.label("marked")).order_by(rows.c.at)
    return tuple(await tx.scalars(statement))
