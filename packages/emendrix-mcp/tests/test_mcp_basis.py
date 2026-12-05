"""Which date a "since" question compares, for `changes_since` and `changes_to` alike.

The committed toy versions carry no date, so a copy of the fixture renames the house act's
versions to consolidated ids: `v2` becomes one dated 2017-05-05 and `v3` one dated 2026-08-01,
while their events keep `updated_on` 2026-08-06 and 2026-08-10, the shape of a historical
version stored late. The garden act keeps its undated `v2`, for the fallbacks.
"""

from __future__ import annotations

import json
import shutil
from datetime import date
from pathlib import Path
from typing import Any

import anyio
import pytest

from emendrix_mcp.basis import effective_basis, row_date
from emendrix_mcp.rows import ChangeRow, Links, rows_of
from emendrix_mcp.tools_digest import DigestResult, changes_to
from emendrix_mcp.tools_read import changes_since
from emendrix_record.models import ActIndex
from emendrix_record.record import Record

FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"
OLD = "02099R0001-20170505"
NEW = "02099R0001-20260801"
SINCE = date(2026, 1, 1)


def _raw(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def record(tmp_path: Path) -> Record:
    copy = tmp_path / "changelogs"
    shutil.copytree(FIXTURES / "changelogs", copy)
    path = copy / "toy" / "house-rules" / "index.json"
    text = path.read_text(encoding="utf-8")
    text = text.replace('"v2"', f'"{OLD}"').replace('"v3"', f'"{NEW}"')
    path.write_text(text, encoding="utf-8")
    garden = copy / "toy" / "garden-rules" / "index.json"
    index = _raw(garden)
    index["provisions"]["AR 3"][0]["in_force"] = "2025-12-31"
    garden.write_text(json.dumps(index), encoding="utf-8")
    return Record(copy, FIXTURES / "catalogue.json")


def _versions(rows: tuple[ChangeRow, ...]) -> set[str]:
    return {row.row.version for row in rows}


def test_with_since_and_no_basis_the_version_date_is_compared(record: Record) -> None:
    result = changes_since(record, SINCE, ("toy/house-rules",))
    assert result.basis == "version_date" and result.unavailable == ()
    assert _versions(result.rows) == {NEW}
    assert "`version_date` on or after 2026-01-01" in result.sentence


def test_a_version_dated_before_since_but_stored_after_it_needs_updated_on(
    record: Record,
) -> None:
    stored = changes_since(record, SINCE, ("toy/house-rules",), basis="updated_on")
    assert stored.basis == "updated_on" and _versions(stored.rows) == {OLD, NEW}
    assert "`updated_on` on or after 2026-01-01" in stored.sentence


def test_a_version_without_a_date_falls_back_to_in_force_then_updated_on(
    record: Record,
) -> None:
    index = record.act("toy/garden-rules")
    assert isinstance(index, ActIndex)
    event = index.events[0]
    dated = {
        row.location: row_date("version_date", event, row)
        for row in rows_of(index, Links(record, "toy", "garden-rules"))
    }
    assert dated["AR 3"] == date(2025, 12, 31)
    assert dated["AR 2"] == event.updated_on == date(2026, 8, 6)
    rows = changes_since(record, SINCE, ("toy/garden-rules",)).rows
    assert "AR 3" not in {row.location for row in rows} and "AR 2" in {r.location for r in rows}


def test_the_default_basis_follows_what_was_given() -> None:
    assert effective_basis(None, SINCE) == "version_date"
    assert effective_basis(None, None) == "updated_on"
    assert effective_basis("in_force", SINCE) == "in_force"


def _digest(record: Record, items: list[str], **kwargs: Any) -> DigestResult:
    async def main() -> DigestResult:
        return await changes_to(record, None, items, **kwargs)

    return anyio.run(main)


def test_changes_to_compares_the_version_date_by_default(record: Record) -> None:
    (item,) = _digest(record, ["house rules Article 2"], since=SINCE).items
    assert item.status == "changed" and _versions(item.rows) == {NEW}
    assert "`version_date` on or after 2026-01-01" in item.sentence
    (stored,) = _digest(record, ["house rules Article 2"], since=SINCE, basis="updated_on").items
    assert _versions(stored.rows) == {OLD, NEW}
    later = _digest(record, ["house rules Article 2"], since=date(2026, 8, 2)).items[0]
    assert later.status != "changed"


def test_a_changed_sentence_ends_with_the_newest_listed_version_and_its_date(
    record: Record,
) -> None:
    (item,) = _digest(record, ["house rules Article 2"], since=SINCE, basis="updated_on").items
    assert item.sentence.endswith(f"Newest listed: version {NEW} (2026-08-01).")
    (undated,) = _digest(record, ["garden rules Article 2"], since=SINCE).items
    assert undated.sentence.endswith("Newest listed: version v2.")


def test_a_watermark_with_no_basis_is_read_and_one_with_in_force_refused(record: Record) -> None:
    first = _digest(record, ["house rules"], since=SINCE)
    assert first.basis == "version_date" and first.watermark is not None
    again = _digest(record, ["house rules"], since_watermark=first.watermark)
    assert again.basis == "updated_on" and again.unavailable == ()
    assert again.items[0].status != "changed"
    refused = _digest(record, ["house rules"], since_watermark=first.watermark, basis="in_force")
    assert refused.items == () and any("`updated_on`" in said for said in refused.unavailable)
