"""Which provisions a clause orders changed: every one it names, and only those it orders.

A clause also mentions provisions it does not change (*"the words 'Article 12' are replaced"*),
so its target is read from the words that come before the quotation and the verb. A plural
*"Articles 30, 31 and 32"* is one target for each member. The grammar of a single reference is
`eu/references.py`.
"""

from __future__ import annotations

import re
from typing import Final

from pydantic import BaseModel, ConfigDict

from emendrix.core import LocationCode, LocationSegment, ProvisionLocation
from emendrix.eu.references import DIVISIONS, TOP_LEVEL, read_range, reference_segments, resolve

__all__ = ["Target", "inside_unit", "read_targets", "target_words"]


class Target(BaseModel):
    """One provision a clause orders changed, or the two ends of one range of them."""

    model_config = ConfigDict(frozen=True)

    location: ProvisionLocation
    through: ProvisionLocation | None = None

    @property
    def names_unit(self) -> bool:
        """Whether this is a whole article or annex, rather than a place inside one."""
        return self.location.depth == 1 and self.location.segments[0].code in TOP_LEVEL

    @property
    def names_article(self) -> bool:
        """Whether this is a whole article."""
        return self.names_unit and self.location.segments[0].code is LocationCode.AR

    def covers(self, unit: ProvisionLocation) -> bool:
        """Whether the clause names `unit`, on its own or between the ends of a range."""
        first = self.location.top_level
        if self.through is None:
            return unit == first
        same = unit.segments[0].code == first.segments[0].code
        return same and first.sort_key <= unit.sort_key <= self.through.sort_key


_CUTS: Final = (
    # "in points (i) and (j), the words …", "in Article 3, the reference to Articles 5 to 9 …"
    re.compile(r"\bthe\s+(?:words?|terms?|references?|phrase|expression)\b", re.IGNORECASE),
    # "Article 5 is replaced by the text in …"
    re.compile(r"\b(?:is|are)\s+(?:replaced|deleted)\b", re.IGNORECASE),
)
"""Where a clause stops saying what is changed, in the order the cuts are made."""

_PLACE: Final = re.compile(
    r"\b(?:articles?|annex(?:es)?|appendix|parts?|titles?|chapters?|(?:sub-?)?sections?"
    r"|(?:sub)?paragraphs?|points?|indents?|headings?|sentences?|introductory)\b",
    re.IGNORECASE,
)
"""A provision or a place inside one. A cut with none before it would leave no target to read."""

_FIRST_UNIT: Final = re.compile(
    r"\b(articles?|annex(?:es)?|appendix)\s+(?=\d|(?-i:[IVXLCDM]))", re.IGNORECASE
)

_PLURALS: Final = {"articles": LocationCode.AR, "annexes": LocationCode.AN}

_MEMBER: Final = {
    LocationCode.AR: re.compile(r"(?P<unit>\d+[a-z]*)\b(?:\s*\((?P<paragraph>\d+[a-z]*)\))?"),
    LocationCode.AN: re.compile(r"(?P<unit>[IVXLCDM]+[a-z]?)\b"),
}

_AND: Final = r"\s*(?:,\s*and\b|,|\band\b)\s*"

_NEXT: Final = {
    # "Articles 14, 15, 16 and 21, Article 22(2), and Articles 23, 24 and 26"
    LocationCode.AR: re.compile(rf"{_AND}(?:[Aa]rticles?\s+)?(?=\d)"),
    LocationCode.AN: re.compile(rf"{_AND}(?:[Aa]nnex(?:es)?\s+)?(?=[IVXLCDM]+[a-z]?\b)"),
}

_TO: Final = re.compile(r"\s+to\s+")

_UNFOLLOWED: Final = re.compile(r"\s*(?:,\s*and\b|,|\band\b|\bto\b)?\s*[\d(]")
"""The list goes on in a form not read here, as in "Articles 26 and 27, Article 28(1) and (2)"."""


