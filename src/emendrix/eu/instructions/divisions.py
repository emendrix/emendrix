"""Clauses about a part, title, chapter or section of the amended act, and the path each names.

*"in Title IV of Part Three, Chapter 1 is replaced by the following"* (`32019R0876`) names no
article, and "replaced" can mean that only the heading was. It is read as a group, which confirms a
change found in one of the division's articles and says nothing about the others. The path is only
read here. Which articles it holds comes from the amended act's own outline (`eu/places.py`).

A clause is read whole or not at all. Words left over beside the path are about something inside
the division (*"in Title III, the title of Chapter 2 is replaced"*, `32021R0168`), not all of it.
"""

from __future__ import annotations

import re
from typing import Final

from emendrix.core import ActId, ChangeType, GroupClaim, ProvisionLocation
from emendrix.eu.formex import DivisionKind, DivisionStep, Outlines, division_number
from emendrix.eu.instructions.order import InstructionOrder
from emendrix.eu.instructions.targets import target_words
from emendrix.eu.places import division_members
from emendrix.eu.references import TOP_LEVEL

__all__ = ["DivisionInstruction", "DivisionPath", "names_heading", "read_divisions"]

type DivisionPath = tuple[DivisionStep, ...]

_WHOLE: Final = frozenset({ChangeType.INSERTED, ChangeType.DELETED})


class DivisionInstruction(InstructionOrder):
    """One instruction about a whole division. It confirms the articles inside and adds none."""

    path: DivisionPath
    change_type: ChangeType

    @property
    def name(self) -> str:
        """The path in words, outermost first: `PART 3 TITLE 4 CHAPTER 1`."""
        return " ".join(f"{step.kind.value.upper()} {step.number}" for step in self.path)

    def to_group(
        self, outlines: Outlines | None, *, amending_act: ActId | None = None
    ) -> GroupClaim | None:
        """The group this is, or `None` where the outlines do not hold exactly one such division."""
        texts = Outlines() if outlines is None else outlines
        members = division_members(self.path, self.change_type, texts)
        if not members:
            return None
        return GroupClaim(
            name=self.name,
            members=members,
            change_type=self.change_type if self.change_type in _WHOLE else None,
            source=self.source_ref,
            amending_act=amending_act,
        )


_DIVISION: Final = re.compile(
    r"\b(?P<kind>(?i:part|title|chapter|sub-?section|section))s?\s+"
    r"(?P<numbers>[A-Z][a-z]+\b|(?:[IVXLCDM]+|\d+)[a-z]?\b"
    r"(?:(?:\s*,\s*and\s+|\s*,\s*|\s+and\s+)(?:[IVXLCDM]+|\d+)[a-z]?\b)*)"
)
_BETWEEN: Final = re.compile(r"\s*(?:,\s*and\b|,|\band\b)\s*")
_ORDER: Final = tuple(DivisionKind)

_UNIT: Final = re.compile(r"\b(?:articles?|annex(?:es)?|appendix|appendices)\b", re.IGNORECASE)
_HEADING: Final = re.compile(r"\b(?:the|its)\s+(?:title|heading)\b", re.IGNORECASE)
_VERB: Final = re.compile(
    r"\b(?:is|are)\s+(?:hereby\s+)?(?:replaced|deleted|inserted|added|amended)\b", re.IGNORECASE
)
# "Chapter VII of Regulation (EC) No 396/2005 is deleted." (`32014R0652`)
_ACT: Final = re.compile(r"\b(?:of|to)\s+Regulation\s+\([A-Z]+\)\s+(?:No\s+)?\d+/\d+")
_JOINING: Final = re.compile(r"\b(?:in|of)\b|[\s,]+", re.IGNORECASE)


def names_heading(clause: str) -> bool:
    """Whether `clause` is about a title or heading, which is not the division it stands over."""
    return _HEADING.search(target_words(clause)) is not None


def read_divisions(clause: str, context: ProvisionLocation | None) -> tuple[DivisionPath, ...]:
    """The path of each division `clause` is about, outermost step first. Empty when none is read.

    Inside an annex a part or section is a coordinate (*"in Annex VI, Part 3"*), so a clause that
    names an article or an annex, or sits under one, is about no division.
    """
    words = target_words(clause)
    if (verb := _VERB.search(words)) is not None:
        words = words[: verb.start()]
    if _UNIT.search(words) or (context is not None and context.segments[0].code in TOP_LEVEL):
        return ()
    words = _ACT.sub(" ", words)
    if _JOINING.sub("", _DIVISION.sub(" ", words)):
        return ()
    named: dict[DivisionKind, tuple[str, ...]] = {}
    for found in _DIVISION.finditer(words):
        kind = DivisionKind(found["kind"].lower().replace("-", ""))
        numbers = [division_number(item) for item in _BETWEEN.split(found["numbers"])]
        read = tuple(number for number in numbers if number is not None)
        if kind in named or len(read) != len(numbers):
            return ()
        named[kind] = read
    if not named:
        return ()
    *outer, inner = sorted(named, key=_ORDER.index)
    if any(len(named[kind]) > 1 for kind in outer):
        return ()
    around = tuple(DivisionStep(kind=kind, number=named[kind][0]) for kind in outer)
    return tuple((*around, DivisionStep(kind=inner, number=number)) for number in named[inner])
