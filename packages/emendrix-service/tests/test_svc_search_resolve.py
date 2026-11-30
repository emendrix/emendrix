"""A query that names a provision, an act or an identifier resolves before ranking, and nothing
else is guessed: a point, an unknown act and a number in prose resolve to nothing."""

from __future__ import annotations

from pathlib import Path

import pytest

from emendrix_service.db import Db
from emendrix_service.db.tables import TableHit
from emendrix_service.search.fake import FakeEmbedder
from emendrix_service.search.query import search_provisions
from emendrix_service.search.query_changes import search_changes
from emendrix_service.search.resolve import Resolution, identifier, resolve, unread_note
from emendrix_service.settings import ServiceSettings
from tests.conftest import SITE_URL
from tests.test_svc_search_query import indexed

pytestmark = pytest.mark.anyio

CAS = "50-00-0"


@pytest.fixture
async def ready(db: Db, settings: ServiceSettings, tmp_path: Path) -> Db:
    await indexed(db, settings, tmp_path)
    async with db.transaction() as tx:
        tx.add(
            TableHit(
                event_key="toy/house-rules@v3",
                location="AR 2",
                occurrence=1,
                container="AR 2",
                table_ordinal=1,
                row_key="1",
                row_occurrence=1,
                side="after",
                identifier=f"cas:{CAS}",
                kind="modified",
                typography_only=False,
                unit="AR 2",
                key_label=None,
                name=None,
            )
        )
    return db


async def named(db: Db, query: str, act: tuple[str | None, str] | None = None) -> Resolution | None:
    async with db.transaction() as tx:
        return await resolve(tx, query, act=act)


async def provision(db: Db, query: str) -> tuple[str | None, str | None]:
    found = await named(db, query)
    assert found is not None, query
    assert found.resolved.kind == "provision"
    return found.resolved.act, found.resolved.location


async def test_svc_search_an_act_and_a_reference_name_a_provision(ready: Db) -> None:
    assert await provision(ready, "House Rules of Flat 3B 10(9)") == ("house-rules", "AR 10 PA 9")
    assert await provision(ready, "garden rules Article 10") == ("garden-rules", "AR 10")
    assert await provision(ready, "house-rules Annex IV") == ("house-rules", "AN IV")
    assert await provision(ready, "Annex 4 HOUSE RULES") == ("house-rules", "AN IV")
    found = await named(ready, "house rules art. 6a")
    assert found is not None
    assert (found.resolved.label, found.units) == ("Art. 6a", (("toy", "house-rules", "AR 6a"),))


async def test_svc_search_a_bare_act_name_names_the_act(ready: Db) -> None:
    found = await named(ready, "  garden RULES ")
    assert found is not None
    assert (found.resolved.kind, found.resolved.act, found.resolved.location) == (
        "act",
        "garden-rules",
        None,
    )
    assert found.resolved.act_label == "Garden Rules of Flat 3B"


async def test_svc_search_a_cas_number_in_a_table_names_its_provisions(ready: Db) -> None:
    for query in (CAS, f"CAS {CAS}", f"cas:{CAS}"):
        found = await named(ready, query)
        assert found is not None, query
        assert (found.resolved.kind, found.resolved.identifier) == ("identifier", f"cas:{CAS}")
        assert found.units == (("toy", "house-rules", "AR 2"),)
        assert found.changes == (("toy/house-rules@v3", "AR 2", 1),)
    assert await named(ready, "7732-18-5") is None
    assert identifier("EC 200-001-8") == "ec:200-001-8"


async def test_svc_search_a_deeper_reference_is_read_to_its_paragraph(ready: Db) -> None:
    found = await named(ready, "house rules Article 6(1)(a)")
    assert found is not None
    assert (found.resolved.location, found.resolved.label, found.unread) == (
        "AR 6 PA 1",
        "Art. 6(1)",
        "(a)",
    )
    assert found.units == (("toy", "house-rules", "AR 6"),)
    deeper = await named(ready, "house rules 10(9)(a)(i)")
    assert deeper is not None
    assert (deeper.resolved.location, deeper.unread) == ("AR 10 PA 9", "(a)(i)")
    whole = await named(ready, "house rules Article 6(1)")
    assert whole is not None
    assert (whole.resolved.location, whole.unread) == ("AR 6 PA 1", "")
    assert unread_note(whole) is None
    assert await named(ready, "house rules Article 6 bis") is None
    assert await named(ready, "house rules Article (a)") is None


async def test_svc_search_near_misses_resolve_to_nothing(ready: Db) -> None:
    assert await named(ready, "Tenancy Act Article 5") is None
    assert await named(ready, "bins go out 10 times a week") is None
    assert await named(ready, "Article 10") is None
    assert await named(ready, "Article 10", act=(None, "house-rules")) is not None


async def test_svc_search_a_named_identifier_is_listed_first_in_both_searches(ready: Db) -> None:
    provisions = await search_provisions(ready, FakeEmbedder(), SITE_URL, f"CAS {CAS}")
    first = provisions.results[0]
    assert (first.act, first.unit, first.match) == ("house-rules", "AR 2", "exact")
    changes = await search_changes(ready, FakeEmbedder(), SITE_URL, f"CAS {CAS}")
    assert [(hit.version, hit.location, hit.match) for hit in changes.results[:1]] == [
        ("v3", "AR 2", "exact")
    ]
    assert [hit.match for hit in changes.results].count("exact") == 1