_INSIDE: Final = re.compile(r"\b(?:in|from|of|to)\s+(?:the\s+)?$", re.IGNORECASE)


def target_words(clause: str) -> str:
    """The part of `clause` that says what is changed, or all of it when no cut leaves a place."""
    for cut in _CUTS:
        found = cut.search(clause)
        if found is not None and _PLACE.search(clause, 0, found.start()) is not None:
            clause = clause[: found.start()]
    return clause


def inside_unit(clause: str) -> bool:
    """Whether `clause` is about something in an article or annex, not about the whole of it.

    "In Annex II, the entry 1427 is deleted" is, and "Annex II is deleted" is not. A clause that
    names no unit takes it from the item it sits under, so what it orders is inside that unit.
    """
    words = target_words(clause)
    unit = _FIRST_UNIT.search(words)
    return unit is None or _INSIDE.search(words, 0, unit.start()) is not None


def read_targets(clause: str, context: ProvisionLocation | None) -> tuple[Target, ...]:
    """Every provision `clause` orders changed, read inside `context`. Empty when it names none.

    A list that cannot be followed to its end is read by its first member, never in part.
    """
    words = target_words(clause)
    listed = _listed(words)
    if listed:
        return listed
    location = resolve(words, context)
    if location is None:
        return ()
    first, through = read_range(words, location)
    unit, *rest = first.segments
    if unit.code is LocationCode.AR:
        # "in Part V, Chapter III, containing Article 226": the division it sits in.
        rest = [segment for segment in rest if segment.code not in DIVISIONS]
        first = ProvisionLocation(segments=(unit, *rest))
    return (Target(location=first, through=through),)


def _listed(words: str) -> tuple[Target, ...]:
    """The members of the plural list `words` opens with, or nothing when there is none."""
    head = _FIRST_UNIT.search(words)
    code = None if head is None else _PLURALS.get(head[1].lower())
    if head is None or code is None:
        return ()
    found: list[tuple[LocationSegment, str | None, ProvisionLocation | None]] = []
    at = head.end()
    while (member := _MEMBER[code].match(words, at)) is not None:
        at = member.end()
        paragraph = member.groupdict().get("paragraph")
        through = None
        to = _TO.match(words, at)
        last = None if to is None else _MEMBER[code].match(words, to.end())
        if last is not None:
            if paragraph or last.groupdict().get("paragraph"):
                return ()
            through = ProvisionLocation(segments=(LocationSegment(code=code, value=last["unit"]),))
            at = last.end()
        unit = LocationSegment(code=code, value=member["unit"])
        found.append((unit, paragraph, through))
        following = _NEXT[code].match(words, at)
        if following is None:
            break
        at = following.end()
    if _UNFOLLOWED.match(words, at) or (len(found) == 1 and found[0][2] is None):
        return ()
    shared = _shared(code, f"{words[: head.start()]} ; {words[at:]}")
    return tuple(
        Target(location=_member(unit, paragraph, shared), through=through)
        for unit, paragraph, through in found
    )


def _shared(code: LocationCode, beside: str) -> tuple[LocationSegment, ...]:
    """The coordinates named beside a list, which belong to every member.

    None are read when another article or annex is named there too, since they may be its own.
    """
    segments = reference_segments(beside)
    if any(segment.code in TOP_LEVEL for segment in segments):
        return ()
    dropped = DIVISIONS if code is LocationCode.AR else frozenset[LocationCode]()
    return tuple(segment for segment in segments if segment.code not in dropped)


def _member(
    unit: LocationSegment, paragraph: str | None, shared: tuple[LocationSegment, ...]
) -> ProvisionLocation:
    if paragraph is None:
        return ProvisionLocation(segments=(unit, *shared))
    own = LocationSegment(code=LocationCode.PA, value=paragraph)
    deeper = (segment for segment in shared if segment.code is not LocationCode.PA)
    return ProvisionLocation(segments=(unit, own, *deeper))
