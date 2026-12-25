"""What every instruction carries whatever it points at: its kind, its place and its date."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from emendrix.core import ActId, ChangeType
from emendrix.eu.instructions.effect import EffectDateSource

__all__ = ["InstructionOrder", "Window"]

type Window = tuple[date | None, date]
"""One consolidation's window, `(after, until]`, exactly as `eu/signals.py` computes it.

A value passed down from the composition root, never a clock read. `None` for the lower bound
is the act as published, where everything up to the later version belongs to the pair.
"""


class InstructionOrder(BaseModel):
    """One instruction without its target, which each kind of instruction adds."""

    model_config = ConfigDict(frozen=True)

    change_type: ChangeType | None = Field(
        description="What it orders. `None` where the act only quotes the provision's new text."
    )
    source_ref: str = Field(description="Where the instruction sits, e.g. `AR 1 (7)(a)`.")
    amended_act: ActId | None = Field(
        default=None, description="The act its instruction article names, where it names one."
    )
    effect_date: date | None = Field(
        default=None,
        description="When this instruction takes effect, read from its own act.",
    )
    effect_source: EffectDateSource = Field(
        default=EffectDateSource.UNREAD,
        description="Which of the five answers the date came from, `unread` for none.",
    )

    def claimed_in(self, window: Window | None) -> bool:
        """Whether this instruction belongs to `(after, until]`, the window's own convention.

        A record the act dated nowhere belongs to every window: the reader that could not date
        it is a counted gap, and dropping a claim on the strength of a date nobody read would
        be guessing in the one direction that loses a finding.
        """
        if window is None or self.effect_date is None:
            return True
        after, until = window
        return (after is None or after < self.effect_date) and self.effect_date <= until
