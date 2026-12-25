"""What an instruction quotes: the provisions in its quoted text, by their own identifiers.

EU drafting writes "the following Article is inserted:" and leaves the number to the quoted
markup, so an insertion is located from here and not from its clause.
"""

from __future__ import annotations

from typing import Final
from xml.etree.ElementTree import Element

from emendrix.core import LocationCode, ProvisionLocation
from emendrix.eu.formex.amending import quoted_location
from emendrix.eu.formex.locations import annex_segment
from emendrix.eu.instructions.targets import Target
from emendrix.eu.packages import FormexPackage
from emendrix.eu.xml_ import NOT_WELL_FORMED, fromstring

__all__ = ["CLAUSE_SKIPPED", "hosted", "one_article", "quoted_articles", "quoted_locations"]

CLAUSE_SKIPPED: Final = frozenset({"NO.P", "LIST", "QUOT.S", "TI.ART", "STI.ART"})
"""Excluded from a clause: its heading, its enumerator, its sub-instructions, and the text it
quotes. The heading carries the amending article's own number, and the reference grammar keeps
only the first coordinate at each depth, so a heading left in speaks before the instruction does."""

_QUOTED_TAGS: Final = frozenset({"ARTICLE", "PARAG", "INCL.ELEMENT"})


def quoted_locations(node: Element, package: FormexPackage) -> tuple[ProvisionLocation, ...]:
    """The identifiers of what this instruction quotes, outermost quotation first."""
    found: list[ProvisionLocation] = []
    for element in _quoted_elements(node):
        location = (
            _included_annex(element, package)
            if element.tag == "INCL.ELEMENT"
            else quoted_location(element)
        )
        if location is not None:
            found.append(location)
    return tuple(found)


def quoted_articles(
    node: Element, package: FormexPackage, targets: tuple[Target, ...]
) -> tuple[ProvisionLocation, ...]:
    """The whole articles this instruction quotes and its clause does not name.

    `32021R2117` replaces "Article 172a" by a text that holds Article 172b as well.
    """
    return tuple(
        location
        for location in dict.fromkeys(quoted_locations(node, package))
        if location.depth == 1
        and location.segments[0].code is LocationCode.AR
        and not any(target.covers(location) for target in targets)
    )


def _included_annex(element: Element, package: FormexPackage) -> ProvisionLocation | None:
    """`<INCL.ELEMENT FILEREF="…003601.fmx.xml">`: the annex the act ships as its own member.

    *"the following Annex is added:"* quotes by reference rather than inline, so the
    identifier `AN XIV` is in the referenced document's title (verified 2026-08-06 on
    `32026R1744`). A reference that resolves to nothing readable yields `None`, including
    a member the hardened parser declines to expand, which is unreadable in the same sense.
    """
    member = package.member(element.get("FILEREF") or "")
    if member is None:
        return None
    try:
        document = fromstring(member.data)
    except NOT_WELL_FORMED:
        return None
    segment = annex_segment(document)
    if segment is None:
        return None
    code, value = segment
    return ProvisionLocation.parse(f"{code} {value}")


def _quoted_elements(node: Element) -> list[Element]:
    """Outermost quoted provisions this instruction holds, sub-lists excluded.

    An item quotes inside its own `P`; anything larger read as one instruction, anywhere in it.
    """
    found: list[Element] = []

    def walk(element: Element, quoted: bool) -> None:
        for child in element:
            if child.tag == "LIST":
                continue
            inside = quoted or child.tag == "QUOT.S"
            if inside and child.tag in _QUOTED_TAGS:
                found.append(child)
            else:
                walk(child, inside)

    for part in node.findall("P") if node.tag == "NP" else (node,):
        walk(part, False)
    return found


def one_article(targets: tuple[Target, ...]) -> ProvisionLocation | None:
    """The one article an instruction is about, or `None` when it names several or none."""
    units = {target.location.top_level for target in targets}
    if len(units) != 1 or any(target.through is not None for target in targets):
        return None
    (unit,) = units
    return unit if unit.segments[0].code is LocationCode.AR else None


def hosted(quoted: ProvisionLocation, host: ProvisionLocation | None) -> ProvisionLocation:
    """`quoted` in the article its instruction names, when it is a paragraph.

    The quoted paragraph's own identifier can carry a mistyped article: point 24 of `32024R1183`
    inserts into Article 26 and marks the text as Article 24. A quoted article stands for itself.
    """
    if host is None or quoted.depth == 1 or quoted.segments[0].code is not LocationCode.AR:
        return quoted
    return ProvisionLocation(segments=(*host.segments, *quoted.segments[1:]))
