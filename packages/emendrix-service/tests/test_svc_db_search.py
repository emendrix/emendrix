"""The `search` schema: its tables, its indexes, the extension it needs and the reader's role."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import func, select, text, update

from emendrix_service.db import Db
from emendrix_service.db.content import truncate_content
from emendrix_service.db.search_marks import marked_texts
from emendrix_service.db.search_read_history import change_dates
from emendrix_service.db.search_read_labels import unit_nodes
from emendrix_service.db.search_read_ways import first_identifier
from emendrix_service.db.tables import ChangeDoc, Embedding, TableHit, Version
from emendrix_service.search.query_rows import MARK_START, MARK_STOP
from emendrix_service.settings import ServiceSettings
from tests.test_svc_db_cascade import EVENT_KEY, an_event
from tests.test_svc_search_labels import LONE, LONE_NODES, TWO, TWO_NODES, UNINDEXED, seed_trees
from tests.test_svc_search_query import indexed

pytestmark = pytest.mark.anyio

READER = "emendrix_search_reader"

TABLES = {
    "anchors",
    "change_docs",
    "embeddings",
    "pages",
    "queries",
    "runs",
    "texts",
    "trees",
    "units",
    "usage",
    "verbatim",
    "versions",
}

INDEXES = {
    ("change_docs", "ix_change_docs_digest", "btree"),
    ("change_docs", "ix_change_docs_tsv", "gin"),
    ("embeddings", "ix_embeddings_vector", "hnsw"),
    ("queries", "ix_queries_day", "btree"),
    ("texts", "ix_texts_tsv", "gin"),
    ("trees", "ix_trees_digest", "btree"),
    ("trees", "ix_trees_heading_tsv", "gin"),
    ("units", "ix_units_tree_key", "btree"),
    ("versions", "ix_versions_corpus_act_key_current", "btree"),
}
"""Every secondary index of the schema, with the access method it is built with."""

GENERATED = {("change_docs", "tsv"), ("texts", "tsv"), ("trees", "heading_tsv")}


def vector(position: int) -> list[float]:
    """A unit vector along one axis, which `halfvec` holds exactly."""
    return [1.0 if index == position else 0.0 for index in range(768)]


async def test_svc_the_vector_extension_is_0_7_0_or_later(db: Db) -> None:
    async with db.transaction() as tx:
        version: str = (
            await tx.execute(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'"))
        ).scalar_one()
    assert tuple(int(part) for part in version.split(".")[:2]) >= (0, 7)


async def test_svc_the_search_schema_holds_its_twelve_tables_and_their_indexes(db: Db) -> None:
    async with db.transaction() as tx:
        tables: set[str] = set(
            (
                await tx.execute(
                    text(
                        "SELECT table_name FROM information_schema.tables "
                        "WHERE table_schema = 'search'"
                    )
                )
            ).scalars()
        )
        indexes = (
            await tx.execute(
                text(
                    "SELECT t.relname, i.relname, a.amname FROM pg_index x "
                    "JOIN pg_class i ON i.oid = x.indexrelid "
                    "JOIN pg_class t ON t.oid = x.indrelid "
                    "JOIN pg_am a ON a.oid = i.relam "
                    "JOIN pg_namespace n ON n.oid = t.relnamespace "
                    "WHERE n.nspname = 'search' AND NOT x.indisprimary"
                )
            )
        ).all()
        operators: list[str] = list(
            (
                await tx.execute(
                    text(
                        "SELECT o.opcname FROM pg_index x "
                        "JOIN pg_class i ON i.oid = x.indexrelid "
                        "JOIN pg_opclass o ON o.oid = x.indclass[0] "
                        "WHERE i.relname = 'ix_embeddings_vector'"
                    )
                )
            )
            .scalars()
            .all()
        )
        generated = (
            await tx.execute(
                text(
                    "SELECT table_name, column_name FROM information_schema.columns "
                    "WHERE table_schema = 'search' AND is_generated = 'ALWAYS'"
                )
            )
        ).all()
    assert tables == TABLES
    assert {tuple(row) for row in indexes} == INDEXES
    assert operators == ["halfvec_cosine_ops"]
    assert {tuple(row) for row in generated} == GENERATED


async def test_svc_the_reader_role_has_no_login_and_exactly_its_grants(db: Db) -> None:
    async with db.transaction() as tx:
        can_login: bool = (
            await tx.execute(
                text("SELECT rolcanlogin FROM pg_roles WHERE rolname = :role"), {"role": READER}
            )
        ).scalar_one()
        grants = (
            await tx.execute(
                text(
                    "SELECT table_schema, table_name, privilege_type "
                    "FROM information_schema.table_privileges WHERE grantee = :role"
                ),
                {"role": READER},
            )
        ).all()
        everything = (
            await tx.execute(
                text(
                    "SELECT table_schema, table_name FROM information_schema.tables "
                    "WHERE table_schema IN ('content', 'search')"
                )
            )
        ).all()
        schemas: dict[str, bool] = {
            schema: (
                await tx.execute(
                    text("SELECT has_schema_privilege(:role, :schema, 'USAGE')"),
                    {"role": READER, "schema": schema},
                )
            ).scalar_one()
            for schema in ("app", "content", "notify", "search")
        }
        sequence: bool = (
            await tx.execute(
                text("SELECT has_sequence_privilege(:role, 'search.queries_id_seq', 'USAGE')"),
                {"role": READER},
            )
        ).scalar_one()
    assert can_login is False
    expected = {(schema, table, "SELECT") for schema, table in everything}
    expected.add(("search", "queries", "INSERT"))
    expected.add(("search", "usage", "INSERT"))
    expected.add(("search", "usage", "UPDATE"))
    assert {tuple(row) for row in grants} == expected
    assert schemas == {"app": False, "content": True, "notify": False, "search": True}
    assert sequence is True


@pytest.mark.parametrize(
    ("table", "privilege", "held"),
    [
        ("app.users", "SELECT", False),
        ("notify.announced", "SELECT", False),
        ("content.changes", "SELECT", True),
        ("search.texts", "SELECT", True),
        ("search.texts", "INSERT", False),
        ("search.queries", "INSERT", True),
        ("search.queries", "DELETE", False),
        ("search.usage", "UPDATE", True),
        ("search.usage", "DELETE", False),
    ],
)
async def test_svc_the_reader_may_read_the_record_and_the_index_only(
    db: Db, table: str, privilege: str, held: bool
) -> None:
    async with db.transaction() as tx:
        found: bool = (
            await tx.execute(
                text("SELECT has_table_privilege(:role, :table, :privilege)"),
                {"role": READER, "table": table, "privilege": privilege},
            )
        ).scalar_one()
    assert found is held


async def test_svc_the_reader_can_log_a_query(db: Db) -> None:
    async with db.transaction() as tx:
        await tx.execute(text(f"SET LOCAL ROLE {READER}"))
        await tx.execute(
            text(
                "INSERT INTO search.queries (day, surface, kind, query, results) "
                "VALUES ('2026-10-12', 'mcp', 'provisions', 'deepfake labelling', 3)"
            )
        )
    async with db.transaction() as tx:
        logged = (await tx.execute(text("SELECT surface, query FROM search.queries"))).all()
    assert [tuple(row) for row in logged] == [("mcp", "deepfake labelling")]


async def a_change_document(db: Db) -> None:
    async with db.transaction() as tx:
        event, change = an_event()
        tx.add(event)
        await tx.flush()
        tx.add(change)
        await tx.flush()
        tx.add(
            ChangeDoc(
                event_key=EVENT_KEY,
                location="AR 6",
                occurrence=1,
                corpus="eu",
                act_key="32017R0745",
                version="20260101",
                unit="AR 6",
                event_sha256="0" * 64,
                doc="Article 6 is replaced by a labelling duty.",
                digest="1" * 64,
            )
        )


async def change_documents(db: Db) -> int:
    async with db.transaction() as tx:
        found: int = (await tx.execute(select(func.count()).select_from(ChangeDoc))).scalar_one()
    return found


async def test_svc_deleting_an_event_removes_its_change_documents(db: Db) -> None:
    await a_change_document(db)
    async with db.transaction() as tx:
        stored: str = (
            await tx.execute(text("SELECT tsv::text FROM search.change_docs"))
        ).scalar_one()
        await tx.execute(
            text("DELETE FROM content.events WHERE event_key = :key"), {"key": EVENT_KEY}
        )
    assert "'label'" in stored
    assert await change_documents(db) == 0


async def test_svc_emptying_content_for_a_rebuild_empties_the_change_documents(db: Db) -> None:
    await a_change_document(db)
    async with db.transaction() as tx:
        await truncate_content(tx)
    assert await change_documents(db) == 0


async def test_svc_a_halfvec_round_trips_and_a_cosine_query_uses_it(db: Db) -> None:
    async with db.transaction() as tx:
        for position in range(3):
            tx.add(
                Embedding(
                    digest=str(position) * 64,
                    model="embeddinggemma",
                    revision="test",
                    vector=vector(position),
                )
            )
    async with db.transaction() as tx:
        stored: list[float] = (
            await tx.execute(select(Embedding.vector).where(Embedding.digest == "1" * 64))
        ).scalar_one()
        nearest = (
            (
                await tx.execute(
                    select(Embedding.digest)
                    .order_by(Embedding.vector.cosine_distance(vector(2)))
                    .limit(5)
                )
            )
            .scalars()
            .all()
        )
    assert stored == vector(1)
    assert len(nearest) == 3
    assert nearest[0] == "2" * 64


async def test_svc_marked_texts_marks_each_stemmed_match_in_input_order(db: Db) -> None:
    texts = ["Hedges are trimmed in spring.", "Notified bodies are checked.", "Compost goes far."]
    async with db.transaction() as tx:
        marked = await marked_texts(tx, "body", texts)
        stop_words = await marked_texts(tx, "the of", texts[:1])
        nothing = await marked_texts(tx, "body", [])
    assert marked == (
        texts[0],
        f"Notified {MARK_START}bodies{MARK_STOP} are checked.",
        texts[2],
    )
    assert stop_words == (texts[0],)
    assert nothing == ()


async def test_svc_change_dates_lists_each_units_dated_versions_oldest_first(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    ready = await indexed(db, settings, tmp_path)
    house = ("toy", "house-rules")
    bins, stairs, unknown = (*house, "AR 2"), (*house, "AR 9"), (*house, "AR 77")
    async with ready.transaction() as tx:
        assert await change_dates(tx, []) == {}
        found = await change_dates(tx, [bins, stairs, unknown])
    assert found == {bins: (date(2026, 1, 1), date(2026, 3, 1)), stairs: (date(2026, 3, 1),)}
    v2 = update(Version).where(Version.act_key == "house-rules", Version.version == "v2")
    async with ready.transaction() as tx:
        await tx.execute(v2.values(version_date=None))
        undated = await change_dates(tx, [bins])
        await tx.execute(v2.values(version_date=date(2026, 3, 1)))
        same_day = await change_dates(tx, [bins])
    assert undated == {bins: (date(2026, 3, 1),)}
    assert same_day == {bins: (date(2026, 3, 1),)}


async def test_svc_unit_nodes_lists_each_indexed_units_location_and_parent(db: Db) -> None:
    await seed_trees(db)
    async with db.transaction() as tx:
        assert await unit_nodes(tx, []) == {}
        found = await unit_nodes(tx, [LONE, TWO, UNINDEXED, LONE])
    assert found == {LONE: LONE_NODES, TWO: TWO_NODES}


def table_hit(identifier: str, row_key: str) -> TableHit:
    return TableHit(
        event_key="toy/house-rules@v3",
        location="AR 2",
        occurrence=1,
        container="AR 2",
        table_ordinal=1,
        row_key=row_key,
        row_occurrence=1,
        side="after",
        identifier=identifier,
        kind="modified",
        typography_only=False,
        unit="AR 2",
        key_label=None,
        name=None,
    )


async def test_svc_first_identifier_is_the_smallest_of_its_scheme(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    ready = await indexed(db, settings, tmp_path)
    async with ready.transaction() as tx:
        assert await first_identifier(tx) is None
    async with ready.transaction() as tx:
        for number, identifier in enumerate(("cas:7732-18-5", "ec:200-001-8", "cas:50-00-0")):
            tx.add(table_hit(identifier, str(number)))
    async with ready.transaction() as tx:
        assert await first_identifier(tx) == "cas:50-00-0"
        assert await first_identifier(tx, "ec") == "ec:200-001-8"
