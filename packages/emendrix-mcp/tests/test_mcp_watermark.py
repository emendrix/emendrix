"""The watermark: an opaque position passed back unchanged, refused in words if it is not.

The last tests pass it through `changes_since`, which returns one and takes one back.
"""

from __future__ import annotations

import base64
from datetime import date
from pathlib import Path
from typing import Any

import anyio
import mcp
import pytest

from emendrix_mcp.basis import Basis
from emendrix_mcp.paging import encode
from emendrix_mcp.server import build_server
from emendrix_mcp.tools_read import changes_since
from emendrix_mcp.watermark import (
    BAD_WATERMARK,
    Watermark,
    decode_watermark,
    encode_watermark,
    position,
)
from emendrix_record.record import Record

DAY = date(2026, 8, 10)
OLDER = date(2026, 8, 6)
EVENTS = [
    (OLDER, "toy/garden-rules@v2"),
    (DAY, "toy/house-rules@v3"),
    (DAY, "toy/attic-rules@v7"),
    (DAY, "toy/house-rules@v3"),
]


def _plain(text: str) -> str:
    return base64.urlsafe_b64decode(text).decode()


def test_a_watermark_round_trips_with_the_newest_day_and_its_sorted_keys() -> None:
    text = encode_watermark(EVENTS)
    assert text is not None
    assert _plain(text) == "w1:2026-08-10:toy/attic-rules@v7,toy/house-rules@v3"
    assert decode_watermark(text) == Watermark(
        day=DAY, keys=frozenset({"toy/house-rules@v3", "toy/attic-rules@v7"})
    )
    assert encode_watermark(reversed(EVENTS)) == text


def test_no_events_give_no_watermark() -> None:
    assert encode_watermark([]) is None


def _b64(plain: str) -> str:
    return base64.urlsafe_b64encode(plain.encode()).decode()


@pytest.mark.parametrize(
    "text",
    [
        "",
        "not base64 at all!",
        "w1:2026-08-10:toy/house-rules@v3",
        _b64("w1:2026-08-10:toy/b@v1,toy/a@v1"),
        _b64("w1:2026-08-10:toy/a@v1,toy/a@v1"),
        _b64("w1:2026-08-10:"),
        _b64("w1:2026-8-10:toy/a@v1"),
        _b64("w1:2026-02-30:toy/a@v1"),
        _b64("w2:2026-08-10:toy/a@v1"),
        encode(5),
        "€",
    ],
    ids=[
        "empty",
        "not-base64",
        "plain",
        "unsorted",
        "duplicate",
        "no-keys",
        "short-date",
        "no-such-day",
        "other-version",
        "a-cursor",
        "not-ascii",
    ],
)
def test_a_value_this_server_did_not_give_is_refused_in_words(text: str) -> None:
    assert decode_watermark(text) == BAD_WATERMARK.format(watermark=text)


def test_a_tampered_or_truncated_watermark_is_refused() -> None:
    text = encode_watermark(EVENTS)
    assert text is not None
    for changed in (f"e{text[1:]}", text[:-1], text[:-2], f"{text}A"):
        assert decode_watermark(changed) == BAD_WATERMARK.format(watermark=changed)


def test_admits_compares_the_day_then_the_keys_on_the_boundary_day() -> None:
    mark = Watermark(day=DAY, keys=frozenset({"toy/house-rules@v3"}))
    assert mark.admits(date(2026, 8, 11), "toy/house-rules@v3")
    assert not mark.admits(OLDER, "toy/garden-rules@v2")
    assert not mark.admits(DAY, "toy/house-rules@v3")
    assert mark.admits(DAY, "toy/house-rules@v4")


