"""Pages over sorted rows, and the `events` map a page of rows carries.

A cursor is opaque to a caller: it is the base64url form of `o:<offset>` into the rows a tool
sorted, so a page is stable for as long as the record is. A cursor that does not decode is
answered with a sentence in `unavailable`, never an error.
"""

from __future__ import annotations

import base64
import binascii
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Annotated, Final

from pydantic import Field

from emendrix_mcp.tools import ChangeRow, EventRef

__all__ = [
    "BAD_CURSOR",
    "Events",
    "NextCursor",
    "Page",
    "decode",
    "encode",
    "events_of",
    "page_rows",
]

_PREFIX: Final = "o:"
_DIGITS_MAX: Final = 12

BAD_CURSOR: Final = (
    "the cursor {cursor!r} is not one this server gave; pass a `next_cursor` from an earlier "
    "answer unchanged, or no cursor for the first page"
)

Events = Annotated[
    dict[str, EventRef],
    Field(description="Every event the rows name, by key, with its provenance and page, once."),
]
NextCursor = Annotated[
    str | None,
    Field(description="The opaque `cursor` that continues this answer; null on the last page."),
]


@dataclass(frozen=True)
class Page[T]:
    """One page of rows, the cursor that continues it and the count of rows after it."""

    rows: tuple[T, ...]
    next_cursor: str | None
    omitted: int


def encode(offset: int) -> str:
    """The opaque cursor for the page starting at `offset`."""
    return base64.urlsafe_b64encode(f"{_PREFIX}{offset}".encode()).decode("ascii")


def decode(cursor: str) -> int | str:
    """The offset a cursor names, or the sentence saying it names none."""
    refused = BAD_CURSOR.format(cursor=cursor)
    try:
        text = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("ascii")
    except (binascii.Error, UnicodeError, ValueError):
        return refused
    digits = text.removeprefix(_PREFIX)
    if not text.startswith(_PREFIX) or not digits.isdigit() or len(digits) > _DIGITS_MAX:
        return refused
    if encode(int(digits)) != cursor:
        return refused
    return int(digits)


def page_rows[T](rows: Sequence[T], limit: int, cursor: str | None, maximum: int) -> Page[T] | str:
    """The page of `rows` that `cursor` starts, at most `limit` long, clamped to 1..`maximum`."""
    start = 0 if cursor is None else decode(cursor)
    if isinstance(start, str):
        return start
    size = min(max(limit, 1), maximum)
    end = min(start + size, len(rows))
    more = end < len(rows)
    return Page(
        rows=tuple(rows[start:end]),
        next_cursor=encode(end) if more else None,
        omitted=len(rows) - end,
    )


def events_of(rows: Sequence[ChangeRow], refs: Mapping[str, EventRef]) -> dict[str, EventRef]:
    """Exactly the events `rows` name, in the order they first name them."""
    return {row.event: refs[row.event] for row in rows}
