"""Which articles and annexes a consolidation says were only corrected, not amended.

A consolidated document wraps every edit it carries in two marks, and the opening one names the
act behind the edit. A corrigendum is named like the act it corrects, with a number:

    <?CLG.MDFO ID="O1" ACTION="REPLACED" ... ACTIVE.DOC="32019R0876R(11)" ACTIVE.LOC="..."?>

The marks of two versions are compared, and a unit counts when every mark new to it names a
corrigendum. A mark that names no act, or one in a form not read here, is not a corrigendum, so
it keeps the unit out: silence about a unit is safer than the wrong reason for its change.

These marks come from the same file as the text comparison, so they are never a signal
(`marks.py`).
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator, Mapping
from typing import Final
from xml.etree.ElementTree import Element

from emendrix.core import ProvisionLocation
from emendrix.eu.formex.documents import documents_of, marked_documents
from emendrix.eu.formex.locations import INLINE
from emendrix.eu.formex.marks import Mark, act_key, is_instruction, marks_in, printed_location
from emendrix.eu.formex.model import CoverageCounter
from emendrix.eu.formex.text import SKIPPED_SUBTREES
from emendrix.eu.packages import FormexPackage

__all__ = ["UnitMarks", "corrected_units", "unit_marks"]

UnitMarks = Mapping[ProvisionLocation, Counter[Mark]]
"""Every edit marked in or around each top-level unit of one version."""

_UNIT_TAGS: Final = frozenset({"ARTICLE", "CONS.ANNEX", "ANNEX"})
_CORRIGENDUM: Final = re.compile(r"(\w+)R\((\d+)\)")


def unit_marks(package: FormexPackage) -> UnitMarks:
    """The marks of every unit of `package` that has any, a unit printed twice counted together."""
    found: dict[ProvisionLocation, Counter[Mark]] = {}
    for document in documents_of(marked_documents(package, CoverageCounter())):
        for unit, marks in _units(document, {}):
            location = printed_location(unit) if marks else None
            if location is not None:
                found.setdefault(location, Counter()).update(marks)
    return found


def corrected_units(
    before: UnitMarks, after: UnitMarks
) -> dict[ProvisionLocation, tuple[str, ...]]:
    """The units whose new marks all name a corrigendum, with the corrigenda they name."""
    corrected: dict[ProvisionLocation, tuple[str, ...]] = {}
    for unit, marks in after.items():
        new = marks - before.get(unit, Counter())
        named = {_corrigendum(mark.act) for mark in new}
        if named and None not in named:
            corrected[unit] = tuple(sorted(name for name in named if name is not None))
    return corrected


def _corrigendum(act: str | None) -> str | None:
    """`32019R0876R(11)` as it is, `306R1907R(01)` as `32006R1907R(01)`, any other act `None`."""
    matched = None if act is None else _CORRIGENDUM.fullmatch(act)
    corrected = None if matched is None else act_key(matched[1])
    return None if matched is None or corrected is None else f"{corrected}R({matched[2]})"


def _units(element: Element, opened: dict[str, Mark]) -> Iterator[tuple[Element, list[Mark]]]:
    """Every top-level unit with the marks around it and in it. `opened` is what is still open."""
    for child in element:
        if child.tag in _UNIT_TAGS:
            around = list(opened.values())
            yield child, around + marks_in(child, opened)
        elif is_instruction(child):
            marks_in(child, opened)
        elif child.tag not in INLINE | SKIPPED_SUBTREES:
            yield from _units(child, opened)
