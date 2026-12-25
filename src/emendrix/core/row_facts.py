"""When the moved rows of a change's tables can be named without misleading a reader.

The keyed diff of a table is exact about the rows it paired and says nothing about the rest of
the text. Four guards decide whether naming those rows is safe, and where one fails there is no
answer rather than a weaker one:

1. **No removed row's identifier is still printed.** A row under another key, or in another
   table, would make "no longer has" read as if the subject were gone.
2. **No amended row has the same letters and digits on both sides.** `same_letters` is not used
   here: it also counts mathematical signs, and a row that differs only in a sign must stop this.
3. **No amended row only gave its cells to another listed row, or only took them from one.** A row
   printed inside another entry's rows takes the rest of them with it when the table is read, and
   the entry then reads as amended though none of its words changed.
4. **Few words changed outside the listed rows.** Words are counted and never placed, so text
   that only moved is not seen, and nothing built on this may say that nothing else changed.

An identifier is a value of whatever scheme the corpus gave it, and every scheme counts the same.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Iterable
from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from emendrix.core.delta import Change
from emendrix.core.entries import EntryChange, TableEntry

__all__ = ["OUTSIDE_LIMIT", "RowFacts", "row_facts"]

OUTSIDE_LIMIT: Final = 10
"""From this many changed words outside the listed rows on, the rows are not the story."""

_WORDS: Final = re.compile(r"\w+|[<>=≤≥±%+−]")
_NOT_LETTERS: Final = re.compile(r"[\W_]+")


class RowFacts(BaseModel):
    """What the texts say about the moved rows, beyond what the rows say themselves."""

    model_config = ConfigDict(frozen=True)

    outside_words: int = Field(
        ge=0, lt=OUTSIDE_LIMIT, description="Changed words no listed row accounts for."
    )
    printed_before: int = Field(
        ge=0, description="Added rows with an identifier the earlier text already printed."
    )


def row_facts(change: Change) -> RowFacts | None:
    """The facts for a change whose moved rows can be named, else `None`."""
    delta, before, after = change.table_entries, change.before, change.after
    if delta is None or not delta.changes or before is None or after is None:
        return None
    rows = delta.changes
    if any(row.before and _identified(row.before, after) for row in rows if row.kind == "removed"):
        return None
    if any(_same_cells(row) for row in rows if row.kind == "amended"):
        return None
    if _cells_handed_over(rows):
        return None
    outside = _outside_words(before, after, rows)
    if outside >= OUTSIDE_LIMIT:
        return None
    seen = sum(
        1 for row in rows if row.kind == "added" and row.after and _identified(row.after, before)
    )
    return RowFacts(outside_words=outside, printed_before=seen)


def _identified(entry: TableEntry, text: str) -> bool:
    return any(_printed(identifier.value, text) for identifier in entry.identifiers)


def _printed(value: str, text: str) -> bool:
    """Whether `text` prints `value` whole, not as a part of a longer number.

    The plain search comes first because most values are absent, and an annex can hold
    thousands of rows against a text of a million characters.
    """
    start = text.find(value)
    while start >= 0:
        end = start + len(value)
        previous, following = text[max(0, start - 1) : start], text[end : end + 2]
        inside = (
            previous == "-" or previous.isdecimal() or following.removeprefix("-")[:1].isdecimal()
        )
        if not inside:
            return True
        start = text.find(value, start + 1)
    return False


def _same_cells(row: EntryChange) -> bool:
    return _letters(row.before) == _letters(row.after)


def _letters(entry: TableEntry | None) -> list[list[str]]:
    rows = entry.rows if entry is not None else ()
    return [[_NOT_LETTERS.sub("", _folded(cell or "")) for cell in cells] for cells in rows]


def _cells_handed_over(rows: Iterable[EntryChange]) -> bool:
    """Whether an amended row differs only by cells that one other row of its table took or gave."""
    sides = [(row, _printed_cells(row.before), _printed_cells(row.after)) for row in rows]
    for row, before, after in sides:
        lost, gained = before - after, after - before
        if row.kind != "amended" or bool(lost) == bool(gained):
            continue
        for other, had, has in sides:
            beside = (other.container, other.table) == (row.container, row.table)
            if other is not row and beside and lost <= has - had and gained <= had - has:
                return True
    return False


def _printed_cells(entry: TableEntry | None) -> Counter[str]:
    rows = entry.rows if entry is not None else ()
    return Counter(cell for cells in rows for cell in cells if cell and cell.strip())


def _outside_words(before: str, after: str, rows: Iterable[EntryChange]) -> int:
    """How many words came or went that the listed rows' own cells do not account for."""
    moved = _words(after)
    moved.subtract(_words(before))
    for row in rows:
        moved.subtract(_words(_cells(row.after)))
        moved.update(_words(_cells(row.before)))
    return sum(abs(count) for count in moved.values())


def _words(text: str) -> Counter[str]:
    return Counter(_WORDS.findall(_folded(text)))


def _cells(entry: TableEntry | None) -> str:
    rows = entry.rows if entry is not None else ()
    return " ".join(cell or "" for cells in rows for cell in cells)


def _folded(text: str) -> str:
    """NFKC turns a non-breaking space into a space, so both sides of a count need it."""
    return unicodedata.normalize("NFKC", text).lower()
