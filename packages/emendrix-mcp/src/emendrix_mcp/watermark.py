"""The watermark: an opaque position in the record's `updated_on` dates, to ask what is newer.

A watermark is the base64url form of `w1:<YYYY-MM-DD>:<k1>,<k2>,…`, where the date is the newest
`updated_on` among the events an answer considered and the keys are the sorted event keys
(`corpus/key@to_version`) with exactly that date. An event is newer than a watermark when its
`updated_on` is later than the date, or equal to it and its key is not listed, so a repair,
which raises an event's `updated_on`, reports the event again. A caller passes the value back
unchanged; one that does not decode is answered with a sentence, never an error.
"""

from __future__ import annotations

import base64
import binascii
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Final

__all__ = ["BAD_WATERMARK", "Watermark", "decode_watermark", "encode_watermark", "position"]

_PREFIX: Final = "w1:"

BAD_WATERMARK: Final = (
    "the watermark {watermark!r} is not one this server gave; pass a `watermark` from an "
    "earlier answer unchanged, or a `since` date instead"
)


@dataclass(frozen=True)
class Watermark:
    """The newest `updated_on` an answer saw, and the events that carry exactly that date."""

    day: date
    keys: frozenset[str]

    def admits(self, updated_on: date, event: str) -> bool:
        """Whether an event with this `updated_on` and key is newer than the watermark."""
        return updated_on > self.day or (updated_on == self.day and event not in self.keys)


def _text(day: date, keys: Iterable[str]) -> str:
    plain = f"{_PREFIX}{day.isoformat()}:{','.join(sorted(set(keys)))}"
    return base64.urlsafe_b64encode(plain.encode()).decode("ascii")


def encode_watermark(events: Iterable[tuple[date, str]]) -> str | None:
    """The watermark after `(updated_on, event key)` pairs; null when there are none."""
    seen = list(events)
    if not seen:
        return None
    day = max(updated_on for updated_on, _ in seen)
    return _text(day, (key for updated_on, key in seen if updated_on == day))


def decode_watermark(text: str) -> Watermark | str:
    """The watermark `text` encodes, or the sentence saying it encodes none."""
    refused = BAD_WATERMARK.format(watermark=text)
    try:
        plain = base64.urlsafe_b64decode(text.encode("ascii")).decode("utf-8")
    except (binascii.Error, UnicodeError, ValueError):
        return refused
    if not plain.startswith(_PREFIX):
        return refused
    stamp, _, listed = plain.removeprefix(_PREFIX).partition(":")
    try:
        day = date.fromisoformat(stamp)
    except ValueError:
        return refused
    keys = listed.split(",")
    if not all(keys) or _text(day, keys) != text:
        return refused
    return Watermark(day=day, keys=frozenset(keys))


def position(
    since: date | None, watermark: str | None, basis: str | None
) -> Watermark | str | None:
    """The watermark to compare with, null for a date, or the sentence refusing what was given.

    A watermark is read with `basis` omitted (null) or `updated_on`, and refused with any other.
    """
    if (since is None) == (watermark is None):
        return "give exactly one of `since` (a date) and `since_watermark`; nothing was read"
    if watermark is None:
        return None
    if basis not in (None, "updated_on"):
        return "a watermark is a position in `updated_on` dates; give `since` for another basis"
    return decode_watermark(watermark)
