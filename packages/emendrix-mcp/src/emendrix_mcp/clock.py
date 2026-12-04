"""The one place the server reads a clock, and the clock every test stands still on.

The time decides two things only: whether a client address has used up its rate window, and on
which UTC day a request is counted. No answer depends on it: every date in an answer comes from
the record. Everything that needs the time is handed a `Clock`, so a test can step forward
without sleeping, and `SystemClock` holds the member's only clock reads.
"""

from __future__ import annotations

import time
from datetime import UTC, date, datetime
from typing import Protocol

__all__ = ["Clock", "FixedClock", "SystemClock"]


class Clock(Protocol):
    """Where the time comes from."""

    def monotonic(self) -> float:
        """Seconds on a clock that never steps backwards, for measuring intervals only."""
        ...

    def today(self) -> date:
        """The current day in UTC, the finest time a count is kept at."""
        ...


class SystemClock:
    """The process's own clocks."""

    def monotonic(self) -> float:
        return time.monotonic()

    def today(self) -> date:
        return datetime.now(UTC).date()


class FixedClock:
    """A clock that stands still until it is told to move, for tests."""

    def __init__(self, day: date) -> None:
        self._day = day
        self._elapsed = 0.0

    def monotonic(self) -> float:
        return self._elapsed

    def today(self) -> date:
        return self._day

    def advance(self, seconds: float) -> None:
        """Move the monotonic clock forward; a clock that went backwards would not be one."""
        if seconds < 0:
            raise ValueError("a clock only moves forward")
        self._elapsed += seconds

    def turn(self, day: date) -> None:
        """Stand on another UTC day."""
        self._day = day
