"""A dated statement that writes out every point it defers, read to all of them.

A third module beside `effect.py` and `final_provisions.py`, and not more of either: both are
at the package's size cap, and what this reads is a grammar rather than a rule. The rule it
serves is in `final_provisions.py`, which calls this first and falls back to its own reading
unchanged when this answers nothing.

The shape, read verbatim out of `32021R2117` Article 6 on 2026-09-05:

    Article 1, points (8)(d)(i), (8)(d)(iii), (10)(a)(ii) and (38), shall apply from
    <DATE ISO="20210101">1 January 2021</DATE>.

`eu/references.py` keeps the first coordinate at each nesting depth, which is right for an
instruction clause pointing at one provision and wrong here: this statement names four, and
reading it as `AR 1 PO 8` alone defers one of them and leaves the reader with a doubt about
the whole article. So the subject of the statement is parsed as a list, strictly, and the
coordinates it yields are folded by `effect.marker_segment`, the one notion of what an
enumerator is that this package has.

**A list is shorter than what it names.** In *"point (6)(b) and (c)"* the `(c)` is under point
6, and in *"point 33, points (a) and (b)"* both letters are under point 33, so an enumerator that
starts with a letter is placed beside or below the one before it. A range of points is written
out: these are the amending act's own points, and it holds no inserted ones. An enumerator that
could be a letter or a Roman numeral, and a range between two of those, is refused.

**Strict means the whole subject or nothing.** Every fragment must parse, nothing may be left
over, and a statement carrying a range of articles, a second act
(*"as regards Article 104a of Regulation (EU) No 575/2013"*), a description
(*"containing the provisions on own funds"*) or a list written elsewhere
(*"The following points of Article 1 … :"*) parses as nothing at all. The caller then doubts
it exactly as it did before this module existed. Over-scoping deletes a true claim and
under-scoping leaves one where it already is, so the failure direction is the refusal.
"""

from __future__ import annotations

import re
from typing import Final

from emendrix.core import LocationCode, LocationSegment, ProvisionLocation
from emendrix.eu.instructions.effect import marker_segment

__all__ = ["names_more_than", "read_enumerated"]

type _Path = tuple[LocationSegment, ...]

_LEAD_IN: Final = re.compile(
    r"\s*(?:however|additionally|moreover|furthermore|in addition)\s*,\s*", re.IGNORECASE
)
"""A connective the drafting opens the sentence with. It says nothing about a coordinate."""

_UNIT: Final = re.compile(
    r"\s*(?:(?P<article>Articles?)\s+(?P<art>\d+[a-z]?)"
    r"|(?P<annex>Annex(?:es)?)\s+(?P<an>(?-i:[IVXLCDM]+)|\d+[a-z]?))\b",
    re.IGNORECASE,
)
"""A top-level unit of the *amending* act, spelled as `eu/references.py` spells the same one."""

_POINTS: Final = re.compile(r"\s*points?\s+", re.IGNORECASE)
_MARKER: Final = r"\(\s*[0-9A-Za-z]{1,4}\s*\)"
_PATH: Final = re.compile(rf"\s*(?:\d{{1,4}}(?!\w)|{_MARKER})(?:\s*{_MARKER})*")
"""`(8)(d)(i)` or `10(a)`: a point and the enumerators under it, with nothing between."""

_TO: Final = re.compile(r"\s*to\s+", re.IGNORECASE)
_ENUMERATOR: Final = re.compile(r"[0-9A-Za-z]+")
_NUMERALS: Final = ("i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii")
_SEPARATOR: Final = re.compile(r"\s*(?:,\s*(?:and\s+)?|and\s+)", re.IGNORECASE)
_COMMA: Final = re.compile(r"\s*,\s*")
_OF: Final = re.compile(r"\s*of\s+", re.IGNORECASE)
_OF_THIS_ACT: Final = re.compile(
    r"\s*of\s+this\s+(?:amending\s+)?(?:Regulation|Directive|Decision)\b", re.IGNORECASE
)
"""The act naming itself. Anything else after `of` is a second act and refuses the read."""

_END: Final = re.compile(r"\s*,?\s*$")

_COORDINATE: Final = re.compile(
    r"\((?-i:[0-9a-z]{1,4})\)"
    r"|\b(?:articles?|annex(?:es)?|appendix|part|section|paragraph|point)\s+"
    r"(?-i:\d|[IVXLCDM]+\b|[A-Z]\b)"
    r"|\bthe\s+\w+\s+(?:paragraph|subparagraph|indent)\b",
    re.IGNORECASE,
)
"""One step of a coordinate as prose writes it. `(EU)` is not one, being in capitals."""


def names_more_than(statement: str, where: ProvisionLocation) -> bool:
    """True where `statement` writes more coordinates, or a deeper one, than `where` holds."""
    return sum(1 for _ in _COORDINATE.finditer(statement)) > where.depth


def read_enumerated(subject: str) -> tuple[ProvisionLocation, ...] | None:
    """Every coordinate `subject` names, or `None` where it does not name them all explicitly.

    `subject` is the dated statement's words up to its deferral phrase, quoted text already
    excluded. `None` is the answer to anything this grammar does not cover in full, which is
    the caller's signal to read the statement the way it read it before.
    """
    scanner = _Scanner(subject)
    found = scanner.subject()
    return None if found is None else tuple(dict.fromkeys(found))


