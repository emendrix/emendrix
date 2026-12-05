"""Which stored date a "since" question compares, and the test a row passes, for both tools.

`changes_since` and `changes_to` ask one question of a row: is its date on or after `since`, or
is its event newer than a watermark. The date is read by `basis`:

- `version_date`, the default with `since`: the consolidation date the row's version id carries
  (`emendrix_record.versions.version_date`), else the row's `in_force`, else its event's
  `updated_on`, so a row whose version id carries no date is compared rather than dropped;
- `updated_on`, the default with a watermark: the event's latest store or repair;
- `detected_on`: when the run saw the event;
- `in_force`: the change's in-force date; a row without one is left out.

A watermark is a position in `updated_on` dates and stays one, so it is read with that basis
only. None of these dates is a legal application date. `admitted` selects one act's rows by
that test for both tools, and each tool orders them by its own key.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Final, Literal

from pydantic import Field

from emendrix_mcp.rows import ChangeRow, Links, rows_of
from emendrix_mcp.watermark import Watermark
from emendrix_record.models import ActIndex, EventRow
from emendrix_record.versions import version_date

__all__ = [
    "BASIS_ANSWERED",
    "BASIS_HELP",
    "Basis",
    "BasisArg",
    "SinceArg",
    "SinceWatermarkArg",
    "admitted",
    "effective_basis",
    "passes",
    "row_date",
    "window_words",
]

Basis = Literal["version_date", "updated_on", "detected_on", "in_force"]

BASIS_ANSWERED: Final = (
    "Which stored date was compared: the one asked for, else `version_date` with `since` and "
    "`updated_on` with a watermark."
)

BASIS_HELP: Final = (
    "Which stored date to compare: `version_date` (the default with `since`: the "
    "consolidation date the version id ends in, else the row's `in_force`, else the event's "
    "`updated_on`; not an application date), `updated_on` (the default with a watermark: when "
    "the record stored the event or last repaired it), `detected_on` (when the run saw the "
    "event) or `in_force` (rows without one are left out)."
)

BasisArg = Annotated[Basis | None, Field(description=BASIS_HELP)]
SinceArg = Annotated[
    date | None, Field(description="The earliest date, YYYY-MM-DD; or `since_watermark`.")
]
SinceWatermarkArg = Annotated[
    str | None, Field(description="A `watermark` an earlier answer returned, unchanged.")
]


def effective_basis(basis: Basis | None, since: date | None) -> Basis:
    """`basis` as given, else `version_date` for a date and `updated_on` for a watermark."""
    if basis is not None:
        return basis
    return "version_date" if since is not None else "updated_on"


def row_date(basis: Basis, event: EventRow, row: ChangeRow) -> date | None:
    """The date `basis` reads for `row` of `event`; null only for `in_force` without one."""
    if basis == "version_date":
        return version_date(event.to_version) or row.row.in_force or event.updated_on
    if basis == "in_force":
        return row.row.in_force
    return event.detected_on if basis == "detected_on" else event.updated_on


def passes(
    basis: Basis, event: EventRow, row: ChangeRow, since: date | None, mark: Watermark | None
) -> date | None:
    """The row's date when it is on or after `since`, or its event newer than `mark`; else null."""
    when = row_date(basis, event, row)
    if when is None:
        return None
    if mark is not None:
        return when if mark.admits(event.updated_on, row.event) else None
    return when if since is not None and when >= since else None


def admitted(
    index: ActIndex,
    links: Links,
    since: date | None,
    mark: Watermark | None,
    basis: Basis,
    include_disputed: bool,
) -> list[tuple[date, int, ChangeRow]]:
    """Each row of `index` that passes, with its date and its event's position, in index order;
    a disputed row only when `include_disputed`."""
    events = {event.to_version: event for event in index.events}
    position = {version: n for n, version in enumerate(events)}
    kept: list[tuple[date, int, ChangeRow]] = []
    for row in rows_of(index, links):
        version = row.row.version
        when = passes(basis, events[version], row, since, mark)
        if when is None or (row.row.disputed and not include_disputed):
            continue
        kept.append((when, position[version], row))
    return kept


def window_words(basis: Basis, since: date | None, watermark: str) -> str:
    """The window in words, naming the basis actually compared; `watermark` when no date was."""
    return watermark if since is None else f"`{basis}` on or after {since}"
