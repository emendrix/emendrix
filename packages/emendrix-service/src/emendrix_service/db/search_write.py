"""The `search` schema's writes, and the reads the indexer decides them by.

Every write stores rows the indexer built (`search/index_rows.py`) as they are. The generated
`tsvector` columns are never named: Postgres fills them from the text beside them. Large sets go
in batches, because a statement carries at most 65,535 parameters.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import date, datetime
from typing import Final, cast

from sqlalchemy import Table, and_, delete, exists, func, select, text, union, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.sql.expression import ColumnElement, Subquery

from emendrix_service.db.base import Base
from emendrix_service.db.engine import Tx
from emendrix_service.db.tables_content import Change, Event
from emendrix_service.db.tables_search import (
    Anchor,
    ChangeDoc,
    Embedding,
    IndexRun,
    LoggedQuery,
    Page,
    SearchText,
    Tree,
    Unit,
    Verbatim,
    Version,
)
from emendrix_service.search.index_rows import (
    ChangeDocRow,
    ChangeSource,
    PendingText,
    StaleEvent,
    TreeRow,
    UnitRow,
    VersionRow,
)

__all__ = [
    "LOCK",
    "event_changes",
    "finish_run",
    "indexed_versions",
    "insert_embeddings",
    "insert_tree_texts",
    "insert_units",
    "insert_version",
    "lock_search",
    "mark_current",
    "missing_count",
    "missing_texts",
    "purge_queries",
    "redate_versions",
    "replace_anchors",
    "replace_change_docs",
    "replace_pages",
    "stale_events",
    "start_run",
    "stored_trees",
    "truncate_search",
]

LOCK: Final = 0x656D656E73726368
"""The advisory lock one index run holds while it writes the keyword tables. It differs from
the loader's, so a load and an index never wait on each other."""

BATCH: Final = 1000
"""Rows per insert: at most eleven columns each, well inside the parameter limit."""

TRUNCATED: Final[tuple[type[Base], ...]] = (Version, Unit, Tree, SearchText, Verbatim, Anchor)
TRUNCATED_TOO: Final[tuple[type[Base], ...]] = (Page, ChangeDoc, Embedding)
"""Every derived table; the query log and the run history are kept."""


def _batches[T](rows: Sequence[T]) -> Iterable[Sequence[T]]:
    for start in range(0, len(rows), BATCH):
        yield rows[start : start + BATCH]


async def lock_search(tx: Tx) -> None:
    """Wait for any other index run to commit; held until this transaction ends."""
    await tx.execute(select(func.pg_advisory_xact_lock(LOCK)))


async def truncate_search(tx: Tx) -> None:
    """Empty every derived table of the schema."""
    names = ", ".join(
        cast(Table, table.__table__).fullname for table in (*TRUNCATED, *TRUNCATED_TOO)
    )
    await tx.execute(text(f"TRUNCATE {names}"))


async def start_run(tx: Tx, now: datetime) -> int:
    """Record that a run started; the run's id."""
    run = IndexRun(started_at=now, counts={})
    tx.add(run)
    await tx.flush()
    return run.id


async def finish_run(tx: Tx, run_id: int, counts: Mapping[str, object], now: datetime) -> None:
    """Record how a run ended."""
    await tx.execute(
        update(IndexRun).where(IndexRun.id == run_id).values(finished_at=now, counts=dict(counts))
    )


async def purge_queries(tx: Tx, before: date) -> int:
    """Delete every logged query of a day before `before`; the number deleted."""
    result = await tx.execute(
        delete(LoggedQuery).where(LoggedQuery.day < before).returning(LoggedQuery.id)
    )
    return len(result.all())


async def indexed_versions(tx: Tx, corpus: str, act_key: str) -> frozenset[str]:
    """Every version of one act already indexed."""
    rows = await tx.execute(
        select(Version.version).where(Version.corpus == corpus, Version.act_key == act_key)
    )
    return frozenset(rows.scalars())


async def stored_trees(tx: Tx, keys: Iterable[str]) -> frozenset[str]:
    """The keys among `keys` whose tree is already stored."""
    wanted = sorted(set(keys))
    found: set[str] = set()
    for batch in _batches(wanted):
        rows = await tx.execute(select(Tree.tree_key).where(Tree.tree_key.in_(batch)).distinct())
        found.update(rows.scalars())
    return frozenset(found)


async def _store(tx: Tx, table: type[Base], values: Sequence[dict[str, object]]) -> int:
    """Insert `values` into `table`, keeping any row already stored; the number inserted."""
    keys = cast(Table, table.__table__).primary_key.columns
    added = 0
    for batch in _batches(values):
        statement = insert(table).values(list(batch)).on_conflict_do_nothing()
        added += len((await tx.execute(statement.returning(*keys))).all())
    return added


async def insert_tree_texts(
    tx: Tx, trees: Sequence[TreeRow], texts: Mapping[str, str], verbatim: Mapping[str, str]
) -> int:
    """Store new trees' nodes and their texts, keeping any text already stored; the number of
    comparison texts newly stored."""
    added = await _store(
        tx, SearchText, [{"digest": k, "comparison_text": v} for k, v in sorted(texts.items())]
    )
    await _store(
        tx, Verbatim, [{"verbatim_key": k, "text": v} for k, v in sorted(verbatim.items())]
    )
    await _store(tx, Tree, [row.model_dump() for row in trees])
    return added


async def insert_units(tx: Tx, rows: Sequence[UnitRow]) -> None:
    """Store the units of one version."""
    await _store(tx, Unit, [row.model_dump() for row in rows])


async def insert_version(tx: Tx, row: VersionRow) -> None:
    """Store one version, not yet current."""
    await tx.execute(
        insert(Version).values({**row.model_dump(), "current": False}).on_conflict_do_nothing()
    )


