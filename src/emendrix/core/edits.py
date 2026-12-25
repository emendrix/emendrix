"""What kind of edit a change is, where that can be read without judging it.

Two facts sit beside a change and never move its verdict. **Same letters**: both texts hold the
same letters, digits and mathematical signs, so only capitals, spacing, punctuation or other
symbols differ. That is not "no effect": a lost decimal point, or a hyphen typed for a minus sign,
is an edit of this kind. **Corrected by**: the newer version itself puts every new edit in the
provision down to a correction of a published text, not to an amendment.

The second comes out of the same file as the text the diff compares. It explains a change and is
no witness to it, so it is attached after the signals have been merged and nothing counts it.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Mapping
from typing import TYPE_CHECKING, Final, Protocol

from emendrix.core.identifiers import ActId, VersionId
from emendrix.core.location import ProvisionLocation

if TYPE_CHECKING:  # `delta` derives its `same_letters` here
    from emendrix.core.delta import Delta

__all__ = [
    "CorrectionSource",
    "Corrections",
    "last_real_edit",
    "same_letters",
    "with_corrections",
]

Corrections = Mapping[ProvisionLocation, tuple[str, ...]]
"""Top-level unit → the corrections that alone account for its new edits, sorted."""


_MULTIPLICATION_DOT: Final = "\u00b7"
"""Punctuation to Unicode, and an operator in the formulas a provision prints."""


class CorrectionSource(Protocol):
    """Which units a newer version says were only corrected, for a corpus that marks it."""

    def corrections_for(
        self, act: ActId, from_version: VersionId, to_version: VersionId
    ) -> Corrections: ...


def same_letters(before: str | None, after: str | None) -> bool:
    """Whether two texts differ, and hold the same letters and digits in the same order.

    Letters of any script and mathematical symbols count too, so a formula that lost a Greek
    letter or an equals sign is not one of these. A superscript is not the digit it raises:
    `10²` and `102` are different texts.
    """
    if before is None or after is None or before == after:
        return False
    kept = _letters(before)
    return bool(kept) and kept == _letters(after)


def last_real_edit(before: str, after: str) -> tuple[int, int]:
    """Where the last edit to a letter, digit or mathematical sign ends, in each text.

    Read from the end backwards over what `same_letters` counts, so spacing, punctuation and
    capitals never are one. `(0, 0)` when there is no such edit. An accent stored as a separate
    character may count as an edit: that errs towards seeing one.
    """
    i, j = len(before), len(after)
    while True:
        while i and not _counts(before[i - 1]):
            i -= 1
        while j and not _counts(after[j - 1]):
            j -= 1
        if not i or not j or before[i - 1].casefold() != after[j - 1].casefold():
            return i, j
        i -= 1
        j -= 1


def _letters(text: str) -> str:
    folded = unicodedata.normalize("NFC", text).casefold()
    return "".join(filter(_counts, folded))


def _counts(character: str) -> bool:
    return (
        character.isalnum()
        or character == _MULTIPLICATION_DOT
        or unicodedata.category(character) == "Sm"
    )


def with_corrections(delta: Delta, corrections: Corrections) -> Delta:
    """`delta` with every change's `corrected_by` set from `corrections`, or cleared.

    Only a change with both texts and no amending act named by any signal is one: where a
    signal names an amendment, a correction is not all there is to say.
    """
    return delta.model_copy(
        update={
            "changes": tuple(
                change.model_copy(
                    update={
                        "corrected_by": ()
                        if change.before is None or change.after is None or change.amending_acts
                        else corrections.get(change.unit, ())
                    }
                )
                for change in delta.changes
            )
        }
    )
