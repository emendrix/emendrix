"""What a row's `same_letters` and `corrected_by` mean, one plain sentence each.

The site prints the same sentences, and a test in the `emendrix` suite holds this copy equal to
the site's. Neither says the edit has no effect, because neither fact shows that.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

__all__ = ["CORRECTED", "SAME_LETTERS", "edit_notes"]

SAME_LETTERS: Final = (
    "Only punctuation, symbols, spacing or capitals differ. A sign or a decimal point can "
    "still matter."
)
CORRECTED: Final = (
    "The consolidated text marks every new edit here as a correction ({names}), not as an "
    "amendment."
)


def edit_notes(same_letters: bool, corrected_by: Sequence[str]) -> tuple[str, ...]:
    """The sentences that hold for one row, in a fixed order; empty for an ordinary change."""
    notes = [SAME_LETTERS] if same_letters else []
    if corrected_by:
        notes.append(CORRECTED.format(names=", ".join(corrected_by)))
    return tuple(notes)
