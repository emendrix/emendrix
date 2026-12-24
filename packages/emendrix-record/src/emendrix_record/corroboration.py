"""What the three signals said over one whole event, as its payload stores it.

A reader's own models of the payload's `corroboration`, kept beside `payload.py` for the reason
that module states: they carry what a reader hands over and default every field an older document
lacks.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["Agreement", "Corroboration", "Disagreement", "SignalUnits"]

_FROZEN = ConfigDict(frozen=True)


class SignalUnits(BaseModel):
    """One signal's verdict over the event: the top-level units it named."""

    model_config = _FROZEN

    signal: str = Field(description="Which signal.")
    available: bool = Field(default=True, description="Whether the signal could be read.")
    units: tuple[str, ...] = Field(default=(), description="Top-level units it named.")
    note: str | None = Field(default=None, description="Its stored note, if any.")


class Agreement(BaseModel):
    """How far two signals agree over one event, as the payload stores it."""

    model_config = _FROZEN

    left: str = Field(description="One signal.")
    right: str = Field(description="The signal it is compared against.")
    left_units: int = Field(ge=0, description="Units `left` names.")
    right_units: int = Field(ge=0, description="Units `right` names.")
    shared: int = Field(ge=0, description="Units both name.")
    precision: float = Field(ge=0.0, le=1.0, description="Share of `left`'s units `right` names.")
    recall: float = Field(ge=0.0, le=1.0, description="Share of `right`'s units `left` names.")
    kind_mismatches: int = Field(default=0, ge=0, description="Shared units of differing kind.")
    group_confirmed: int = Field(default=0, ge=0, description="Named via a division; not scored.")


class Disagreement(BaseModel):
    """One unit the signals do not agree about, as the payload states it."""

    model_config = _FROZEN

    unit: str = Field(description="The top-level unit.")
    reason: str = Field(description="The stored reason.")
    observed_by: tuple[str, ...] = Field(default=(), description="Signals that named it.")
    absent_from: tuple[str, ...] = Field(default=(), description="Signals that did not.")


class Corroboration(BaseModel):
    """What the three signals said over the whole event."""

    model_config = _FROZEN

    signals: tuple[SignalUnits, ...] = Field(default=(), description="Each signal's units.")
    agreements: tuple[Agreement, ...] = Field(default=(), description="Pairwise agreement.")
    disagreements: tuple[Disagreement, ...] = Field(default=(), description="Units in dispute.")
    metadata_only_units: tuple[str, ...] = Field(default=(), description="Metadata-only units.")
    instruction_only_units: tuple[str, ...] = Field(
        default=(), description="Instruction-only units."
    )
    group_only_units: tuple[str, ...] = Field(
        default=(), description="Unchanged in the text, named only through a division."
    )
