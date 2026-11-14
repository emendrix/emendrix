"""Provision text: one provision per call, paged with the MCP server's markers, read at the
version asked for or the one in force on a date, with every way of not answering a reason."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from emendrix_service import DISCLAIMER
from emendrix_service.db import Db
from emendrix_service.search.models import AUTHENTIC, ProvisionText
from emendrix_service.search.text import (
    LEADING_MARKER,
    MAX_CHARS_LIMIT,
    TRUNCATION_MARKER,
    page,
    provision_text,
)
from emendrix_service.settings import ServiceSettings
from tests.conftest import SITE_URL
from tests.test_svc_search_query import indexed

pytestmark = pytest.mark.anyio

# Copied from `packages/emendrix-mcp/src/emendrix_mcp/tools_text.py`, which the service cannot
# import: both members page a long text with these exact markers and this exact clamping.
MCP_TRUNCATION = "\n[… {omitted} characters omitted, continue with offset={next_offset}]"
MCP_LEADING = "[… {offset} characters before this page, from offset=0]\n"
MCP_LIMIT = 50_000


@pytest.fixture
async def ready(db: Db, settings: ServiceSettings, tmp_path: Path) -> Db:
    return await indexed(db, settings, tmp_path)


async def read(db: Db, location: str, **options: object) -> ProvisionText:
    act = str(options.pop("act", "house-rules"))
    return await provision_text(db, SITE_URL, act=act, location=location, **options)  # type: ignore[arg-type]


def test_svc_search_text_pages_with_the_mcp_markers_and_clamps() -> None:
    assert (TRUNCATION_MARKER, LEADING_MARKER, MAX_CHARS_LIMIT) == (
        MCP_TRUNCATION,
        MCP_LEADING,
        MCP_LIMIT,
    )
    text = "abcdefghij"
    middle = page(text, 2, 3)
    assert middle.text == (
        "[… 2 characters before this page, from offset=0]\n"
        "cde\n[… 5 characters omitted, continue with offset=5]"
    )
    assert (middle.offset, middle.returned_chars, middle.total_chars, middle.next_offset) == (
        2,
        3,
        10,
        5,
    )
    assert page(text, 0, 100).text == text
    assert page(text, -4, 0).text == "a\n[… 9 characters omitted, continue with offset=1]"
    end = page(text, 99, 5)
    assert (end.text, end.offset, end.next_offset) == (
        "[… 10 characters before this page, from offset=0]\n",
        10,
        None,
    )
    assert page("x" * 60_000, 0, 10**9).returned_chars == MCP_LIMIT


async def test_svc_search_text_reads_a_provision_with_its_links(ready: Db) -> None:
    found = await read(ready, "Article 2")
    assert found.unavailable == ()
    assert (found.corpus, found.act, found.location, found.version) == (
        "toy",
        "house-rules",
        "AR 2",
        "v3",
    )
    assert (found.heading, found.version_date, found.asked_at) == ("Bins", date(2026, 3, 1), None)
    assert found.page is not None and found.page.text == "The bins go out on Tuesday evening."
    assert found.authority_url == "doc:house-rules:v3#art_2"
    assert found.page_url == f"{SITE_URL}/acts/house-rules/ar-2/"
    assert (found.authentic, found.disclaimer) == (AUTHENTIC, DISCLAIMER)
    first = await read(ready, "AR 1")
    assert first.page_url == f"{SITE_URL}/acts/house-rules/"


async def test_svc_search_text_lists_parts_and_pages_a_long_text(ready: Db) -> None:
    annex = await read(ready, "Annex I")
    assert annex.parts == ("AN I PT 1", "AN I PT 2")
    assert annex.page is not None and annex.page.total_chars > 8_000
    assert annex.page.next_offset == 8_000
    part = await read(ready, "AN I PT 2", max_chars=100, offset=100)
    assert part.parts == ()
    assert part.page is not None and part.page.text.startswith(
        "[… 100 characters before this page, from offset=0]\n"
    )
    assert part.page.next_offset == 200


async def test_svc_search_text_at_chooses_the_version_in_force(ready: Db) -> None:
    before = await read(ready, "AR 1", at=date(2026, 2, 1))
    assert (before.version, before.asked_at) == ("v2", date(2026, 2, 1))
    assert before.page is not None and "ten at night" in before.page.text
    after = await read(ready, "AR 1", at=date(2026, 4, 1))
    assert after.page is not None and "eleven at night" in after.page.text
    named = await read(ready, "AR 1", version="v2")
    assert named.page is not None and "ten at night" in named.page.text


async def test_svc_search_text_pending_comes_from_the_waiting_list(ready: Db) -> None:
    assert (await read(ready, "AR 2")).pending is True
    assert (await read(ready, "AR 2", at=date(2026, 9, 1))).pending is True
    assert (await read(ready, "AR 2", at=date(2026, 3, 1))).pending is False
    assert (await read(ready, "AR 1", act="toy/garden-rules")).pending is False


async def test_svc_search_text_says_why_it_has_no_text(ready: Db) -> None:
    unknown = await read(ready, "AR 1", act="toy/no-such-act")
    assert unknown.unavailable == ("no stored act is named toy/no-such-act",)
    assert (unknown.page, unknown.corpus) == (None, None)
    version = await read(ready, "AR 1", version="v9")
    assert version.unavailable == ("the act has no stored version v9",)
    location = await read(ready, "Article 77")
    assert location.unavailable == ("version v3 of the act has no provision at AR 77",)
    assert location.version == "v3" and location.page is None
    early = await read(ready, "AR 1", at=date(2025, 1, 1))
    assert early.unavailable == ("2025-01-01 is before the first stored version of the act",)
    undated = await read(ready, "AR 1", act="garden-rules", at=date(2026, 1, 1))
    assert undated.unavailable == (
        "no stored version of the act is dated, so none can be chosen for a date",
    )
    assert all(
        answer.disclaimer == DISCLAIMER for answer in (unknown, version, location, early, undated)
    )
