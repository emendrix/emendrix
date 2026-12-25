"""An act's outline: its articles and annexes in order, and the divisions each article sits in.

The provision tree forgets parts, titles, chapters and sections on purpose, because the unit of
change is the article (`locations.py`). The modification metadata and amending acts still name
them ("Chapter III is deleted", "Articles 15 to 21 are replaced"), and only the act's own
structure says which articles such a name covers. The outline is read beside the tree, so no
location or stored text depends on it.

A name that cannot be resolved to one division, or to one run of units, answers `None`. A heading
that cannot be read is counted, and nothing resolves through it.

A source file can close a title too early and leave its later chapters beside it in the part. Such
a chapter is put back when its number carries on from the title's last one, and each is counted.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator
from enum import StrEnum
from string import ascii_lowercase
from typing import Final
from xml.etree.ElementTree import Element

from pydantic import BaseModel, ConfigDict

from emendrix.core import LocationCode, LocationSegment, ProvisionLocation, roman_value
from emendrix.eu.formex.documents import ANNEX_TAGS, act_documents, documents_of
from emendrix.eu.formex.locations import INLINE, annex_segment, article_value, title_of
from emendrix.eu.formex.model import CoverageCounter
from emendrix.eu.formex.text import SKIPPED_SUBTREES
from emendrix.eu.packages import FormexPackage

__all__ = [
    "ActOutline",
    "DivisionKind",
    "DivisionStep",
    "OutlineUnit",
    "Outlines",
    "between",
    "division_number",
    "members_of",
    "outline_of",
]


class DivisionKind(StrEnum):
    """The five words an act's divisions are headed with."""

    PART = "part"
    TITLE = "title"
    CHAPTER = "chapter"
    SECTION = "section"
    SUBSECTION = "subsection"


class DivisionStep(BaseModel):
    """One division, as its heading names it: `CHAPTER Va` is a chapter numbered `5a`."""

    model_config = ConfigDict(frozen=True)

    kind: DivisionKind
    number: str
    """In the form `division_number` gives, whichever numerals the source used."""


DivisionPath = tuple[DivisionStep | None, ...]


class OutlineUnit(BaseModel):
    """One top-level unit and the divisions around it, outermost first. An annex has none."""

    model_config = ConfigDict(frozen=True)

    unit: ProvisionLocation
    path: DivisionPath = ()
    """`None` stands for a division whose heading could not be read."""


class ActOutline(BaseModel):
    """Every top-level unit of one version, in document order, as often as it is printed."""

    model_config = ConfigDict(frozen=True)

    units: tuple[OutlineUnit, ...] = ()
    unread_headings: tuple[tuple[str, int], ...] = ()
    """Each division heading that could not be read, and how many divisions carry it."""
    rejoined_chapters: int = 0
    """Chapters printed beside the title they carry on from, and read as inside it."""


class Outlines(BaseModel):
    """The outlines of the two versions a change lies between. `None` is a text not available."""

    model_config = ConfigDict(frozen=True)

    before: ActOutline | None = None
    after: ActOutline | None = None


_HEADING: Final = re.compile(r"(PART|TITLE|CHAPTER|SECTION|SUB-?SECTION)\s+(.+)", re.IGNORECASE)
_WORDS: Final = (
    *("ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX"),
    *("SEVEN", "EIGHT", "NINE", "TEN", "ELEVEN", "TWELVE"),
)
_WORD_NUMBER: Final = re.compile(rf"({'|'.join(_WORDS)})(?:\s+([A-Z]))?", re.IGNORECASE)
_ARABIC_NUMBER: Final = re.compile(r"([1-9][0-9]*)([A-Za-z]?)")
_ROMAN_NUMBER: Final = re.compile(r"([IVXLCDM]+)([A-Za-z])")


def division_number(raw: str) -> str | None:
    """`Va`, `VA` and `5a` are `5a`, `SEVEN A` is `7a`; `None` for anything else.

    Capitals that are a Roman numeral as a whole are read as one: `XC` is 90, never `10c`.
    """
    text = raw.strip()
    if word := _WORD_NUMBER.fullmatch(text):
        return f"{_WORDS.index(word[1].upper()) + 1}{(word[2] or '').lower()}"
    if arabic := _ARABIC_NUMBER.fullmatch(text):
        return f"{arabic[1]}{arabic[2].lower()}"
    if (whole := roman_value(text)) is not None:
        return str(whole)
    suffixed = _ROMAN_NUMBER.fullmatch(text)
    value = None if suffixed is None else roman_value(suffixed[1])
    return None if suffixed is None or value is None else f"{value}{suffixed[2].lower()}"


