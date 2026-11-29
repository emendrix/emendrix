"""The `search` schema's provision reads: both ranking halves, what a query resolves by, a result.

The keyword half reads `websearch_to_tsquery`, which accepts any input, so no query is an error;
the semantic half passes the vector as a parameter. A version filter selects one version per
act: the `current` one, or the one in force on a date (the greatest `version_date` on or before
it). Every function returns frozen rows, never ORM objects. The change documents are read in
`search_read_changes`, with the helpers here.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Any, Final

from pydantic import BaseModel
from sqlalchemy import CTE, ColumnElement, Select, and_, func, literal_column, or_, select, text
from sqlalchemy import tuple_ as row
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import aliased

from emendrix_service.db.engine import Tx
from emendrix_service.db.tables_content import Act, Change, Event, Provision, TableHit
from emendrix_service.db.tables_search import (
    Anchor,
    Embedding,
    Page,
    SearchText,
    Tree,
    Unit,
    Verbatim,
    Version,
)
from emendrix_service.search import query_rows as m
from emendrix_service.search.query_rows import MARK_START, MARK_STOP, ActFilter

__all__ = [
    "POOL",
    "act_names",
    "act_versions",
    "acts_in",
    "headlines",
    "identifier_hits",
    "keyword_provisions",
    "node_text",
    "nodes_at",
    "provision_details",
    "semantic_provisions",
]

POOL: Final = 50
"""How many documents each ranking half returns."""

OPENING: Final = 2000
"""Characters of a text read back for an excerpt: far more than one cut sentence needs."""

_FRAGMENT: Final = "MaxWords=35, MinWords=12, ShortWord=2"
HEADLINE: Final = f'{_FRAGMENT}, StartSel="", StopSel=""'
"""`ts_headline` options: a fragment of about a sentence, unmarked (`HighlightAll` is off)."""
MARKED: Final = f'{_FRAGMENT}, StartSel="{MARK_START}", StopSel="{MARK_STOP}"'
"""The same fragment with each matched word between the two sentinels."""

_ENGLISH: ColumnElement[Any] = literal_column("'english'::regconfig")
Query = Select[*tuple[Any, ...]]

Vector = Sequence[float]
Model = tuple[str, str]
"""The model and the revision a vector was made by."""


async def _rows[M: BaseModel](tx: Tx, model: type[M], statement: Query) -> tuple[M, ...]:
    return tuple(model.model_validate(found._mapping) for found in await tx.execute(statement))


def _tsquery(query: str) -> ColumnElement[Any]:
    return func.websearch_to_tsquery(_ENGLISH, query)


def _same(table: Any, other: Any, *more: ColumnElement[bool]) -> ColumnElement[bool]:
    return and_(table.corpus == other.corpus, table.act_key == other.act_key, *more)


def _of_act(
    statement: Query, table: Any, act: ActFilter | None, sector: str | None = None
) -> Query:
    if sector is not None:
        in_sector = select(Act.corpus, Act.act_key).where(Act.domain == sector)
        statement = statement.where(row(table.corpus, table.act_key).in_(in_sector))
    if act is None:
        return statement
    corpus, key = act
    statement = statement.where(table.act_key == key)
    return statement if corpus is None else statement.where(table.corpus == corpus)


def _nodes(act: ActFilter | None, in_force_on: date | None, sector: str | None = None) -> Query:
    """Every node of the version of each act the filters select."""
    every = select(Version.corpus, Version.act_key, Version.version)
    chosen = _of_act(every, Version, act, sector)
    if in_force_on is None:
        chosen = chosen.where(Version.current)
    else:
        chosen = (
            chosen.where(Version.version_date <= in_force_on)
            .ext(distinct_on(Version.corpus, Version.act_key))
            .order_by(Version.corpus, Version.act_key, Version.version_date.desc())
            .order_by(Version.version.desc())
        )
    versions = chosen.subquery()
    return (
        select(Unit.corpus, Unit.act_key, Unit.version, Unit.unit, Tree.location, Tree.digest)
        .join(versions, _same(versions.c, Unit, versions.c.version == Unit.version))
        .join(Tree, Tree.tree_key == Unit.tree_key)
    )


async def _nearest[M: BaseModel](
    tx: Tx, model: type[M], docs: CTE, vector: Vector, embedded: Model
) -> tuple[M, ...]:
    """The rows of `docs` whose digest is nearest `vector`, among one model's vectors."""
    # A filtered HNSW scan stops after `ef_search` candidates; this lets it go on until `LIMIT`
    # rows pass the filter, still in distance order.
    await tx.execute(text("SET LOCAL hnsw.iterative_scan = strict_order"))
    distance = Embedding.vector.cosine_distance(list(vector))
    near = (
        select(Embedding.digest, distance.label("distance"))
        .where(row(Embedding.model, Embedding.revision) == row(*embedded))
        .where(Embedding.digest.in_(select(docs.c.digest)))
        .order_by(distance)
        .limit(POOL)
        .cte("near")
    )
    ranked = (
        select(docs)
        .join(near, near.c.digest == docs.c.digest)
        .order_by(near.c.distance, docs.c.corpus, docs.c.act_key, docs.c.location)
        .limit(POOL)
    )
    return await _rows(tx, model, ranked)


