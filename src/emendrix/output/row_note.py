"""Which table rows a change moved, in one fixed-form line computed from the rows.

The one place this wording lives: every surface prints the sentence or copies it whole. It never
ranks rows, says what a row means, or says that nothing else changed, because the rows show none
of that. Where `emendrix.core.row_facts` finds that naming the rows could mislead, there is no
line at all.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from typing import Final

from emendrix.core import (
    Change,
    EntryChange,
    EntryDelta,
    EntryKind,
    KeyRef,
    ProvisionLocation,
    TableEntry,
    row_facts,
)

__all__ = ["CUT", "NAME_LIMIT", "ROW_SAMPLE", "row_note"]

ROW_SAMPLE: Final = 10
"""How many rows one line names, over all three kinds; the rest are counted."""
NAME_LIMIT: Final = 80
CUT: Final = "[…]"

_OUTSIDE: Final = "Text outside these rows also changed."
_SOURCE: Final = (
    "As printed in the consolidated text; computed from the table rows, not written by a model."
)

_KINDS: Final[tuple[EntryKind, ...]] = ("added", "amended", "removed")

_Place = tuple[ProvisionLocation, int]
_Labels = Mapping[_Place, str | None]


def row_note(change: Change) -> str:
    """The line for `change`, or nothing where its rows cannot be named without misleading."""
    facts, delta = row_facts(change), change.table_entries
    if facts is None or delta is None:
        return ""
    labels = {(table.container, table.table): table.key_label for table in delta.tables}
    parts: list[str] = []
    left = ROW_SAMPLE
    for kind in _KINDS:
        rows = [row for row in delta.changes if row.kind == kind]
        if rows:
            parts.append(_moved(kind, rows, left, labels, delta))
            left = max(0, left - len(rows))
    if facts.printed_before:
        parts.append(_printed_before(facts.printed_before, delta.count("added")))
    if facts.outside_words:
        parts.append(_OUTSIDE)
    return " ".join([*parts, *_not_compared(delta, labels), _SOURCE])


def _moved(
    kind: EntryKind, rows: Sequence[EntryChange], left: int, labels: _Labels, delta: EntryDelta
) -> str:
    """One kind's sentence: how many rows, then the first `left` of them by name."""
    count, tables = len(rows), len({_place(row) for row in rows})
    table, has, it = ("The table", "has", "it") if tables == 1 else ("The tables", "have", "they")
    if kind == "added":
        new = "a row" if count == 1 else f"{count} rows"
        lead = f"{table} now {has} {new} {it} did not have before"
    elif kind == "amended":
        lead = f"{_counted(count, 'row reads', 'rows read')} differently"
    else:
        word = _key_word(rows, labels)
        under = f"a row under this {word}" if count == 1 else f"rows under these {count} {word}s"
        lead = f"{table} no longer {has} {under}"
    named = rows[:left]
    if not named:
        return f"{lead}."
    more = f"; and {count - len(named)} more" if count > len(named) else ""
    several = len({_place(row) for row in delta.changes}) > 1
    return f"{lead}: {_listed(named, labels, several=several)}{more}."


def _listed(rows: Iterable[EntryChange], labels: _Labels, *, several: bool) -> str:
    """The rows by name; where the change's rows sit in several tables, each group says which."""
    named: list[str] = []
    last: _Place | None = None
    for row in rows:
        place = _place(row)
        where = f"in {place[0].human}, table {place[1]}: " if several and place != last else ""
        named.append(where + _row_name(row, labels.get(place)))
        last = place
    return "; ".join(named)


def _row_name(row: EntryChange, label: str | None) -> str:
    """`Entry 61, "Name", CAS 1-2-3`, or the name alone where the table is keyed by name."""
    entry = row.after or row.before
    name = _quoted_name(entry) if entry is not None else ""
    if label is None:
        return name or _quoted(row.key)
    identifier = _one_identifier(entry, row.key) if entry is not None else ""
    return ", ".join(part for part in (f"{label} {row.key}", name, identifier) if part)


def _quoted_name(entry: TableEntry) -> str:
    """The stored name, marked as cut also where its cell goes on past that first line."""
    if not entry.name or not entry.name.strip():
        return ""
    return _quoted(entry.name, goes_on=_goes_on(entry.name, entry))


def _goes_on(name: str, entry: TableEntry) -> bool:
    """Whether the cell the name was read from holds more; a leading number may precede it."""
    for cells in entry.rows:
        for cell in cells:
            first, _, rest = (cell or "").strip().partition("\n")
            if first.rstrip().endswith(name.strip()):
                return bool(rest.strip())
    return False


def _quoted(text: str, *, goes_on: bool = False) -> str:
    line = " ".join(text.split())
    if len(line) > NAME_LIMIT:
        line, goes_on = line[:NAME_LIMIT].rstrip(), True
    return f'"{line}{CUT if goes_on else ""}"'


def _one_identifier(entry: TableEntry, key: str) -> str:
    """One identifier, from the first scheme that has exactly one, so that none is picked."""
    values: defaultdict[str, list[str]] = defaultdict(list)
    for identifier in entry.identifiers:
        if identifier.value != key:
            values[identifier.scheme].append(identifier.value)
    return next(
        (
            f"{scheme.upper()} {found[0]}"
            for scheme, found in sorted(values.items())
            if len(found) == 1
        ),
        "",
    )


def _printed_before(seen: int, added: int) -> str:
    if added == 1:
        return "An identifier of the added row was already printed in the earlier text."
    return (
        f"For {seen} of the {added} added rows, an identifier was already printed in the "
        "earlier text."
    )


def _not_compared(delta: EntryDelta, labels: _Labels) -> list[str]:
    """What the diff left out, counted on the side that has more of it."""
    before, after = delta.gaps_before, delta.gaps_after
    unkeyed = max(before.unkeyed_rows, after.unkeyed_rows)
    unread = max(before.unrecognised_tables, after.unrecognised_tables)
    unpaired = len(delta.unpaired)
    parts: list[str] = []
    if unkeyed:
        own, was = ("its", "was") if unkeyed == 1 else ("their", "were")
        parts.append(
            f"{_counted(unkeyed, 'row', 'rows')} without a number or name of {own} own {was} "
            "not compared."
        )
    if unpaired:
        word, was = _key_word(delta.unpaired, labels), "was" if unpaired == 1 else "were"
        parts.append(
            f"{_counted(unpaired, word, f'{word}s')} printed a different number of times {was} "
            "not compared."
        )
    if unread:
        parts.append(f"{_counted(unread, 'table was', 'tables were')} not read.")
    return parts


def _key_word(rows: Iterable[EntryChange | KeyRef], labels: _Labels) -> str:
    """What the rows are keyed by; `name` as soon as one table has no numbers."""
    return "number" if all(labels.get(_place(row)) is not None for row in rows) else "name"


def _place(row: EntryChange | KeyRef) -> _Place:
    return row.container, row.table


def _counted(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"
