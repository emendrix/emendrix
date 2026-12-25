"""Which units a range, a division or a Latin suffix names, read through the act's own outline.

Some modification annotations name no unit a location code alone can give: a range of articles
(`AR 495i-495v`), a division (`CHA Va`, `P 3 TIT II CHA 5`) or a lettered article written with a
Latin suffix (`AR 22 BI`, which is Article 22a). Only the text of the two versions says which
articles those are.

- **A range and a lettered article are claims**, because the source names the article itself.
- **A division is a group.** It confirms a change found in one of its articles and is no evidence
  about the others: "replaced" can mean that only its heading was.
- **The side read follows the change**: an insertion is looked up in the newer version, a deletion
  in the older one, anything else in both. A range that is neither is read in the newer one.

A name that does not resolve to exactly one place stays a counted gap. Pure: the outlines are
passed in.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Final

from pydantic import BaseModel, ConfigDict, Field

from emendrix.core import ChangeType, GroupClaim, LocationCode, ProvisionLocation, SignalClaim
from emendrix.eu.cellar_locations import CodeGap, ContainerKey, RangeKey, gap_note
from emendrix.eu.formex import (
    ActOutline,
    DivisionKind,
    DivisionStep,
    Outlines,
    between,
    division_number,
    members_of,
)

if TYPE_CHECKING:  # `modmeta` builds its signal through this module
    from emendrix.eu.modmeta import ModificationRecord

__all__ = ["ResolvedPlaces", "division_members", "needs_outlines", "path_of", "resolve_places"]

_DIVISIONS: Final = {
    LocationCode.PRT.value: DivisionKind.PART,
    LocationCode.TIT.value: DivisionKind.TITLE,
    "TIS": DivisionKind.TITLE,
    "CHA": DivisionKind.CHAPTER,
    LocationCode.SCT.value: DivisionKind.SECTION,
    LocationCode.SECTION.value: DivisionKind.SECTION,
    LocationCode.SBS.value: DivisionKind.SUBSECTION,
}
_WHOLE_UNIT: Final = frozenset({ChangeType.INSERTED, ChangeType.DELETED})


class ResolvedPlaces(BaseModel):
    """One window's annotations as claims and groups, with what named no place counted."""

    model_config = ConfigDict(frozen=True)

    claims: tuple[SignalClaim, ...] = ()
    groups: tuple[GroupClaim, ...] = ()
    gaps: tuple[CodeGap, ...] = Field(
        default=(), description="Codes that name no unit, or none that could be told apart."
    )
    unheld_letters: int = Field(
        default=0,
        ge=0,
        description="Latin suffixes naming an article the text lacks, claimed as their host.",
    )

    def note(self, base: str | None) -> str | None:
        """`base`, extended by what this window's annotations named and the text did not hold."""
        note = gap_note(base, self.gaps)
        if not self.unheld_letters:
            return note
        clause = (
            f"{self.unheld_letters} annotations named a lettered article this version does not hold"
        )
        return f"{note}; {clause}" if note else clause


def path_of(key: ContainerKey) -> tuple[DivisionStep, ...] | None:
    """The division a container code names, outermost step first, or `None` when it names none.

    `CHA III TIT` names a heading, `CONSID 5` a recital, and `PRT 7 A` has a step with no value.
    """
    steps: list[DivisionStep] = []
    for index, segment in enumerate(ProvisionLocation.parse(key.raw).segments):
        code = str(segment.code)
        # `P` is a part at the head of a code and a paragraph anywhere else.
        kind = DivisionKind.PART if code == "P" and index == 0 else _DIVISIONS.get(code)
        number = None if segment.value is None else division_number(segment.value)
        if kind is None or number is None:
            return None
        steps.append(DivisionStep(kind=kind, number=number))
    return tuple(steps)


def needs_outlines(records: Iterable[ModificationRecord]) -> bool:
    """Whether any annotation names a place only the act's outline can resolve."""
    return any(
        record.lettered is not None
        or isinstance(record.gap, RangeKey)
        or (isinstance(record.gap, ContainerKey) and path_of(record.gap) is not None)
        for record in records
    )


