"""The search API's query parameters, read by hand, and its refusals, answered as JSON.

Every parameter arrives as the string the client sent and is read here, so a refusal is one
sentence naming the parameter, with the disclaimer, rather than a framework's error document.
A refusal never echoes the value it refused.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from typing import Final

from fastapi import Request
from fastapi.responses import JSONResponse, Response

from emendrix_service import DISCLAIMER
from emendrix_service.search.querylog import LOGGED_CHARS

__all__ = [
    "MAX_DIGITS",
    "SECTOR_CHARS",
    "Refused",
    "answer_refusal",
    "bounded",
    "choice",
    "iso_date",
    "optional",
    "optional_short",
    "required",
    "required_query",
]

MAX_DIGITS: Final = 9
"""Longer than any offset a page of results reaches; a longer number is refused unread."""

SECTOR_CHARS: Final = 64
"""Longer than any watchlist's domain; a longer sector is refused unread."""


class Refused(Exception):
    """A request the API will not answer: its status, one sentence why, and any headers."""

    def __init__(self, status: int, reason: str, headers: Mapping[str, str] | None = None) -> None:
        super().__init__(reason)
        self.status = status
        self.reason = reason
        self.headers = dict(headers or {})


async def answer_refusal(request: Request, error: Exception) -> Response:
    """The JSON answer to a `Refused`."""
    if not isinstance(error, Refused):
        raise error
    return JSONResponse(
        {"error": error.reason, "disclaimer": DISCLAIMER},
        status_code=error.status,
        headers=error.headers,
    )


def _invalid(reason: str) -> Refused:
    return Refused(422, reason)


def optional(value: str | None) -> str | None:
    """`value` with its surrounding whitespace removed; `None` when nothing is left."""
    if value is None:
        return None
    return value.strip() or None


def optional_short(name: str, value: str | None, most: int) -> str | None:
    """`value` stripped, as `optional` reads it, refused when longer than `most` characters."""
    found = optional(value)
    if found is not None and len(found) > most:
        raise _invalid(f"{name} must be at most {most} characters")
    return found


def required(name: str, value: str | None) -> str:
    """`value` stripped, refused when it is missing or blank."""
    found = optional(value)
    if found is None:
        raise _invalid(f"{name} is required")
    return found


def required_query(value: str | None) -> str:
    """The query with its whitespace collapsed: 1 to 200 characters, else refused."""
    collapsed = " ".join((value or "").split())
    if not collapsed or len(collapsed) > LOGGED_CHARS:
        raise _invalid(f"q is required, from 1 to {LOGGED_CHARS} characters")
    return collapsed


def bounded(name: str, value: str | None, low: int, high: int | None, default: int) -> int:
    """A whole number from `low` to `high` (no upper bound when `None`), else refused."""
    found = optional(value)
    if found is None:
        return default
    within = f"from {low} to {high}" if high is not None else f"of at least {low}"
    if not (found.isascii() and found.isdigit()) or len(found) > MAX_DIGITS:
        raise _invalid(f"{name} must be a whole number {within}")
    number = int(found)
    if number < low or (high is not None and number > high):
        raise _invalid(f"{name} must be a whole number {within}")
    return number


def choice[T: str](name: str, value: str | None, allowed: tuple[T, ...]) -> T:
    """One of `allowed`, the first when not given, else refused."""
    found = optional(value)
    if found is None:
        return allowed[0]
    for option in allowed:
        if found == option:
            return option
    raise _invalid(f"{name} must be one of {', '.join(allowed)}")


def iso_date(name: str, value: str | None) -> date | None:
    """A date written `YYYY-MM-DD`, else refused; `None` when not given."""
    found = optional(value)
    if found is None:
        return None
    try:
        if len(found) != 10:
            raise ValueError(found)
        return date.fromisoformat(found)
    except ValueError:
        raise _invalid(f"{name} must be a date written YYYY-MM-DD") from None