async def keyword_provisions(
    tx: Tx,
    query: str,
    *,
    act: ActFilter | None,
    in_force_on: date | None,
    sector: str | None = None,
    limit: int = POOL,
    heading_weight: float = 2.0,
) -> tuple[m.DocHit, ...]:
    """Documents whose text, or heading when `heading_weight` is not 0, matches `query`."""
    q = _tsquery(query)
    score: ColumnElement[Any] = func.ts_rank_cd(SearchText.tsv, q)
    matched: ColumnElement[bool] = SearchText.tsv.op("@@")(q)
    if heading_weight:
        score = score + heading_weight * func.ts_rank_cd(Tree.heading_tsv, q)
        matched = or_(matched, Tree.heading_tsv.op("@@")(q))
    statement = (
        _nodes(act, in_force_on, sector)
        .join(SearchText, SearchText.digest == Tree.digest)
        .where(Tree.document, matched)
        .order_by(score.desc(), Unit.corpus, Unit.act_key, Tree.location)
        .limit(limit)
    )
    return await _rows(tx, m.DocHit, statement)


async def semantic_provisions(
    tx: Tx,
    vector: Vector,
    embedded: Model,
    *,
    act: ActFilter | None,
    in_force_on: date | None,
    sector: str | None = None,
) -> tuple[m.DocHit, ...]:
    """Documents nearest `vector` by cosine distance, among vectors of one `(model, revision)`."""
    docs = _nodes(act, in_force_on, sector).where(Tree.document).cte("docs")
    return await _nearest(tx, m.DocHit, docs, vector, embedded)


async def nodes_at(
    tx: Tx, targets: Sequence[tuple[str, str, str, str]], *, in_force_on: date | None
) -> tuple[m.DocHit, ...]:
    """The node at each `(corpus, act_key, unit, location)` in the version the filter selects."""
    wanted = row(Unit.corpus, Unit.act_key, Unit.unit, Tree.location).in_(list(targets))
    return await _rows(tx, m.DocHit, _nodes(None, in_force_on).where(wanted)) if targets else ()


async def provision_details(tx: Tx, hits: Sequence[m.DocHit]) -> tuple[m.NodeDetail, ...]:
    """What each result shows."""
    unit_page, act_page = aliased(Page), aliased(Page)
    key = row(Unit.corpus, Unit.act_key, Tree.location, Unit.version)
    disputed = (
        select(Change.event_key)
        .join(Event, Event.event_key == Change.event_key)
        .where(_same(Event, Unit, Change.unit == Unit.unit), Change.disputed)
        .exists()
    )
    statement = (
        select(Unit.corpus, Unit.act_key, Tree.location, Unit.version, Tree.heading)
        .add_columns(Unit.heading.label("unit_heading"), Version.version_date)
        .add_columns(func.left(SearchText.comparison_text, OPENING).label("opening"))
        .add_columns(Version.document_url, Anchor.fragment, Act.label.label("act_label"))
        .add_columns(unit_page.url.label("provision_page"), act_page.url.label("act_page"))
        .add_columns(Provision.changes, Provision.newest_version, disputed.label("disputed"))
        .join(Tree, Tree.tree_key == Unit.tree_key)
        .join(SearchText, SearchText.digest == Tree.digest)
        .join(Version, _same(Version, Unit, Version.version == Unit.version))
        .outerjoin(Anchor, _same(Anchor, Unit, Anchor.unit == Unit.unit))
        .outerjoin(unit_page, _same(unit_page, Unit, unit_page.location == Unit.unit))
        .outerjoin(act_page, _same(act_page, Unit, act_page.location == ""))
        .outerjoin(Act, _same(Act, Unit))
        .outerjoin(Provision, _same(Provision, Unit, Provision.unit == Unit.unit))
        .where(key.in_([hit.key for hit in hits]))
    )
    return await _rows(tx, m.NodeDetail, statement) if hits else ()


