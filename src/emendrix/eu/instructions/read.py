"""Reading the instruction list out of an amending act's own markup.

The pattern table, the clause extraction and the walk, and nothing else: what the records
*are* is `model.py`, which is also where the signal built out of them lives, and what the
records are scored against is `emendrix.eu.instructions` (the package docstring). What a
clause *points at* is `targets.py`, over the grammar in `eu/references.py`.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Final
from xml.etree.ElementTree import Element

from emendrix.core import ActId, ChangeType, LocationCode, ProvisionLocation
from emendrix.eu.formex.amending import named_act
from emendrix.eu.formex.documents import act_documents, documents_of, unit_elements
from emendrix.eu.formex.locations import decode_identifier
from emendrix.eu.formex.model import CoverageCounter
from emendrix.eu.formex.text import flat_text
from emendrix.eu.instructions.effect import EffectDates, EffectDateSource, prose
from emendrix.eu.instructions.final_provisions import read_effect_dates
from emendrix.eu.instructions.model import InstructionParse, InstructionRecord, UnreadInstruction
from emendrix.eu.instructions.notice_dates import ActDates
from emendrix.eu.instructions.quotations import quoted_locations
from emendrix.eu.instructions.targets import Target, read_targets
from emendrix.eu.packages import FormexPackage
from emendrix.eu.references import parse_reference

__all__ = ["AMEND", "INSTRUCTION_VERBS", "parse_instructions"]


AMEND: Final = "amends"
"""Not a change of its own: *"X is amended as follows:"* introduces the changes to X."""

INSTRUCTION_VERBS: Final[tuple[tuple[re.Pattern[str], str | ChangeType], ...]] = (
    # "Article 2 is amended as follows:", "Annex I is amended as follows:" — a container.
    (re.compile(r"\bamended as follows\b", re.IGNORECASE), AMEND),
    # "point (g) is replaced by the following:", "the date 26 May 2020 is replaced by …"
    (re.compile(r"\b(?:is|are)\s+replaced\b", re.IGNORECASE), ChangeType.MODIFIED),
    # "paragraph 5 is deleted;", "points 7 and 9 are deleted;"
    (re.compile(r"\b(?:is|are)\s+deleted\b", re.IGNORECASE), ChangeType.DELETED),
    # "the following Article is inserted:", "the following paragraphs are added:"
    (re.compile(r"\b(?:is|are)\s+(?:inserted|added)\b", re.IGNORECASE), ChangeType.INSERTED),
)
"""The whole pattern table, anchored on the verb of a clause the quoted text is stripped from.

Order matters: *"is amended as follows"* is tested first because the clause that introduces
sub-instructions also contains one of them in its own words.
"""

_INSTRUCTION_HINT: Final = re.compile(
    r"\b(amend(?:ed|ment)|replaced|deleted|inserted|added|renumbered|substituted)\b",
    re.IGNORECASE,
)
"""What makes a clause *look like* an instruction. A clause that looks like one and yields no
record is an unread instruction and is counted; a clause that does not is simply not one."""

_CLAUSE_SKIPPED: Final = frozenset({"NO.P", "LIST", "QUOT.S", "TI.ART", "STI.ART"})
"""Excluded from a clause: its heading, its enumerator, its sub-instructions, and the text it
quotes. The heading carries the amending article's own number, and the reference grammar keeps
only the first coordinate at each depth, so a heading left in speaks before the instruction does."""


def parse_instructions(
    package: FormexPackage, *, dates: ActDates | None = None
) -> InstructionParse:
    """Read the instructions of an amending act out of its own Formex package.

    `dates` is what the act's own notice publishes about its dates, a value from the
    composition root because the notice is a second document and nothing here fetches. Without
    it the act is dated from its own text alone, which a caller holding no notice can say.
    """
    documents = act_documents(package, CoverageCounter())
    articles = [
        (unit, named_act(unit))
        for document in documents_of(documents)
        for unit, is_annex in unit_elements(document)
        if not is_annex
    ]
    scoped = any(target is not None for _, target in articles)
    effect = read_effect_dates((unit for unit, _ in articles), dates=dates)
    reader = _Reader(package, scoped=scoped, effect=effect)
    for unit, target in articles:
        reader.read_article(unit, target)
    return InstructionParse(
        act=package.act,
        records=tuple(reader.records),
        unread=tuple(reader.unread),
        targets=tuple(dict.fromkeys(target for _, target in articles if target is not None)),
        scoped=scoped,
    )


def _clause(node: Element) -> str:
    """The instruction's own words: everything but its enumerator, sub-list and quoted text."""
    return prose(node, skipped=_CLAUSE_SKIPPED)


def _verb(clause: str) -> str | ChangeType | None:
    for pattern, kind in INSTRUCTION_VERBS:
        if pattern.search(clause):
            return kind
    return None


def _lead_in(host: Element) -> ProvisionLocation | None:
    """The container an article's own lead-in names, scoping the list drafted under it.

    `32025R2457` Article 3 opens *"Annex I to Regulation (EU) 2017/745 is amended as
    follows:"* in the alinea that holds the list, and the items are drafted relative to it
    (*"in Section 10.4.1, point (b) is replaced"*), exactly as an item that introduces a
    sub-list scopes its sub-items. The commonest lead-in (*"Regulation (EU) 2017/745 is
    amended as follows:"*) names no provision and scopes nothing, which leaves every
    absolute-referenced act unaffected. Verified 2026-08-11 against the pinned package; without
    the scoping, those four sections lose their annex.
    """
    clause = _clause(host)
    if _verb(clause) != AMEND:
        return None
    return parse_reference(clause)


