"""Changes with moved table rows for the tests: real ones cut from the record, and invented ones.

The real ones are written by `scripts/validation/row_cases.py`, which says where they come from.
The invented ones hold words like `alpha` and numbers like `c-10`, so nothing here reads as law.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

from emendrix.core import (
    ActId,
    Change,
    ChangeType,
    EntryChange,
    EntryDelta,
    EntryGaps,
    EntryTable,
    Identifier,
    KeyRef,
    ProvisionLocation,
    ProvisionRef,
    ProvisionText,
    TableEntry,
    VersionId,
)

ROW_CASES_DIR = Path(__file__).resolve().parent / "fixtures" / "row_cases"

REFUSED = (
    "02008R1272-20191201_AN-VI",
    "02009R1223-20210617_AN-II",
    "02009R1223-20160812_AN-III",
)
"""A removed row's number is still printed in the later text."""

HANDED_OVER = "02006R1907-20140822_AN-XVII"
"""An added row is printed inside another entry's rows, and is read as holding the rest of them."""

PITCH = "02008R1272-20200101_AN-VI"
ADDED_ENTRY = "02006R1907-20120605_AN-XVII"
TEXT_OUTSIDE = "02009R1223-20160812_AN-V"
PRINTED_BEFORE = "02009R1223-20150416_AN-V"
SHOWN = (PITCH, ADDED_ENTRY, TEXT_OUTSIDE, PRINTED_BEFORE)

UNIT = ProvisionLocation.parse("AN I")


def row_case(name: str) -> Change:
    path = ROW_CASES_DIR / f"{name}.json"
    return Change.model_validate(json.loads(path.read_text("utf-8"))["change"])


def toy_entry(
    key: str,
    cell: str,
    *,
    ids: Iterable[tuple[str, str]] = (),
    name: str | None = None,
    at: tuple[ProvisionLocation, int] = (UNIT, 1),
) -> TableEntry:
    """A one-row entry of two cells, the key and `cell`; the name is the cell's first line."""
    return TableEntry(
        unit=UNIT,
        container=at[0],
        table=at[1],
        key=key,
        rows=((key, cell),),
        identifiers=tuple(Identifier(scheme=scheme, value=value) for scheme, value in ids),
        name=cell.split("\n")[0] if name is None else name,
    )


def toy_move(before: TableEntry | None, after: TableEntry | None) -> EntryChange:
    """Added, removed or amended, by which sides there are."""
    side = after or before
    assert side is not None and side.key is not None
    return EntryChange(
        kind="added" if before is None else "removed" if after is None else "amended",
        container=side.container,
        table=side.table,
        key=side.key,
        before=before,
        after=after,
    )


def toy_change(
    *moves: EntryChange,
    before: str = "",
    after: str = "",
    labels: Iterable[tuple[tuple[ProvisionLocation, int], str | None]] = (((UNIT, 1), "Entry"),),
    unpaired: int = 0,
    gaps_before: EntryGaps | None = None,
    gaps_after: EntryGaps | None = None,
) -> Change:
    """A modified unit whose texts are its moved rows, with `before` and `after` round them."""
    tables = tuple(
        EntryTable(unit=UNIT, container=container, table=table, key_label=label)
        for (container, table), label in labels
    )
    return Change(
        change_type=ChangeType.MODIFIED,
        provision=ProvisionRef(
            act=ActId(corpus="toy", key="garden-rules"),
            version=VersionId("v2"),
            location=UNIT,
        ),
        before=_text(before, (move.before for move in moves)),
        after=_text(after, (move.after for move in moves)),
        table_entries=EntryDelta(
            tables=tables,
            changes=moves,
            unpaired=tuple(
                KeyRef(container=UNIT, table=1, key=f"u{number}") for number in range(unpaired)
            ),
            gaps_before=gaps_before or EntryGaps(),
            gaps_after=gaps_after or EntryGaps(),
        ),
    )


def _text(words: str, entries: Iterable[TableEntry | None]) -> ProvisionText:
    rows = (row for entry in entries if entry is not None for row in entry.rows)
    lines = [f"table {words}", *(" ".join(cell or "" for cell in row) for row in rows)]
    return ProvisionText("\n".join(lines))
