"""CELLAR location codes read as the units the Formex markup names.

The modification annotations of a branch notice key a change by a location code, and five
shapes of that code do not name the unit the structural diff keys the same provision by:

- a dotted article, `AR 3.1`, which is Article 3 with a sub-provision written into its number;
- an annex numbered in Arabic, `AN 4`, which legacy notices write where the markup and the newer
  notices write `AN IV`;
- an article named inside a longer code, `CHA III AR 15` or `SECTION 3 A 277 P 5`;
- a range of articles, `AR 495i-495v`;
- a container or a recital, `CHA III`, `PRT 2`, `TIT XI`, `CONSID 5` or a bare `AN`, which names
  no article or annex at all.

The first three are notations and are rewritten to the markup's spelling. The last two are not a
unit of change and are returned as a `RangeKey` or a `ContainerKey`, for the caller to count as a
coverage gap rather than claim. An Arabic annex number outside the converter's range is returned
as an `UnconvertedAnnex` and counted the same way, never guessed at.

A sub-provision tail rides along unchanged (`AR 3.1 PA 2` is `AR 3 PA 2`), except that a `P`
after an article inside a longer code is written `PA`: at the head of a code `P` is a part.
`unit_code` is pure and idempotent, so it can be applied to the
raw notice value as it is read and again to a location already stored in a published claim.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from enum import StrEnum
from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from emendrix.core import ProvisionLocation, normalize_location
from emendrix.core.location_codes import is_known_code

__all__ = [
    "ROMAN_LIMIT",
    "CodeGap",
    "ContainerKey",
    "ContainerKind",
    "RangeKey",
    "UnconvertedAnnex",
    "gap_note",
    "lettered_article",
    "roman",
    "unit_code",
]

ROMAN_LIMIT: Final = 50
"""The largest annex number converted; a larger one is counted as a gap, not guessed at."""


class ContainerKind(StrEnum):
    """A CELLAR head code that names a container or a recital, never an article or an annex."""

    PART = "PRT"
    CHAPTER = "CHA"
    TITLE = "TIT"
    SUBTITLE = "TIS"
    SECTION = "SCT"
    SECTION_LONG = "SECTION"
    P = "P"
    RECITAL = "CONSID"
    UNNUMBERED_ANNEX = "AN"


# Every head code found keying a modification annotation in the 446 entries of the published
# changelog on 2026-10-08 that names neither an article nor an annex. A bare `AN` is the annexes
# as a whole and is matched only when it carries no number.
_CONTAINERS: Final = frozenset(kind.value for kind in ContainerKind) - {"AN"}


class ContainerKey(BaseModel):
    """A location that names a container or a recital: counted, never a unit of change."""

    model_config = ConfigDict(frozen=True)

    kind: ContainerKind = Field(description="The container the head code names.")
    raw: str = Field(description="The normalised location as the corpus wrote it.")


class RangeKey(BaseModel):
    """A range of articles: which ones it covers is the act's own order, not arithmetic."""

    model_config = ConfigDict(frozen=True)

    first: str = Field(description="The number of the article the range starts at.")
    last: str = Field(description="The number of the article the range ends at, inclusive.")
    raw: str = Field(description="The normalised location as the corpus wrote it.")


class UnconvertedAnnex(BaseModel):
    """An annex numbered in Arabic beyond `ROMAN_LIMIT`: counted, never guessed at."""

    model_config = ConfigDict(frozen=True)

    raw: str = Field(description="The normalised location as the corpus wrote it.")


CodeGap = ContainerKey | RangeKey | UnconvertedAnnex
"""A location code that names no unit of change, for the caller to count."""

_DOTTED: Final = re.compile(r"^(\d+[a-z]*)\.\d")
_ARTICLE_NUMBER: Final = re.compile(r"^\d+[a-z]*(?:\.\d.*)?$")
_RANGE: Final = re.compile(r"^(\d+[a-z]*)-(\d+[a-z]*)$")
_LATIN_SUFFIX: Final = re.compile(r"^AR (\d+) (BI|TR|QT|QQ|SX)(?= |$)")
_LETTERS: Final = {"BI": "a", "TR": "b", "QT": "c", "QQ": "d", "SX": "e"}
_ARABIC: Final = re.compile(r"^\d+$")
_NUMERALS: Final = (
    (50, "L"),
    (40, "XL"),
    (10, "X"),
    (9, "IX"),
    (5, "V"),
    (4, "IV"),
    (1, "I"),
)


