"""The change documents: ranked, named exactly, and what a change result shows.

A change result shows the changed provision's own words, read from the comparison texts the
provision search reads; the change document, which holds the explanation, is ranked on and
never shown.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy import tuple_ as row
from sqlalchemy.orm import aliased

from emendrix_service.db.engine import Tx
from emendrix_service.db.search_read import (
    OPENING,
    POOL,
    Model,
    Query,
    Vector,
    _nearest,
    _of_act,
    _rows,
    _same,
    _tsquery,
)
from emendrix_service.db.tables_content import Act, Change, Event
from emendrix_service.db.tables_search import (
    Anchor,
    ChangeDoc,
    Page,
    SearchText,
    Tree,
    Unit,
    Version,
)
from emendrix_service.search import query_rows as m

__all__ = [
    "NodeAt",
    "change_details",
    "change_texts",
    "exact_changes",
    "keyword_changes",
    "semantic_changes",
]

NodeAt = tuple[str, str, str, str, str]
"""One node of one stored version: corpus, act key, unit, version, location."""


def _change_docs(act: m.ActFilter | None, since: date | None, sector: str | None = None) -> Query:
    columns = (getattr(ChangeDoc, name) for name in m.ChangeDocHit.model_fields)
    statement = select(*columns).where(ChangeDoc.doc != "")
    statement = _of_act(statement, ChangeDoc, act, sector)
    return statement if since is None else statement.where(ChangeDoc.in_force >= since)


async def keyword_changes(
    tx: Tx,
    query: str,
    *,
    act: m.ActFilter | None,
    since: date | None,
    sector: str | None = None,
    limit: int = POOL,
) -> tuple[m.ChangeDocHit, ...]:
    """Change documents matching `query`, best first."""
    q = _tsquery(query)
    statement = (
        _change_docs(act, since, sector)
        .where(ChangeDoc.tsv.op("@@")(q))
        .order_by(func.ts_rank_cd(ChangeDoc.tsv, q).desc(), ChangeDoc.corpus, ChangeDoc.act_key)
        .order_by(ChangeDoc.location, ChangeDoc.event_key, ChangeDoc.occurrence)
        .limit(limit)
    )
    return await _rows(tx, m.ChangeDocHit, statement)


async def semantic_changes(
    tx: Tx,
    vector: Vector,
    embedded: Model,
    *,
    act: m.ActFilter | None,
    since: date | None,
    sector: str | None = None,
) -> tuple[m.ChangeDocHit, ...]:
    """Change documents nearest `vector`, among vectors of one `(model, revision)`."""
    docs = _change_docs(act, since, sector).cte("docs")
    return await _nearest(tx, m.ChangeDocHit, docs, vector, embedded)


async def exact_changes(
    tx: Tx, units: Sequence[m.UnitKey], keys: Sequence[m.ChangeKey], *, since: date | None
) -> tuple[m.ChangeDocHit, ...]:
    """The changes at each `(corpus, act_key, unit)` and those `keys` name, newest first."""
    at_unit = row(ChangeDoc.corpus, ChangeDoc.act_key, ChangeDoc.unit).in_(list(units))
    named = row(ChangeDoc.event_key, ChangeDoc.location, ChangeDoc.occurrence).in_(list(keys))
    statement = (
        _change_docs(None, since)
        .where(or_(at_unit, named))
        .order_by(ChangeDoc.in_force.desc().nulls_last(), ChangeDoc.event_key.desc())
    )
    return await _rows(tx, m.ChangeDocHit, statement) if units or keys else ()


async def change_details(tx: Tx, hits: Sequence[m.ChangeDocHit]) -> tuple[m.ChangeDetail, ...]:
    """What each change result shows."""
    act_page = aliased(Page)
    key = row(ChangeDoc.event_key, ChangeDoc.location, ChangeDoc.occurrence)
    statement = (
        select(ChangeDoc.event_key, ChangeDoc.location, ChangeDoc.occurrence, ChangeDoc.version)
        .add_columns(ChangeDoc.in_force, Change.disputed, Change.change_type, Change.sentences)
        .add_columns(func.left(ChangeDoc.doc, OPENING).label("opening"), Change.anchor)
        .add_columns(Event.url.label("event_url"), Act.label.label("act_label"), Change.heading)
        .add_columns(act_page.url.label("act_page"), Version.document_url, Anchor.fragment)
        .add_columns(Event.from_version, Change.unit, Change.changed_within)
        .join(Change, row(Change.event_key, Change.location, Change.occurrence) == key)
        .join(Event, Event.event_key == ChangeDoc.event_key)
        .outerjoin(Act, _same(Act, ChangeDoc))
        .outerjoin(act_page, _same(act_page, ChangeDoc, act_page.location == ""))
        .outerjoin(Version, _same(Version, ChangeDoc, Version.version == ChangeDoc.version))
        .outerjoin(Anchor, _same(Anchor, ChangeDoc, Anchor.unit == ChangeDoc.unit))
        .where(key.in_([(hit.event_key, hit.location, hit.occurrence) for hit in hits]))
    )
    return await _rows(tx, m.ChangeDetail, statement) if hits else ()


async def change_texts(tx: Tx, wanted: Sequence[NodeAt]) -> dict[NodeAt, str]:
    """The opening of each stored node's comparison text; a node not stored is absent."""
    at = (Unit.corpus, Unit.act_key, Unit.unit, Unit.version, Tree.location)
    statement = (
        select(*at, func.left(SearchText.comparison_text, OPENING).label("opening"))
        .join(Tree, Tree.tree_key == Unit.tree_key)
        .join(SearchText, SearchText.digest == Tree.digest)
        .where(row(*at).in_(list(wanted)))
    )
    found = await tx.execute(statement) if wanted else ()
    return {(r.corpus, r.act_key, r.unit, r.version, r.location): r.opening for r in found}
