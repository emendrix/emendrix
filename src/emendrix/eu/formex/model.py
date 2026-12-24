"""What the parser returns besides the tree: how much of the document it understood.

A parser that silently drops what it does not recognise is a parser whose quality is a
rumour. Every element the walk cannot place is counted here and the count travels with the
tree, so degradation on a 2006-generation document is a number in a test rather than a
surprise in an eval report.

The numbers measured on the five pinned documents on 2026-08-06 are asserted in
`tests/eu/test_formex_parse.py`.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field

from pydantic import BaseModel, ConfigDict, Field

from emendrix.core import (
    AmendingActDoc,
    DeletedUnit,
    ProvisionLocation,
    ProvisionNode,
    ProvisionTree,
)
from emendrix.eu.formex.marks import UNREAD_MARKS

__all__ = ["CoverageCounter", "ParsedAct", "ParsedAmendingAct", "ParserCoverage"]


class ParserCoverage(BaseModel):
    """How much of one Formex package became structure, and what did not.

    `unknown_elements` is the `UNKNOWN(str)` escape hatch in its parser form: an element tag
    outside the documented vocabulary is descended through, counted here, and its text still
    reaches the enclosing node. Coverage gaps are counted, never crashed on and never silently
    dropped.

    `undetached_blocks` is the same hatch for the one defect that produces no exception and no
    unknown tag: an element outside both of `text.py`'s sets that nonetheless holds a block
    child, whose content is then joined to the sentence it interrupts. That class was closed on
    2026-09-01 by measurement over the packages committed that day, and nothing holds it closed
    for a package fetched later, so it is counted on every parse rather than asserted once.

    The `deleted_*` counts are information: what the source marks as deleted and the parse left
    out. `marks_unread` is the gap beside them, marks that could not be read and cut nothing.
    """

    model_config = ConfigDict(frozen=True)

    documents: int = Field(default=0, ge=0, description="XML members read as act or annex.")
    documents_unreadable: int = Field(
        default=0, ge=0, description="XML members that would not parse at all."
    )
    units: int = Field(default=0, ge=0, description="Top-level provisions found.")
    nodes: int = Field(default=0, ge=0, description="Located provision nodes, units included.")
    containers_flattened: int = Field(
        default=0,
        ge=0,
        description="Elements that could carry a location but published no usable number.",
    )
    unmapped_identifiers: int = Field(
        default=0, ge=0, description="`IDENTIFIER` values no decoding rule accepted."
    )
    heading_mismatches: int = Field(
        default=0, ge=0, description="`TI.ART` and `IDENTIFIER` naming different articles."
    )
    unreadable_dates: int = Field(
        default=0, ge=0, description="`<DATE>` elements whose `ISO` attribute would not parse."
    )
    unknown_elements: tuple[tuple[str, int], ...] = Field(
        default=(), description="Tag → count, sorted by tag; empty when the vocabulary held."
    )
    undetached_blocks: tuple[tuple[str, int], ...] = Field(
        default=(),
        description="Tag → count of elements holding a block child while in neither the block "
        "nor the detached set, so their content joins the text beside it instead of opening a "
        "line. Empty over the 44 packages committed on 2026-09-01.",
    )
    deleted_spans: int = Field(
        default=0, ge=0, description="Passages the source marks as deleted, left out of the text."
    )
    deleted_implicit: int = Field(
        default=0, ge=0, description="Of those, consequences the amending act did not spell out."
    )
    deleted_crossing: int = Field(
        default=0, ge=0, description="Of those, spans that open and close under different parents."
    )
    deleted_reinserted: int = Field(
        default=0, ge=0, description="Units printed both deleted and alive, read as alive."
    )
    marks_unread: tuple[tuple[str, int], ...] = Field(
        default=(),
        description="Problem → count of amendment marks that could not be read, sorted by "
        "problem. Each one cut nothing, so deleted text may still be in the tree.",
    )

    @property
    def unknown_total(self) -> int:
        return sum(count for _, count in self.unknown_elements)

    @property
    def clean(self) -> bool:
        """True when nothing at all fell outside the parser's vocabulary."""
        return (
            not self.unknown_elements
            and not self.undetached_blocks
            and not self.unmapped_identifiers
            and not self.documents_unreadable
            and not self.marks_unread
        )


@dataclass
class CoverageCounter:
    """The mutable tally the walk keeps; frozen into a `ParserCoverage` at the end."""

    documents: int = 0
    documents_unreadable: int = 0
    units: int = 0
    nodes: int = 0
    containers_flattened: int = 0
    unmapped_identifiers: int = 0
    heading_mismatches: int = 0
    unreadable_dates: int = 0
    unknown: Counter[str] = field(default_factory=Counter)
    undetached: Counter[str] = field(default_factory=Counter)
    marks: Counter[str] = field(default_factory=Counter)
    deleted: list[DeletedUnit] = field(default_factory=list)

    def deleted_beside(self, living: Iterable[ProvisionNode]) -> tuple[DeletedUnit, ...]:
        """The units deleted and not alive anywhere in the package, one per location.

        A document is cut on its own, so a unit alive in a different one is only seen here.
        """
        alive = {node.location for node in living}
        gone: dict[ProvisionLocation, DeletedUnit] = {}
        for unit in self.deleted:
            gone.setdefault(unit.location, unit)
        self.marks["reinserted"] += len(alive & gone.keys())
        return tuple(unit for location, unit in gone.items() if location not in alive)

    def freeze(self) -> ParserCoverage:
        return ParserCoverage(
            documents=self.documents,
            documents_unreadable=self.documents_unreadable,
            units=self.units,
            nodes=self.nodes,
            containers_flattened=self.containers_flattened,
            unmapped_identifiers=self.unmapped_identifiers,
            heading_mismatches=self.heading_mismatches,
            unreadable_dates=self.unreadable_dates,
            unknown_elements=tuple(sorted(self.unknown.items())),
            undetached_blocks=tuple(sorted(self.undetached.items())),
            deleted_spans=self.marks["spans"],
            deleted_implicit=self.marks["implicit"],
            deleted_crossing=self.marks["crossing"],
            deleted_reinserted=self.marks["reinserted"],
            marks_unread=tuple(
                (name, count) for name, count in sorted(self.marks.items()) if name in UNREAD_MARKS
            ),
        )


class ParsedAct(BaseModel):
    """One version of an act, plus what the parse could not account for."""

    model_config = ConfigDict(frozen=True)

    tree: ProvisionTree
    coverage: ParserCoverage = ParserCoverage()


class ParsedAmendingAct(BaseModel):
    """An amending document, plus what the parse could not account for."""

    model_config = ConfigDict(frozen=True)

    document: AmendingActDoc
    coverage: ParserCoverage = ParserCoverage()
