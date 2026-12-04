"""The usage intake's body, and the two readings the page is built from.

A row's name arrives already normalised by the server that counted it; the intake validates it
and never normalises it again, so a client that sends a bad name is refused rather than merged.
"""

from __future__ import annotations

from datetime import date
from typing import Final, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

__all__ = ["MAX_COUNT", "MAX_ROWS", "NAME_PATTERN", "ToolUsage", "UsageBatch", "UsageRow", "Week"]

MAX_ROWS: Final = 500
MAX_COUNT: Final = 100_000
NAME_PATTERN: Final = r"^[a-z0-9._-]{1,40}$"


class UsageRow(BaseModel):
    """Requests of one kind, name and outcome a surface answered on one UTC day."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    day: date
    surface: Literal["mcp"]
    kind: Literal["tool", "client", "request"]
    name: str = Field(pattern=NAME_PATTERN)
    outcome: Literal["answered", "empty", "error", "limited"]
    count: int = Field(ge=1, le=MAX_COUNT)

    @model_validator(mode="after")
    def _client_rows_are_answered(self) -> Self:
        if self.kind == "client" and self.outcome != "answered":
            raise ValueError("a client row counts opened sessions, whose outcome is answered")
        return self

    @model_validator(mode="after")
    def _request_rows_are_limited(self) -> Self:
        if self.kind == "request" and self.outcome != "limited":
            raise ValueError("a request row counts refused requests, whose outcome is limited")
        return self


class UsageBatch(BaseModel):
    """One flush of the counter: at most `MAX_ROWS` rows."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    rows: tuple[UsageRow, ...] = Field(max_length=MAX_ROWS)


class Week(BaseModel):
    """One ISO week's tool calls by outcome, the refused requests that were not tool calls, and
    how many distinct client names opened a session."""

    model_config = ConfigDict(frozen=True)

    starting: date
    answered: int = 0
    empty: int = 0
    error: int = 0
    limited: int = 0
    refused_requests: int = 0
    clients: int = 0

    @property
    def calls(self) -> int:
        """Every tool call counted that week, whatever its outcome."""
        return self.answered + self.empty + self.error + self.limited


class ToolUsage(BaseModel):
    """One tool's calls over a window, by outcome."""

    model_config = ConfigDict(frozen=True)

    name: str
    answered: int = 0
    empty: int = 0
    error: int = 0
    limited: int = 0

    @property
    def calls(self) -> int:
        """Every call of the tool counted, whatever its outcome."""
        return self.answered + self.empty + self.error + self.limited
