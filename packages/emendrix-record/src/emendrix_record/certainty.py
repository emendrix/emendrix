"""How certain the record is about one stored change, as a label over its stored statuses.

The level is a projection of what the pipeline stored on the row: its text sides, its
`disputed` flag, its `dispute_reason` and the three signals' statuses. It is never a
probability, never a score and is never shown as a percentage, and it never overrides what was
stored: a row stored undisputed is never called disputed here. The first rule that holds wins:

1. `textless`: no text is stored on either side and the dispute reason is a `textless_` one;
2. `disputed`: the row is stored disputed;
3. `single_source`: exactly one signal observed the change and none was absent;
4. `agreed`: anything else, and the row carries no sentence.

Each level but `agreed` carries one fixed sentence a relay should repeat.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final, Literal

from emendrix_record.models import ProvisionRow

__all__ = ["IN_FORCE_MISSING", "SAY", "CertaintyLevel", "in_force_note", "level", "say"]

CertaintyLevel = Literal["agreed", "single_source", "disputed", "textless"]

SAY: Final[Mapping[CertaintyLevel, str | None]] = {
    "textless": "A source names a change here but no text was compared; do not describe what "
    "changed.",
    "disputed": "The sources disagree about this change; report it as disputed, with its reason.",
    "single_source": "Only one source could read this change; no other source confirms or "
    "contradicts it.",
    "agreed": None,
}
"""The sentence each level carries, to be repeated wherever the row is relayed."""

IN_FORCE_MISSING: Final = "no in-force date is stored for this change"


def level(row: ProvisionRow) -> CertaintyLevel:
    """The certainty level of a stored row, by the first rule that holds."""
    if row.text == "none" and (row.dispute_reason or "").startswith("textless_"):
        return "textless"
    if row.disputed:
        return "disputed"
    statuses = (
        row.signals.structural_diff,
        row.signals.corpus_metadata,
        row.signals.instruction_parse,
    )
    if statuses.count("observed") == 1 and "absent" not in statuses:
        return "single_source"
    return "agreed"


def say(row: ProvisionRow) -> str | None:
    """The sentence to repeat with the row, or `None` for an agreed one."""
    return SAY[level(row)]


def in_force_note(row: ProvisionRow) -> str | None:
    """`IN_FORCE_MISSING` when the row stores no in-force date, else `None`."""
    return IN_FORCE_MISSING if row.in_force is None else None