class _Scanner:
    """A cursor over the subject. Every rule either advances it or leaves it where it was."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.at = 0

    def subject(self) -> list[ProvisionLocation] | None:
        """`fragment (separator fragment)*`, and every character of the subject consumed."""
        self._take(_LEAD_IN)
        found = self._fragment()
        if found is None:
            return None
        while True:
            mark = self.at
            if not self._take(_SEPARATOR):
                break
            more = self._fragment()
            if more is None:
                self.at = mark
                break
            found.extend(more)
        return found if self._take(_END) else None

    def _fragment(self) -> list[ProvisionLocation] | None:
        """One unit and the points listed under it, in either order the drafting writes them."""
        return self._unit_first() or self._points_first()

    def _unit_first(self) -> list[ProvisionLocation] | None:
        """`Article 1, point (7)(g), and points (11) to (14)`."""
        mark = self.at
        unit = self._unit()
        items = self._points() if unit is not None and self._take(_COMMA) else None
        if unit is None or items is None:
            self.at = mark
            return None
        while True:
            mark = self.at
            separator = self._take(_SEPARATOR)
            if separator is None:
                break
            # "and points (2) and (3) of Annex I" is a fragment of its own, about another unit.
            after = self.at
            own = self._points_first()
            self.at = after
            *earlier, last = items[-1]
            nests = separator[0].strip() == "," and not earlier
            more = self._points(last, nests=nests) if own is None else None
            if more is None:
                self.at = mark
                break
            if more[0][0][: len(last)] == last:
                # "point 33, points (a) and (b)" is those two, and not all of point 33.
                items.pop()
            items.extend(more)
        return [ProvisionLocation(segments=(unit, *path)) for item in items for path in item]

    def _points_first(self) -> list[ProvisionLocation] | None:
        """`points (2) and (3) of Article 63`."""
        mark = self.at
        items = self._points()
        unit = self._unit() if items is not None and self._take(_OF) else None
        if items is None or unit is None:
            self.at = mark
            return None
        self._take(_OF_THIS_ACT)
        return [ProvisionLocation(segments=(unit, *path)) for item in items for path in item]

    def _unit(self) -> LocationSegment | None:
        matched = self._take(_UNIT)
        if matched is None:
            return None
        if matched["article"]:
            return LocationSegment(code=LocationCode.AR, value=matched["art"].lower())
        return LocationSegment(code=LocationCode.AN, value=matched["an"].upper())

    def _points(
        self, last: _Path | None = None, *, nests: bool = False
    ) -> list[list[_Path]] | None:
        """The list after the word `point(s)`: one item a member, and a range is one item.

        `last` is the path written before that word, and `nests` says the word may open a list
        under it.
        """
        if not self._take(_POINTS):
            return None
        first = self._item(last, nests=nests)
        if first is None:
            return None
        found = [first]
        while True:
            mark = self.at
            if not self._take(_SEPARATOR):
                break
            more = self._item(found[-1][-1])
            if more is None:
                self.at = mark
                break
            found.append(more)
        return found

    def _item(self, last: _Path | None, *, nests: bool = False) -> list[_Path] | None:
        """One path, or every path of the range it opens."""
        written = self._path()
        if written is None:
            return None
        path = written if last is None else _placed(written, last, nests=nests)
        if path is None or not self._take(_TO):
            return None if path is None else [path]
        end = self._path()
        return None if end is None or len(end) != 1 else _written_out(path, end[0])

    def _path(self) -> _Path | None:
        """`(8)(d)(i)` → `PO 8 PTA (d) PTA (i)`, in the spelling the instruction walk writes."""
        mark = self.at
        matched = self._take(_PATH)
        if matched is None:
            return None
        segments: list[LocationSegment] = []
        for marker in _ENUMERATOR.findall(matched[0]):
            segment = marker_segment(marker)
            if segment is None:
                self.at = mark
                return None
            segments.append(segment)
        return tuple(segments)

    def _take(self, pattern: re.Pattern[str]) -> re.Match[str] | None:
        matched = pattern.match(self.text, self.at)
        if matched is None:
            return None
        self.at = matched.end()
        return matched


def _bare(segment: LocationSegment) -> str:
    return (segment.value or "").strip("()")


def _numbered(segment: LocationSegment) -> bool:
    return _bare(segment)[:1].isdigit()


def _placed(written: _Path, last: _Path, *, nests: bool) -> _Path | None:
    """`written` in full, read after `last`, or `None` where it could stand in two places."""
    *stem, tail = last
    if _numbered(written[0]):
        return None if any(_numbered(segment) for segment in last[1:]) else written
    if _numbered(tail):
        return (*last, *written) if nests and not stem else None
    first = _bare(written[0])
    if not stem or _numbered(stem[-1]):
        mixed = first in _NUMERALS and len(first) > 1 and _bare(tail) not in _NUMERALS
        return None if mixed else (*stem, *written)
    if first not in _NUMERALS:
        return (*stem[:-1], *written)
    # After "(h)(ii)", an "(i)" is the letter after h or a numeral out of order.
    if _bare(tail) not in _NUMERALS or _NUMERALS.index(first) <= _NUMERALS.index(_bare(tail)):
        return None
    follows = len(first) == 1 and ord(first) == ord(_bare(stem[-1])[-1]) + 1
    return None if follows else (*stem, *written)


def _written_out(path: _Path, end: LocationSegment) -> list[_Path] | None:
    """Every member of a range of numbered points, or of points lettered with one letter."""
    *stem, start = path
    first, last = _bare(start), _bare(end)
    if first.isdigit() and last.isdigit():
        if stem:
            return None
        names = [str(number) for number in range(int(first), int(last) + 1)]
    else:
        lettered = len(first) == len(last) == 1 and first.isalpha() and last.isalpha()
        numerals = first in _NUMERALS and last in _NUMERALS
        if not lettered or numerals or (stem and not _numbered(stem[-1])):
            return None
        names = [f"({chr(code)})" for code in range(ord(first), ord(last) + 1)]
    if len(names) < 2:
        return None
    return [(*stem, LocationSegment(code=start.code, value=name)) for name in names]
