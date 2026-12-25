"""Reading the instruction list out of an amending act's own markup.

The walk and nothing else: what the records *are* is `model.py`, which is also where the signal
built out of them lives, and what the records are scored against is `emendrix.eu.instructions`
(the package docstring). What one clause says is `clauses.py`, and what it *points at* is
`targets.py`, over the grammar in `eu/references.py`, and `annexes.py` for an annex.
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
from emendrix.eu.instructions.annexes import (
    names_annexes_only,
    new_annexes,
    whole_annexes,
    without_own_annexes,
)
from emendrix.eu.instructions.clauses import (
    DELEGATE,
    clause_of,
    lead_in,
    targets_of,
    verb_of,
)
from emendrix.eu.instructions.divisions import (
    DivisionInstruction,
    DivisionPath,
    names_heading,
    read_divisions,
)
from emendrix.eu.instructions.effect import EffectDates, EffectDateSource
from emendrix.eu.instructions.final_provisions import read_effect_dates
from emendrix.eu.instructions.hosts import instructing, numbered_hosts
from emendrix.eu.instructions.model import InstructionParse, InstructionRecord, UnreadInstruction
from emendrix.eu.instructions.notice_dates import ActDates
from emendrix.eu.instructions.quotations import (
    hosted,
    one_article,
    quoted_articles,
    quoted_locations,
)
from emendrix.eu.instructions.targets import Target, inside_unit
from emendrix.eu.packages import FormexPackage
from emendrix.eu.references import DIVISIONS

__all__ = ["parse_instructions"]


_INSTRUCTION_HINT: Final = re.compile(
    r"\b(amend(?:ed|ment)|replaced|deleted|inserted|added|renumbered|substituted)\b",
    re.IGNORECASE,
)
"""What makes a clause *look like* an instruction. A clause that looks like one and yields no
record is an unread instruction and is counted; a clause that does not is simply not one."""


_NO_UNIT: Final = DIVISIONS | {LocationCode.TIT}
"""A part, a section or a heading with no article before it names no unit to claim."""


def parse_instructions(
    package: FormexPackage, *, dates: ActDates | None = None
) -> InstructionParse:
    """Read the instructions of an amending act out of its own Formex package.

    `dates` is what the act's own notice publishes about its dates, a value from the
    composition root because the notice is a second document and nothing here fetches. Without
    it the act is dated from its own text alone, which a caller holding no notice can say.
    """
    documents = act_documents(package, CoverageCounter())
    units = [found for document in documents_of(documents) for found in unit_elements(document)]
    articles = [(unit, named_act(unit)) for unit, is_annex in units if not is_annex]
    annexes = tuple(unit for unit, is_annex in units if is_annex)
    scoped = any(target is not None for _, target in articles)
    effect = read_effect_dates((unit for unit, _ in articles), dates=dates)
    reader = _Reader(package, annexes, scoped=scoped, effect=effect)
    for unit, target in articles:
        reader.read_article(unit, target)
    return InstructionParse(
        act=package.act,
        records=tuple(reader.records),
        divisions=tuple(reader.divisions),
        unread=tuple(reader.unread),
        targets=tuple(dict.fromkeys(target for _, target in articles if target is not None)),
        scoped=scoped,
    )


class _Reader:
    """The walk. Holds the package (for `INCL.ELEMENT`), the act's own dates and its tallies."""

    def __init__(
        self,
        package: FormexPackage,
        annexes: tuple[Element, ...],
        *,
        scoped: bool,
        effect: EffectDates,
    ) -> None:
        self.package = package
        self.annexes = annexes
        self.scoped = scoped
        self.effect = effect
        self.records: list[InstructionRecord] = []
        self.divisions: list[DivisionInstruction] = []
        self.unread: list[UnreadInstruction] = []

    def read_article(self, article: Element, target: ActId | None) -> None:
        if self.scoped and target is None:
            return
        source = f"AR {article.get('IDENTIFIER') or '?'}"
        hosts = [alinea for alinea in article.findall("ALINEA") if alinea.findall("LIST")]
        if hosts:
            for host in hosts:
                context = lead_in(host)
                for element in host.findall("LIST"):
                    self._read_list(element, context, source, target)
            return
        lists = article.findall("LIST")
        if lists:
            for element in lists:
                self._read_list(element, None, source, target)
            return
        numbered = numbered_hosts(article)
        for paragraph, host in numbered:
            where = f"{source}({decode_identifier(paragraph.get('IDENTIFIER')) or '?'})"
            for element in host.findall("LIST"):
                self._read_list(element, lead_in(host), where, target)
        if not numbered:
            for host, where in instructing(article, source):
                self._read_clause(host, None, where, target)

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
        clause = clause_of(node)
        targets = targets_of(clause, context)
        sublists = node.findall("P/LIST")
        if sublists:
            location = targets[0].location if targets else None
            for element in sublists:
                self._read_list(element, location, where, act)
            return
        self._emit(node, clause, context, where, act)

    def _read_clause(
        self, node: Element, context: ProvisionLocation | None, source: str, act: ActId | None
    ) -> None:
        self._emit(node, clause_of(node), context, source, act)

    def _emit(
        self,
        node: Element,
        clause: str,
        context: ProvisionLocation | None,
        where: str,
        act: ActId | None,
    ) -> None:
        kind = verb_of(clause)
        if kind is None:
            self._miss(clause, where, "no instruction verb")
            return
        delegates = kind == DELEGATE
        if not isinstance(kind, ChangeType):
            # "X is amended as follows:" with no sub-list is a replacement of X, quoted below
            # it, and a delegation changes X as well: the verb stands for the change itself.
            kind = ChangeType.MODIFIED
        targets = tuple(
            target
            for target in targets_of(clause, context)
            if target.location.segments[0].code not in _NO_UNIT
        )
        words = without_own_annexes(clause, context)
        dated = self.effect.for_clause(clause, where)
        inserts = kind is ChangeType.INSERTED
        added = new_annexes(words) if inserts or delegates else ()
        for target in added:
            self._record(target, ChangeType.INSERTED, where, act, dated)
        if inserts and added:
            return
        quoted = quoted_locations(node, self.package) if inserts else ()
        if quoted:
            host = one_article(targets)
            for location in quoted:
                located = Target(location=hosted(location, host))
                self._record(located, kind, where, act, dated, from_quotation=True)
            return
        follows = delegates if targets else names_annexes_only(words)
        followed = whole_annexes(clause, self.annexes, self.package) if follows else ()
        divisions = () if targets or added or followed else read_divisions(words, context)
        if not (targets or added or followed or divisions):
            heading = names_heading(words)
            self._miss(
                clause, where, "names a heading only" if heading else "no provision reference"
            )
            return
        for path in divisions:
            self._record_division(path, kind, where, act, dated)
        # The prose never names what it inserts, so a lone top-level reference is the host of
        # the insertion. A deletion inside a unit leaves the unit standing in the same way.
        holds = inserts or (kind is ChangeType.DELETED and inside_unit(words))
        for target in targets:
            changed = ChangeType.MODIFIED if holds and target.names_unit else kind
            self._record(target, changed, where, act, dated)
        named = {target.location for target in targets}
        for location, change in followed:
            if location not in named:
                self._record(
                    Target(location=location), change, where, act, dated, from_quotation=True
                )
        if (
            kind is ChangeType.MODIFIED
            and not delegates
            and all(target.names_article for target in targets)
        ):
            for location in quoted_articles(node, self.package, targets):
                quote = Target(location=location)
                self._record(quote, None, where, act, dated, from_quotation=True)

    def _record_division(
        self,
        path: DivisionPath,
        kind: ChangeType,
        where: str,
        act: ActId | None,
        dated: tuple[date | None, EffectDateSource],
    ) -> None:
        effective, source = dated
        self.divisions.append(
            DivisionInstruction(
                path=path,
                change_type=kind,
                source_ref=where,
                amended_act=act,
                effect_date=effective,
                effect_source=source,
            )
        )

    def _record(
        self,
        target: Target,
        kind: ChangeType | None,
        where: str,
        act: ActId | None,
        dated: tuple[date | None, EffectDateSource],
        *,
        from_quotation: bool = False,
    ) -> None:
        effective, source = dated
        self.records.append(
            InstructionRecord(
                location=target.location,
                through=target.through,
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