def roman(number: int) -> str | None:
    """`4` is `IV`; `None` outside 1 to `ROMAN_LIMIT`, where this reader does not convert."""
    if not 1 <= number <= ROMAN_LIMIT:
        return None
    digits: list[str] = []
    for value, numeral in _NUMERALS:
        while number >= value:
            digits.append(numeral)
            number -= value
    return "".join(digits)


def unit_code(raw: str) -> str | CodeGap:
    """The location in the markup's spelling, or the gap it is when it names no unit.

    `AR 3.1` is `AR 3`, `AN 4` is `AN IV`, `CHA III AR 15` is `AR 15`, and every other unit comes
    back normalised and otherwise as written. `CHA III` is a `ContainerKey`, `AR 495i-495v` a
    `RangeKey` and `AN 51` an `UnconvertedAnnex`.
    """
    location = normalize_location(raw)
    if location.partition(" ")[0] in _CONTAINERS:
        location = _article_inside(location) or location
    tokens = location.split()
    if not tokens:
        return location
    head = tokens[0]
    value = tokens[1] if len(tokens) > 1 and not is_known_code(tokens[1]) else None
    tail = tokens[2:] if value is not None else tokens[1:]
    if head in _CONTAINERS or (head == "AN" and value is None):
        return ContainerKey(kind=ContainerKind(head), raw=location)
    if value is None:
        return location
    if head == "AR" and (span := _RANGE.match(value)):
        return RangeKey(first=span.group(1), last=span.group(2), raw=location)
    if head == "AR" and (dotted := _DOTTED.match(value)):
        return " ".join(("AR", dotted.group(1), *tail))
    if head == "AN" and _ARABIC.match(value):
        numeral = roman(int(value))
        if numeral is None:
            return UnconvertedAnnex(raw=location)
        return " ".join(("AN", numeral, *tail))
    return location


def _article_inside(location: str) -> str | None:
    """The article a longer code names, with its tail, or `None` when it names none."""
    segments = ProvisionLocation.parse(location).segments
    for index, segment in enumerate(segments):
        number = segment.value
        if str(segment.code) in {"AR", "A"} and number and _ARTICLE_NUMBER.match(number):
            tail = (
                f"PA {step.value}" if str(step.code) == "P" and step.value else str(step)
                for step in segments[index + 1 :]
            )
            return " ".join((f"AR {number}", *tail))
    return None


def lettered_article(location: str) -> str | None:
    """`AR 22 BI TIT` as `AR 22a TIT`, or `None` when no Latin suffix follows the number.

    A reading to check, not a rewriting: some of these codes name an article no version of the
    act holds, so whether it applies is a question for the act's own text.
    """
    if (found := _LATIN_SUFFIX.match(location)) is None:
        return None
    return f"AR {found[1]}{_LETTERS[found[2]]}{location[found.end() :]}"


def gap_note(note: str | None, gaps: Iterable[CodeGap | None]) -> str | None:
    """`note`, extended by how many annotations of a window named no unit, when any did."""
    found = tuple(gap for gap in gaps if gap is not None)
    containers = sum(isinstance(gap, ContainerKey) for gap in found)
    clauses = [note] if note else []
    if containers:
        clauses.append(
            f"{containers} annotations named a part, chapter, title or recital "
            "and are not counted as units"
        )
    if ranges := sum(isinstance(gap, RangeKey) for gap in found):
        clauses.append(
            f"{ranges} annotations named a range of articles this reader could not resolve"
        )
    if unconverted := sum(isinstance(gap, UnconvertedAnnex) for gap in found):
        clauses.append(f"{unconverted} annotations named an annex by a number not converted")
    return "; ".join(clauses) if found else note