def resolve_places(
    records: Iterable[ModificationRecord], outlines: Outlines | None
) -> ResolvedPlaces:
    """Every annotation as the claims or the group it is, in the order the notice gives them.

    Without outlines nothing can be looked up: ranges and divisions are gaps, and a Latin suffix is
    claimed as its host uncounted, because whether the letter exists was never asked.
    """
    texts = Outlines() if outlines is None else outlines
    claims: list[SignalClaim] = []
    groups: list[GroupClaim] = []
    gaps: list[CodeGap] = []
    unheld = 0
    for record in records:
        claim, gap = record.to_claim(), record.gap
        if isinstance(gap, RangeKey):
            covered = _range(gap, record.change_type, texts)
            claims.extend(claim.model_copy(update={"location": item}) for item in covered)
            if not covered:
                gaps.append(gap)
        elif isinstance(gap, ContainerKey):
            path = path_of(gap)
            members = () if path is None else division_members(path, record.change_type, texts)
            if not members:
                gaps.append(gap)
                continue
            groups.append(
                GroupClaim(
                    name=gap.raw,
                    members=members,
                    change_type=claim.change_type if claim.change_type in _WHOLE_UNIT else None,
                    in_force=claim.in_force,
                    source=claim.source,
                    amending_act=claim.amending_act,
                )
            )
        elif gap is not None:
            gaps.append(gap)
        elif record.lettered is None or outlines is None:
            claims.append(claim)
        elif _held(record.lettered.top_level, record.change_type, texts):
            claims.append(claim.model_copy(update={"location": record.lettered}))
        else:
            claims.append(claim)
            unheld += 1
    return ResolvedPlaces(
        claims=tuple(claims), groups=tuple(groups), gaps=tuple(gaps), unheld_letters=unheld
    )


def _sides(kind: ChangeType | None, outlines: Outlines) -> tuple[ActOutline | None, ...]:
    if kind is ChangeType.INSERTED:
        return (outlines.after,)
    if kind is ChangeType.DELETED:
        return (outlines.before,)
    return (outlines.before, outlines.after)


def _range(
    key: RangeKey, kind: ChangeType | None, outlines: Outlines
) -> tuple[ProvisionLocation, ...]:
    """Every location the range covers, each with the tail the code gives them all."""
    outline = _sides(kind, outlines)[-1]
    if outline is None:
        return ()
    first, last = (ProvisionLocation.parse(f"AR {number}") for number in (key.first, key.last))
    tail = key.raw.split()[2:]
    return tuple(
        ProvisionLocation.parse(" ".join((unit.canonical, *tail)))
        for unit in between(outline, first, last) or ()
    )


def division_members(
    path: tuple[DivisionStep, ...], kind: ChangeType | None, outlines: Outlines
) -> tuple[ProvisionLocation, ...]:
    """The articles of the division on the sides its change is read from, or none for a gap."""
    found: set[ProvisionLocation] = set()
    for outline in _sides(kind, outlines):
        if outline is None:
            return ()
        members = members_of(outline, path)
        if members is None and _printed(outline, path):
            return ()  # more than one division, so which one changed is not known
        found.update(members or ())
    return tuple(sorted(found, key=lambda unit: unit.sort_key))


def _printed(outline: ActOutline, path: tuple[DivisionStep, ...]) -> bool:
    """Whether any division at all goes by `path`, which `members_of` does not tell from none."""
    return any(_leads_through(item.path, path) for item in outline.units)


def _leads_through(whole: tuple[DivisionStep | None, ...], path: tuple[DivisionStep, ...]) -> bool:
    steps = iter(whole)
    return all(step in steps for step in path)


def _held(unit: ProvisionLocation, kind: ChangeType | None, outlines: Outlines) -> bool:
    return any(
        item.unit == unit
        for outline in _sides(kind, outlines)
        if outline is not None
        for item in outline.units
    )
