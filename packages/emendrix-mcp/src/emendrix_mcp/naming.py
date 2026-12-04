"""The amending acts a result's rows name, each named once, as the site build names them.

The record stores an amending act on a change as its key alone; the number, label, title and
page are in `amending.json`, which the site build writes beside its catalogue. A result that
lists rows carries one `amending` map, built from exactly the rows it returns, so an act cited by
every row is named once. A key the file does not list is answered with its key and nothing else,
and when the file cannot be read every key is answered so and the reason is said once.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from emendrix_mcp.rows import ChangeRow
from emendrix_record.amending import AmendingFile, AmendingRow
from emendrix_record.reads import Unavailable
from emendrix_record.record import Record

__all__ = ["Amending", "AmendingName", "Names", "amending_of", "named"]

_FROZEN = ConfigDict(frozen=True)


def _given(value: str) -> str | None:
    return value or None


class AmendingName(BaseModel):
    """One amending act, as the site build names it; null wherever no name is known."""

    model_config = _FROZEN

    key: str = Field(description="The act's key, as the rows store it.")
    number: str | None = Field(description="Its official number, rendered from the key.")
    label: str | None = Field(description="The watchlist's short name for it.")
    title: str | None = Field(description="The official title a committed document recorded.")
    url: str | None = Field(description="Its page on the site; null when it has none.")
    eurlex_url: str | None = Field(description="The act on EUR-Lex.")

    @classmethod
    def of(cls, key: str, row: AmendingRow | None) -> AmendingName:
        if row is None:
            return cls(key=key, number=None, label=None, title=None, url=None, eurlex_url=None)
        return cls(
            key=key,
            number=_given(row.number),
            label=_given(row.label),
            title=_given(row.title),
            url=_given(row.url),
            eurlex_url=_given(row.eurlex_url),
        )


Amending = Annotated[
    dict[str, AmendingName],
    Field(description="Every amending act the rows name, once, by key."),
]


class Names:
    """The site build's amending-act names, read at most once, when a key is first asked."""

    def __init__(self, record: Record) -> None:
        self._record = record
        self._read: AmendingFile | Unavailable | None = None

    def _file(self) -> AmendingFile | Unavailable:
        if self._read is None:
            self._read = self._record.amending()
        return self._read

    @property
    def unavailable(self) -> tuple[str, ...]:
        """Why no name could be read, when the file was asked for and could not be."""
        read = self._read
        return (read.reason,) if isinstance(read, Unavailable) else ()

    def of(self, keys: Iterable[str]) -> dict[str, AmendingName]:
        """Each of `keys` named once, in the order first mentioned."""
        wanted = list(dict.fromkeys(keys))
        if not wanted:
            return {}
        read = self._file()
        rows = {} if isinstance(read, Unavailable) else {row.key: row for row in read.acts}
        return {key: AmendingName.of(key, rows.get(key)) for key in wanted}


def named(record: Record, keys: Iterable[str]) -> tuple[dict[str, AmendingName], tuple[str, ...]]:
    """The `amending` map of `keys`, and the sentence for `unavailable` when names were not read.

    The sentence is given only when a key was asked for, so a result whose rows name no
    amending act says nothing about the file.
    """
    names = Names(record)
    found = names.of(keys)
    return found, names.unavailable


def amending_of(
    record: Record, rows: Iterable[ChangeRow]
) -> tuple[dict[str, AmendingName], tuple[str, ...]]:
    """`named` over every amending act `rows` name, in the order the rows name them."""
    return named(record, (key for row in rows for key in row.row.amending_acts))