def outline_of(package: FormexPackage) -> ActOutline:
    """One version's outline. Its units are the parser's top-level units, in the same order."""
    unread: Counter[str] = Counter()
    rejoined: list[DivisionStep] = []
    units = tuple(
        unit
        for document in documents_of(act_documents(package, CoverageCounter()))
        for unit in _units(document, (), unread, rejoined)
    )
    return ActOutline(
        units=units,
        unread_headings=tuple(sorted(unread.items())),
        rejoined_chapters=len(rejoined),
    )


def members_of(
    outline: ActOutline, path: tuple[DivisionStep, ...]
) -> tuple[ProvisionLocation, ...] | None:
    """The articles under the one division `path` names, or `None` when it is not exactly one.

    `path` may leave outer divisions out: it names every division whose own step is the last one
    and whose enclosing divisions include the others, in order. A division inside an unread one
    is never the answer, because two neighbours of that kind can carry the same path.
    """
    if not path:
        return None
    found: list[DivisionPath] = []
    previous: DivisionPath = ()
    for item in outline.units:
        for depth in range(1, len(item.path) + 1):
            division = item.path[:depth]
            if previous[:depth] != division and _names(path, division):
                found.append(division)
        previous = item.path
    if len(found) != 1 or None in found[0]:
        return None
    held = (item.unit for item in outline.units if item.path[: len(found[0])] == found[0])
    return tuple(dict.fromkeys(held))


def between(
    outline: ActOutline, first: ProvisionLocation, last: ProvisionLocation
) -> tuple[ProvisionLocation, ...] | None:
    """The units from `first` to `last`, both included, in document order.

    `None` unless both exist, are of one kind and stand in that order.
    """
    kind = first.segments[0].code
    units = tuple(
        dict.fromkeys(item.unit for item in outline.units if item.unit.segments[0].code == kind)
    )
    if first not in units or last not in units:
        return None
    return units[units.index(first) : units.index(last) + 1] or None


def _names(path: tuple[DivisionStep, ...], division: DivisionPath) -> bool:
    """Whether `path` ends where `division` does and its other steps enclose it, in order."""
    if division[-1] != path[-1]:
        return False
    enclosing = iter(division[:-1])
    return all(step in enclosing for step in path[:-1])


def _units(
    element: Element, path: DivisionPath, unread: Counter[str], rejoined: list[DivisionStep]
) -> Iterator[OutlineUnit]:
    """The descent of `documents.unit_elements`, remembering the divisions it passes through."""
    if element.tag == "ARTICLE" or element.tag in ANNEX_TAGS:
        location = _location(element)
        if location is not None:
            yield OutlineUnit(unit=location, path=path if element.tag == "ARTICLE" else ())
        return
    in_part = bool(path) and path[-1] is not None and path[-1].kind is DivisionKind.PART
    title: DivisionStep | None = None
    last: DivisionStep | None = None
    for child in element:
        if child.tag == "DIVISION":
            step = _step(child, unread)
            inside = path
            if in_part and title is not None and step is not None and _carries_on(last, step):
                inside, last = (*path, title), step
                rejoined.append(step)
            else:
                title = step if step is not None and step.kind is DivisionKind.TITLE else None
                last = _last_chapter(child)
            yield from _units(child, (*inside, step), unread, rejoined)
        elif child.tag == "ARTICLE" or child.tag not in INLINE | SKIPPED_SUBTREES:
            yield from _units(child, path, unread, rejoined)


def _carries_on(last: DivisionStep | None, step: DivisionStep) -> bool:
    """Whether `step` is the chapter numbered next after `last`: 3 after 2, or after 2a."""
    if last is None or step.kind is not DivisionKind.CHAPTER:
        return False
    return step.number == str(int(last.number.rstrip(ascii_lowercase)) + 1)


def _last_chapter(division: Element) -> DivisionStep | None:
    """The chapter `division` directly holds last, `None` when its last division is no chapter."""
    inner = division.findall("DIVISION")
    step = _step(inner[-1], Counter()) if inner else None
    return step if step is not None and step.kind is DivisionKind.CHAPTER else None


def _location(unit: Element) -> ProvisionLocation | None:
    if unit.tag == "ARTICLE":
        code, value = LocationCode.AR, article_value(unit)
    else:
        code, value = annex_segment(unit) or (LocationCode.AN, None)
    if value is None:
        return None
    return ProvisionLocation(segments=(LocationSegment(code=code, value=value),))


def _step(division: Element, unread: Counter[str]) -> DivisionStep | None:
    """What the division's own `TI` names. Its `STI` is a subject and may open with any word."""
    heading = title_of(division, "TITLE/TI")
    matched = _HEADING.fullmatch(heading)
    number = None if matched is None else division_number(matched[2])
    if matched is None or number is None:
        unread[heading] += 1
        return None
    kind = DivisionKind(matched[1].lower().replace("-", ""))
    return DivisionStep(kind=kind, number=number)