class _Reader:
    """The walk. Holds the package (for `INCL.ELEMENT`), the act's own dates and its tallies."""

    def __init__(self, package: FormexPackage, *, scoped: bool, effect: EffectDates) -> None:
        self.package = package
        self.scoped = scoped
        self.effect = effect
        self.records: list[InstructionRecord] = []
        self.unread: list[UnreadInstruction] = []

    def read_article(self, article: Element, target: ActId | None) -> None:
        if self.scoped and target is None:
            return
        source = f"AR {article.get('IDENTIFIER') or '?'}"
        hosts = [alinea for alinea in article.findall("ALINEA") if alinea.findall("LIST")]
        if hosts:
            for host in hosts:
                context = _lead_in(host)
                for element in host.findall("LIST"):
                    self._read_list(element, context, source, target)
            return
        lists = article.findall("LIST")
        if lists:
            for element in lists:
                self._read_list(element, None, source, target)
            return
        numbered = _numbered_hosts(article)
        for paragraph, host in numbered:
            where = f"{source}({decode_identifier(paragraph.get('IDENTIFIER')) or '?'})"
            for element in host.findall("LIST"):
                self._read_list(element, _lead_in(host), where, target)
        if not numbered:
            self._read_clause(article, None, source, target)

    def _read_list(
        self, element: Element, context: ProvisionLocation | None, source: str, act: ActId | None
    ) -> None:
        for item in element.findall("ITEM"):
            node = item.find("NP")
            if node is not None:
                self._read_item(node, context, source, act)

    def _read_item(
        self, node: Element, context: ProvisionLocation | None, source: str, act: ActId | None
    ) -> None:
        enumerator = node.find("NO.P")
        marker = "" if enumerator is None else flat_text(enumerator)
        where = f"{source} {marker}".strip()
        clause = _clause(node)
        targets = read_targets(clause, context)
        sublists = node.findall("P/LIST")
        if sublists:
            location = targets[0].location if targets else None
            for element in sublists:
                self._read_list(element, location, where, act)
            return
        self._emit(node, clause, targets, where, act)

    def _read_clause(
        self, node: Element, context: ProvisionLocation | None, source: str, act: ActId | None
    ) -> None:
        clause = _clause(node)
        self._emit(node, clause, read_targets(clause, context), source, act)

    def _emit(
        self,
        node: Element,
        clause: str,
        targets: tuple[Target, ...],
        where: str,
        act: ActId | None,
    ) -> None:
        kind = _verb(clause)
        if kind == AMEND:
            # "X is amended as follows:" with no sub-list is a replacement of X, quoted below
            # it — the only shape where the container verb stands for the change itself.
            kind = ChangeType.MODIFIED
        if not isinstance(kind, ChangeType):
            self._miss(clause, where, "no instruction verb")
            return
        dated = self.effect.for_clause(clause, where)
        quoted = quoted_locations(node, self.package)
        if kind is ChangeType.INSERTED and quoted:
            host = _one_article(targets)
            for location in quoted:
                located = _hosted(location, host)
                self._record(located, kind, where, act, dated, from_quotation=True)
            return
        if not targets:
            self._miss(clause, where, "no provision reference")
            return
        for target in targets:
            # The prose never names what it inserts, so a lone top-level reference is the
            # host of the insertion, not the thing inserted.
            hosts = kind is ChangeType.INSERTED and target.location.depth == 1
            self._record(
                target.location,
                ChangeType.MODIFIED if hosts else kind,
                where,
                act,
                dated,
                from_quotation=False,
                through=target.through,
            )

    def _record(
        self,
        location: ProvisionLocation,
        kind: ChangeType,
        where: str,
        act: ActId | None,
        dated: tuple[date | None, EffectDateSource],
        *,
        from_quotation: bool,
        through: ProvisionLocation | None = None,
    ) -> None:
        effective, source = dated
        self.records.append(
            InstructionRecord(
                location=location,
                through=through,
                change_type=kind,
                source_ref=where,
                amended_act=act,
                from_quotation=from_quotation,
                effect_date=effective,
                effect_source=source,
            )
        )

    def _miss(self, clause: str, where: str, reason: str) -> None:
        if _INSTRUCTION_HINT.search(clause):
            self.unread.append(UnreadInstruction(source_ref=where, clause=clause, reason=reason))


def _one_article(targets: tuple[Target, ...]) -> ProvisionLocation | None:
    """The one article an instruction is about, or `None` when it names several or none."""
    units = {target.location.top_level for target in targets}
    if len(units) != 1 or any(target.through is not None for target in targets):
        return None
    (unit,) = units
    return unit if unit.segments[0].code is LocationCode.AR else None


def _hosted(quoted: ProvisionLocation, host: ProvisionLocation | None) -> ProvisionLocation:
    """`quoted` in the article its instruction names, when it is a paragraph.

    The quoted paragraph's own identifier can carry a mistyped article: point 24 of `32024R1183`
    inserts into Article 26 and marks the text as Article 24. A quoted article stands for itself.
    """
    if host is None or quoted.depth == 1 or quoted.segments[0].code is not LocationCode.AR:
        return quoted
    return ProvisionLocation(segments=(*host.segments, *quoted.segments[1:]))


def _numbered_hosts(article: Element) -> list[tuple[Element, Element]]:
    """The numbered paragraphs whose own lead-in opens an instruction list, with that alinea.

    The lead-in is required because the next paragraph may list what is *not* amended:
    `32017R0625` Article 164(2) lists provisions that "shall continue to apply".
    """
    return [
        (paragraph, alinea)
        for paragraph in article.findall("PARAG")
        for alinea in paragraph.findall("ALINEA")
        if alinea.find("LIST") is not None and _verb(_clause(alinea)) == AMEND
    ]
