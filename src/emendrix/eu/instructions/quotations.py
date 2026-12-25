"""What an instruction quotes: the provisions in its quoted text, by their own identifiers.

EU drafting writes "the following Article is inserted:" and leaves the number to the quoted
markup, so an insertion is located from here and not from its clause.
"""

from __future__ import annotations

from typing import Final
from xml.etree.ElementTree import Element

from emendrix.core import ProvisionLocation
from emendrix.eu.formex.amending import quoted_location
from emendrix.eu.formex.locations import annex_segment
from emendrix.eu.packages import FormexPackage
from emendrix.eu.xml_ import NOT_WELL_FORMED, fromstring

__all__ = ["quoted_locations"]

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

    An item quotes inside its own `P`; an article that is one instruction, inside its alineas.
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

    for part in (node,) if node.tag == "ARTICLE" else node.findall("P"):
        walk(part, False)
    return found