async def headlines(tx: Tx, query: str, digests: Sequence[str]) -> dict[str, m.Headline]:
    """The keyword excerpt of each comparison text, by digest."""
    texts = (
        select(SearchText.digest, SearchText.comparison_text.label("body"))
        .where(SearchText.digest.in_(list(digests)))
        .subquery()
    )
    # The unmarked cut is the one found in the body: the marked one holds the sentinels.
    cut = func.ts_headline(_ENGLISH, texts.c.body, _tsquery(query), HEADLINE)
    marked = func.ts_headline(_ENGLISH, texts.c.body, _tsquery(query), MARKED)
    shown = select(texts.c.digest, texts.c.body, cut.label("cut"), marked.label("marked"))
    found = shown.subquery()
    at, length = func.strpos(found.c.body, found.c.cut), func.length(found.c.cut)
    ends = and_(at > 0, at - 1 + length == func.length(found.c.body))
    statement = select(found.c.digest, found.c.cut, found.c.marked).add_columns(
        (at == 1).label("starts"), ends.label("ends")
    )
    return {
        one.digest: m.Headline(text=one.cut, starts=one.starts, ends=one.ends, marked=one.marked)
        for one in (await tx.execute(statement) if digests else ())
    }


async def act_names(tx: Tx) -> tuple[m.ActName, ...]:
    """Every loaded act with its names and its announced, unconsolidated versions."""
    statement = select(Act.corpus, Act.act_key, Act.label, Act.aliases, Act.waiting)
    return await _rows(tx, m.ActName, statement.order_by(Act.corpus, Act.act_key))


async def acts_in(tx: Tx, sector: str) -> frozenset[tuple[str, str]]:
    """The `(corpus, act_key)` of every loaded act whose domain is exactly `sector`."""
    statement = select(Act.corpus, Act.act_key).where(Act.domain == sector)
    return frozenset((found.corpus, found.act_key) for found in await tx.execute(statement))


async def identifier_hits(tx: Tx, identifier: str) -> tuple[m.IdentifierHit, ...]:
    """Every change whose table rows carry `identifier` (`cas:50-00-0`), on either side."""
    statement = (
        select(Event.corpus, Event.act_key, TableHit.unit, TableHit.event_key)
        .add_columns(TableHit.location, TableHit.occurrence)
        .join(Event, Event.event_key == TableHit.event_key)
        .where(TableHit.identifier == identifier)
        .distinct()
        .order_by(Event.corpus, Event.act_key, TableHit.unit, TableHit.event_key)
    )
    return await _rows(tx, m.IdentifierHit, statement)


async def act_versions(tx: Tx, act: ActFilter) -> tuple[m.StoredVersion, ...]:
    """Every stored version of one act, oldest dated first, undated last."""
    columns = (getattr(Version, name) for name in m.StoredVersion.model_fields)
    statement = _of_act(select(*columns), Version, act)
    order = (Version.corpus, Version.version_date.asc().nulls_last(), Version.version)
    return await _rows(tx, m.StoredVersion, statement.order_by(*order))


async def node_text(tx: Tx, unit: m.UnitKey, version: str, location: str) -> m.NodeText | None:
    """One node's verbatim text and the locations directly below it, or `None`."""
    statement = (
        select(Tree.tree_key, Tree.heading, Verbatim.text)
        .join(Unit, Unit.tree_key == Tree.tree_key)
        .join(Verbatim, Verbatim.verbatim_key == Tree.verbatim_key)
        .where(row(Unit.corpus, Unit.act_key, Unit.unit) == row(*unit))
        .where(Unit.version == version, Tree.location == location)
    )
    found = (await tx.execute(statement)).first()
    if found is None:
        return None
    below = select(Tree.location).where(Tree.tree_key == found.tree_key, Tree.parent == location)
    parts = await tx.scalars(below)
    return m.NodeText(heading=found.heading, text=found.text, parts=tuple(parts))
