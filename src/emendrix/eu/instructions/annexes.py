"""Annex instructions: which annex a clause means, the amended act's or the amending act's own.

EU drafting changes an annex by pointing at one of the amending act's own: *"Annex I is amended in
accordance with Annex I to this Regulation"* (`32011R0286`). An **own annex** is never a target. It
is opened for one thing only: the whole annexes it adds or replaces (*"the Annexes set out in
Annex II hereto are added"*, `32011R0513`). The instructions below a whole annex are not read.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Final
from xml.etree.ElementTree import Element

from emendrix.core import ChangeType, LocationCode, ProvisionLocation
from emendrix.eu.formex.locations import title_of
from emendrix.eu.instructions.effect import prose
from emendrix.eu.instructions.quotations import CLAUSE_SKIPPED, quoted_locations
from emendrix.eu.instructions.targets import Target, read_targets
from emendrix.eu.packages import FormexPackage

__all__ = [
    "DELEGATION",
    "delegated_targets",
    "names_annexes_only",
    "new_annexes",
    "whole_annexes",
    "without_own_annexes",
]

DELEGATION: Final = re.compile(r"\b(?:is|are)\s+(?:hereby\s+)?amended\b", re.IGNORECASE)
"""The bare verb. *"is amended as follows"* has to be ruled out before this is tried."""

_NUMBERS: Final = (
    r"[IVXLCDM]+[a-z]?\b(?:(?:\s*,\s*and\s+|\s*,\s*|\s+and\s+|\s+to\s+)[IVXLCDM]+[a-z]?\b)*"
)
"""One annex numeral or a list of them, in capitals only, so that "Annex is" holds none."""

_LEAD: Final = (
    r"(?:,?\s*(?:respectively,?\s+)?"
    r"(?:in accordance with|as (?:set out|indicated) in|set out in)\s+)?"
    r"(?:points?\s+\([^A-Z]*?\bof\s+)?"  # "points (2) and (3) of Annex II to this Regulation"
)

_OWN: Final = re.compile(
    rf"{_LEAD}(?:the\s+)?(?P<annexes>[Aa]nnex(?:es)?(?:\s+{_NUMBERS})?)\s+"
    r"(?:to this (?:Delegated |Implementing )?Regulation|hereto)\b"
)

_SET_OUT: Final = re.compile(rf"\bset out in Annex(?:es)?\s+(?>{_NUMBERS})(?!\s+to\s+[A-Z])")
"""An own annex written without "to this Regulation", as `32009R0790` does in points on Annex VI."""

_SENTENCE: Final = re.compile(r"[.;:]\s+(?=[A-Z])")

_NEW: Final = (
    # "the text set out in Annex II to this Regulation is added as Annex III"
    re.compile(rf"\b(?:added|inserted)\s+as\s+(?P<annexes>Annex(?:es)?\s+{_NUMBERS})"),
    # "new Annexes V, VI and VII are added", "A new Annex Ia is inserted"
    re.compile(rf"\b[Nn]ew\s+(?P<annexes>Annex(?:es)?\s+{_NUMBERS})"),
    # "Annex VIII is added as set out in the Annex to this Regulation"
    re.compile(rf"^(?P<annexes>Annex(?:es)?\s+{_NUMBERS})\s+(?:is|are)\s+(?:added|inserted)\b"),
)

_UNNUMBERED: Final = re.compile(r"^the\s+annex(?:es)?\b(?!\s+to\s)", re.IGNORECASE)

_WHOLE: Final = re.compile(
    r"^(?:the\s+following\s+)?annex(?:es)?\b[^:]*?\b(?:is|are)\s+(added|inserted|replaced)\b",
    re.IGNORECASE,
)

_OWN_NUMBER: Final = re.compile(r"\bANNEX\s+([IVXLCDM]+[A-Z]?)\b")


def without_own_annexes(clause: str, context: ProvisionLocation | None) -> str:
    """`clause` with every mention of the amending act's own annexes left out.

    `context` is the provision the clause sits under. Inside one about an annex, "set out in
    Annex II" is an own annex as well.
    """
    words = _OWN.sub(" ", clause)
    if context is not None and context.segments[0].code is LocationCode.AN:
        words = _SET_OUT.sub(" ", words)
    return re.sub(r"\s+", " ", words).strip()


def delegated_targets(words: str, context: ProvisionLocation | None) -> tuple[Target, ...]:
    """What the sentence that delegates says is amended, when that is an article or an annex."""
    verb = DELEGATION.search(words)
    if verb is None:
        return ()
    subject = _SENTENCE.split(words[: verb.start()])[-1]
    return tuple(
        target
        for target in read_targets(subject, context)
        if target.location.segments[0].code in (LocationCode.AR, LocationCode.AN)
    )


def new_annexes(words: str) -> tuple[Target, ...]:
    """The annexes an insertion names as new, in words freed of the own annexes."""
    for pattern in _NEW:
        found = pattern.search(words)
        if found is not None:
            return read_targets(found["annexes"], None)
    return ()


def names_annexes_only(words: str) -> bool:
    """Whether the clause is about "the Annexes" and leaves which ones to an own annex.

    "The following Regulations are amended as set out in the Annex" (`32013R0517`) is not: what
    that annex says belongs to several acts.
    """
    return _UNNUMBERED.match(words) is not None


def whole_annexes(
    clause: str, annexes: tuple[Element, ...], package: FormexPackage
) -> tuple[tuple[ProvisionLocation, ChangeType], ...]:
    """The whole annexes that the own annexes `clause` points at say are added or replaced."""
    found: dict[ProvisionLocation, ChangeType] = {}
    for annex in _pointed_at(clause, annexes):
        if annex.find(".//QUOT.S//INCL.ELEMENT") is None:
            continue
        for host in annex.iter():
            if host.tag not in ("CONTENTS", "NP"):
                continue
            order = _WHOLE.match(prose(host, skipped=CLAUSE_SKIPPED))
            if order is None:
                continue
            replaced = order[1].lower() == "replaced"
            kind = ChangeType.MODIFIED if replaced else ChangeType.INSERTED
            for location in quoted_locations(host, package):
                if location.segments[0].code is LocationCode.AN:
                    found.setdefault(location, kind)
    return tuple(found.items())


def _pointed_at(clause: str, annexes: tuple[Element, ...]) -> Iterator[Element]:
    """The own annexes `clause` names: by number, or the unnumbered one when it gives none."""
    numbers = [_own_number(annex) for annex in annexes]
    for matched in _OWN.finditer(clause):
        named = read_targets(matched["annexes"], None)
        if not named:
            yield from (annex for annex, number in zip(annexes, numbers, strict=True) if not number)
        for target in named:
            first, last = target.location, target.through or target.location
            starts = [at for at, number in enumerate(numbers) if number == _numeral(first)]
            ends = [at for at, number in enumerate(numbers) if number == _numeral(last)]
            if starts and ends:
                yield from annexes[starts[0] : ends[-1] + 1]


def _numeral(location: ProvisionLocation) -> str:
    return (location.segments[0].value or "").upper()


def _own_number(annex: Element) -> str | None:
    found = _OWN_NUMBER.search(title_of(annex, "TITLE/TI", "TITLE").upper())
    return None if found is None else found[1]
