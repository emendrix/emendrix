"""Paging by an opaque cursor: every row exactly once, in order, and a bad cursor said in words.

The fixture's three events hold 14 rows, two of them disputed, so a page of one or two rows
walks each listing over several pages.
"""

from __future__ import annotations

import base64
from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest

from emendrix_mcp.paging import BAD_CURSOR, decode, encode, page_rows
from emendrix_mcp.tools import ChangeRow, EventRef
from emendrix_mcp.tools_event import EVENT_LIMIT_MAX, get_event, list_disputed
from emendrix_mcp.tools_read import LIMIT_MAX, changes_since
from emendrix_record.record import Record

FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"
EARLY = date(2026, 1, 1)

Pager = Callable[[Record, int, str | None], tuple[list[ChangeRow], dict[str, EventRef], str | None]]


@pytest.fixture
def record() -> Record:
    return Record(FIXTURES / "changelogs", FIXTURES / "catalogue.json")


def _since(
    record: Record, limit: int, cursor: str | None
) -> tuple[list[ChangeRow], dict[str, EventRef], str | None]:
    result = changes_since(record, EARLY, limit=limit, cursor=cursor)
    return list(result.rows), result.events, result.next_cursor


def _event(
    record: Record, limit: int, cursor: str | None
) -> tuple[list[ChangeRow], dict[str, EventRef], str | None]:
    result = get_event(record, "house-rules", "v3", limit=limit, cursor=cursor)
    rows = [] if result.event is None else list(result.event.rows)
    return rows, result.events, result.next_cursor


def _disputed(
    record: Record, limit: int, cursor: str | None
) -> tuple[list[ChangeRow], dict[str, EventRef], str | None]:
    result = list_disputed(record, limit=limit, cursor=cursor)
    rows = [row for group in result.groups for row in group.rows]
    return rows, result.events, result.next_cursor


@pytest.mark.parametrize("pager", [_since, _event, _disputed], ids=["since", "event", "disputed"])
@pytest.mark.parametrize("limit", [1, 2, 5])
def test_walking_the_cursor_returns_every_row_once_in_order(
    record: Record, pager: Pager, limit: int
) -> None:
    whole, _, last = pager(record, 500, None)
    assert whole and last is None
    walked: list[ChangeRow] = []
    cursor: str | None = None
    while True:
        rows, events, cursor = pager(record, limit, cursor)
        assert len(rows) <= limit
        assert set(events) == {row.event for row in rows}
        walked.extend(rows)
        if cursor is None:
            break
    assert walked == whole


def test_omitted_counts_the_rows_after_the_page(record: Record) -> None:
    first = changes_since(record, EARLY, limit=4)
    assert first.omitted == 10 and first.next_cursor == encode(4)
    second = changes_since(record, EARLY, limit=4, cursor=first.next_cursor)
    assert second.omitted == 6
    last = changes_since(record, EARLY, limit=500, cursor=second.next_cursor)
    assert (len(last.rows), last.omitted, last.next_cursor) == (6, 0, None)


@pytest.mark.parametrize("cursor", ["", "not-a-cursor", "!!", encode(3)[:-1], "bzot"])
def test_a_malformed_cursor_is_said_in_words(record: Record, cursor: str) -> None:
    sentence = BAD_CURSOR.format(cursor=cursor)
    since = changes_since(record, EARLY, cursor=cursor)
    assert since.rows == () and sentence in since.unavailable
    event = get_event(record, "house-rules", "v3", cursor=cursor)
    assert event.event is None and event.unavailable == (sentence,)
    disputed = list_disputed(record, cursor=cursor)
    assert disputed.groups == () and disputed.unavailable == (sentence,)


def test_the_cursor_round_trips_and_only_its_own_form_decodes() -> None:
    for offset in (0, 1, 17, 4096):
        assert decode(encode(offset)) == offset
    assert isinstance(decode(encode(3) + "="), str)
    huge = base64.urlsafe_b64encode(b"o:" + b"9" * 5000).decode("ascii")
    assert decode(huge) == BAD_CURSOR.format(cursor=huge)


def test_a_cursor_past_the_end_is_an_empty_last_page(record: Record) -> None:
    past = changes_since(record, EARLY, cursor=encode(99))
    assert (past.rows, past.next_cursor, past.omitted, past.unavailable) == ((), None, 0, ())
    assert "past the last" in past.sentence


def test_limit_is_clamped() -> None:
    rows = list(range(1000))
    low = page_rows(rows, 0, None, 10)
    assert not isinstance(low, str) and low.rows == (0,)
    high = page_rows(rows, 10**6, None, 10)
    assert not isinstance(high, str) and len(high.rows) == 10 and high.omitted == 990
    assert (LIMIT_MAX, EVENT_LIMIT_MAX) == (500, 500)


def test_get_event_is_bounded_by_default(record: Record) -> None:
    result = get_event(record, "house-rules", "v3", limit=2)
    assert result.event is not None and len(result.event.rows) == 2
    assert result.omitted == 3 and result.next_cursor == encode(2)
    assert list(result.events) == ["toy/house-rules@v3"]
