"""Where the instructions of an amending article stand when it opens no list of its own."""

from __future__ import annotations

from xml.etree.ElementTree import Element

from emendrix.eu.formex.locations import decode_identifier
from emendrix.eu.instructions.clauses import AMEND, clause_of, targets_of, verb_of
from emendrix.eu.instructions.divisions import read_divisions

__all__ = ["instructing", "numbered_hosts"]


def numbered_hosts(article: Element) -> list[tuple[Element, Element]]:
    """The numbered paragraphs whose own lead-in opens an instruction list, with that alinea.

    The lead-in is required because the next paragraph may list what is *not* amended:
    `32017R0625` Article 164(2) lists provisions that "shall continue to apply".
    """
    return [
        (paragraph, alinea)
        for paragraph in article.findall("PARAG")
        for alinea in paragraph.findall("ALINEA")
        if alinea.find("LIST") is not None and verb_of(clause_of(alinea)) == AMEND
    ]


def instructing(article: Element, source: str) -> list[tuple[Element, str]]:
    """What to read as one instruction in an article without a list, and where it stands.

    The article whole, because the text it quotes can stand in the alinea after its instruction.
    Only where two alineas or more each order a change to something they name are they read apart.
    """
    alineas = [(alinea, source) for alinea in article.findall("ALINEA")]
    for paragraph in article.findall("PARAG"):
        number = decode_identifier(paragraph.get("IDENTIFIER")) or "?"
        alineas.extend((alinea, f"{source}({number})") for alinea in paragraph.findall("ALINEA"))
    ordering = [
        alinea
        for alinea, _ in alineas
        if verb_of(clause := clause_of(alinea)) is not None
        and (targets_of(clause, None) or read_divisions(clause, None))
    ]
    return alineas if len(ordering) > 1 else [(article, source)]
