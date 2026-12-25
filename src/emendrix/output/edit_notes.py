"""What a change's `same_letters` and `corrected_by` mean, one plain sentence each.

Said wherever a change is shown, by the changelog, the pages and the feeds alike. Neither
sentence says the edit has no effect, because neither fact shows that.
"""

from __future__ import annotations

from typing import Final

from emendrix.core import Change

__all__ = ["CORRECTED", "SAME_LETTERS", "edit_notes"]

SAME_LETTERS: Final = (
    "Only punctuation, symbols, spacing or capitals differ. A sign or a decimal point can "
    "still matter."
)
CORRECTED: Final = (
    "The consolidated text marks every new edit here as a correction ({names}), not as an "
    "amendment."
)


def edit_notes(change: Change) -> tuple[str, ...]:
    """The sentences that hold for `change`, in a fixed order; empty for an ordinary change."""
    notes = [SAME_LETTERS] if change.same_letters else []
    if change.corrected_by:
        notes.append(CORRECTED.format(names=", ".join(change.corrected_by)))
    return tuple(notes)