def test_position_takes_exactly_one_of_a_date_and_a_watermark() -> None:
    text = encode_watermark(EVENTS)
    assert position(DAY, None, None) is None
    assert position(DAY, None, "in_force") is None
    assert isinstance(position(None, text, None), Watermark)
    assert isinstance(position(None, text, "updated_on"), Watermark)
    both = position(DAY, text, None)
    neither = position(None, None, None)
    assert isinstance(both, str) and both == neither and "exactly one" in both
    for basis in ("in_force", "version_date", "detected_on"):
        other_basis = position(None, text, basis)
        assert isinstance(other_basis, str) and "`updated_on`" in other_basis
    assert position(None, "nonsense", None) == BAD_WATERMARK.format(watermark="nonsense")


# --- through `changes_since` ----------------------------------------------------------------

FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"
EARLY = date(2026, 1, 1)


def _record() -> Record:
    return Record(FIXTURES / "changelogs", FIXTURES / "catalogue.json")


def test_changes_since_returns_a_watermark_that_answers_nothing_newer_next_time() -> None:
    first = changes_since(_record(), EARLY)
    assert first.rows and first.watermark is not None
    mark = decode_watermark(first.watermark)
    assert isinstance(mark, Watermark)
    newest = max(event.updated_on for event in first.events.values())
    assert mark.day == newest
    assert mark.keys == {key for key, event in first.events.items() if event.updated_on == newest}
    again = changes_since(_record(), None, since_watermark=first.watermark)
    assert again.rows == () and again.unavailable == () and again.since is None
    assert again.watermark == first.watermark and again.basis == "updated_on"
    assert again.sentence.startswith("No recorded change to the acts asked about has an event")


def test_a_watermark_with_updated_on_named_is_read_as_with_none() -> None:
    first = changes_since(_record(), EARLY)
    assert first.watermark is not None
    named = changes_since(_record(), None, basis="updated_on", since_watermark=first.watermark)
    assert named.unavailable == () and named.watermark == first.watermark


def test_an_older_watermark_admits_only_the_newer_events() -> None:
    whole = changes_since(_record(), EARLY)
    day = min(event.updated_on for event in whole.events.values())
    oldest = sorted(key for key, event in whole.events.items() if event.updated_on == day)
    older = encode_watermark([(day, oldest[0])])
    assert older is not None
    newer = changes_since(_record(), None, since_watermark=older)
    assert newer.rows and all(row.event != oldest[0] for row in newer.rows)
    assert {row.event for row in newer.rows} < {row.event for row in whole.rows}
    assert newer.watermark == whole.watermark


@pytest.mark.parametrize(
    ("since", "given", "basis", "said"),
    [
        (EARLY, "x", "updated_on", "exactly one"),
        (None, None, "updated_on", "exactly one"),
        (None, "nonsense", "updated_on", BAD_WATERMARK.format(watermark="nonsense")),
        (None, encode_watermark(EVENTS), "in_force", "`updated_on`"),
        (None, encode_watermark(EVENTS), "version_date", "`updated_on`"),
    ],
    ids=["both", "neither", "not-a-watermark", "in-force", "version-date"],
)
def test_changes_since_refuses_a_position_it_cannot_read_in_words(
    since: date | None, given: str | None, basis: Basis | None, said: str
) -> None:
    result = changes_since(_record(), since, basis=basis, since_watermark=given)
    assert result.rows == () and result.watermark is None
    (why,) = result.unavailable
    assert said in why and said in result.sentence


def test_the_tool_takes_a_watermark_over_the_client() -> None:
    server = build_server(_record())

    async def main() -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        async with mcp.Client(server) as client:
            first = await client.call_tool("changes_since", {"since": "2026-01-01"})
            assert first.structured_content is not None
            given = {"since_watermark": first.structured_content["watermark"]}
            again = await client.call_tool("changes_since", given)
            assert not first.is_error and not again.is_error
            return first.structured_content, again.structured_content

    first, again = anyio.run(main)
    assert first is not None and again is not None
    assert first["rows"] and again["rows"] == [] and again["since"] is None
    assert again["watermark"] == first["watermark"]
