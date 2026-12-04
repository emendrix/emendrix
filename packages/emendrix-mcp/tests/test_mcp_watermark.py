"""The watermark: an opaque position passed back unchanged, refused in words if it is not."""

from __future__ import annotations

import base64
from datetime import date

import pytest

from emendrix_mcp.paging import encode
from emendrix_mcp.watermark import (
    BAD_WATERMARK,
    Watermark,
    decode_watermark,
    encode_watermark,
    position,
)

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
    assert position(DAY, None, True) is None
    assert isinstance(position(None, text, True), Watermark)
    both = position(DAY, text, True)
    neither = position(None, None, True)
    assert isinstance(both, str) and both == neither and "exactly one" in both
    other_basis = position(None, text, False)
    assert isinstance(other_basis, str) and "`updated_on`" in other_basis
    assert position(None, "nonsense", True) == BAD_WATERMARK.format(watermark="nonsense")