async def redate_versions(
    tx: Tx, corpus: str, act_key: str, dates: Mapping[str, tuple[date | None, str]]
) -> None:
    """Set each listed version's date and document address where they moved."""
    for version, (version_date, document_url) in sorted(dates.items()):
        await tx.execute(
            update(Version)
            .where(
                Version.corpus == corpus,
                Version.act_key == act_key,
                Version.version == version,
            )
            .values(version_date=version_date, document_url=document_url)
        )


async def mark_current(tx: Tx, corpus: str, act_key: str) -> None:
    """Make the act's version with the greatest date, ties by version, its one current one."""
    latest = (
        select(Version.version)
        .where(Version.corpus == corpus, Version.act_key == act_key)
        .order_by(Version.version_date.desc().nulls_last(), Version.version.desc())
        .limit(1)
        .scalar_subquery()
    )
    await tx.execute(
        update(Version)
        .where(Version.corpus == corpus, Version.act_key == act_key)
        .values(current=Version.version == latest)
    )


async def replace_anchors(tx: Tx, corpus: str, act_key: str, anchors: Mapping[str, str]) -> None:
    """Replace one act's unit anchors with `anchors`."""
    await tx.execute(delete(Anchor).where(Anchor.corpus == corpus, Anchor.act_key == act_key))
    rows: list[dict[str, object]] = [
        {"corpus": corpus, "act_key": act_key, "unit": unit, "fragment": fragment}
        for unit, fragment in sorted(anchors.items())
    ]
    await _store(tx, Anchor, rows)


async def replace_pages(tx: Tx, pages: Mapping[tuple[str, str, str], str]) -> int:
    """Replace every page address with `pages`, keyed by corpus, act and location."""
    await tx.execute(delete(Page))
    rows: list[dict[str, object]] = [
        {"corpus": corpus, "act_key": key, "location": location, "url": url}
        for (corpus, key, location), url in sorted(pages.items())
    ]
    return await _store(tx, Page, rows)


async def stale_events(tx: Tx, act: tuple[str, str] | None) -> tuple[StaleEvent, ...]:
    """Every event with a change lacking a document built from the event's current payload."""
    current = exists().where(
        ChangeDoc.event_key == Change.event_key,
        ChangeDoc.location == Change.location,
        ChangeDoc.occurrence == Change.occurrence,
        ChangeDoc.event_sha256 == Event.sha256,
    )
    lacking = exists().where(Change.event_key == Event.event_key, ~current)
    statement = select(
        Event.event_key, Event.corpus, Event.act_key, Event.to_version, Event.path, Event.sha256
    ).where(lacking)
    if act is not None:
        statement = statement.where(and_(Event.corpus == act[0], Event.act_key == act[1]))
    rows = await tx.execute(statement.order_by(Event.event_key))
    return tuple(StaleEvent.model_validate(row._mapping) for row in rows)


async def event_changes(tx: Tx, event_key: str) -> tuple[ChangeSource, ...]:
    """Every stored change of one event, by location and occurrence."""
    columns = (Change.location, Change.occurrence, Change.unit, Change.heading, Change.in_force)
    rows = await tx.execute(
        select(*columns, Change.sentences)
        .where(Change.event_key == event_key)
        .order_by(Change.location, Change.occurrence)
    )
    return tuple(ChangeSource.model_validate(row._mapping) for row in rows)


async def replace_change_docs(tx: Tx, event_key: str, rows: Sequence[ChangeDocRow]) -> None:
    """Replace every document of one event's changes with `rows`."""
    await tx.execute(delete(ChangeDoc).where(ChangeDoc.event_key == event_key))
    await _store(tx, ChangeDoc, [row.model_dump() for row in rows])


def _unembedded(model: str, revision: str) -> tuple[Subquery, ColumnElement[bool]]:
    """Every non-empty document text, by digest, with no vector under `model` at `revision`."""
    documents = select(Tree.digest, SearchText.comparison_text.label("text")).join(
        SearchText, SearchText.digest == Tree.digest
    )
    texts = union(
        documents.where(Tree.document),
        select(ChangeDoc.digest, ChangeDoc.doc.label("text")),
    ).subquery()
    embedded = exists().where(
        Embedding.digest == texts.c.digest,
        Embedding.model == model,
        Embedding.revision == revision,
    )
    return texts, and_(texts.c.text != "", ~embedded)


async def missing_count(tx: Tx, model: str, revision: str) -> int:
    """How many texts have no vector under `model` at `revision`."""
    texts, wanted = _unembedded(model, revision)
    count: int = (
        await tx.execute(select(func.count()).select_from(texts).where(wanted))
    ).scalar_one()
    return count


async def missing_texts(
    tx: Tx, model: str, revision: str, *, after: str, limit: int
) -> tuple[PendingText, ...]:
    """At most `limit` texts with no vector under `model` at `revision`, by digest after `after`."""
    texts, wanted = _unembedded(model, revision)
    rows = await tx.execute(
        select(texts.c.digest, texts.c.text)
        .where(wanted, texts.c.digest > after)
        .order_by(texts.c.digest)
        .limit(limit)
    )
    return tuple(PendingText.model_validate(row._mapping) for row in rows)


async def insert_embeddings(
    tx: Tx, model: str, revision: str, vectors: Sequence[tuple[str, Sequence[float]]]
) -> int:
    """Store each digest's vector under `model` at `revision` unless stored; the number stored."""
    rows: list[dict[str, object]] = [
        {"digest": digest, "model": model, "revision": revision, "vector": list(vector)}
        for digest, vector in vectors
    ]
    return await _store(tx, Embedding, rows)
