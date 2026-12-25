"""Deleted text, cut out of a consolidation before anything reads it.

A consolidated document still prints what an amending act deleted, between two processing
instructions that say so:

    <?CLG.MDFO ID="O1" ACTION="DELETED" LEVEL="STRUCTURE" ACTIVE.DOC="32024R0791" ...?>
    ...
    <?CLG.MDFC ID="C1" IDREF="O1"?>

Read without them, repealed law is presented as current. The marks are not a signal about a
change: they come from the same file as the text, so they say how one version is read and
nothing downstream may count them as a second witness.

An odd mark (never closed, closing nothing, an unknown `ACTION`) cuts nothing and is counted:
taking out law that should have stayed is damage nobody would see.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any, Final, NamedTuple
from xml.etree.ElementTree import Element

from emendrix.core import DeletedUnit, LocationCode, LocationSegment, ProvisionLocation
from emendrix.eu.formex.locations import (
    INLINE,
    annex_segment,
    article_value,
    group_subject,
    title_of,
)
from emendrix.eu.formex.text import SKIPPED_SUBTREES

__all__ = [
    "UNREAD_MARKS",
    "CutDocument",
    "Mark",
    "act_key",
    "cut_deletions",
    "is_instruction",
    "marks_in",
    "printed_location",
]

UNREAD_MARKS: Final = frozenset(
    {"duplicate_id", "orphan_close", "unclosed", "unreadable"}
    | {"unknown_action", "unknown_level", "unplaced", "unread_act"}
)
"""The tally's names for what could not be read. Its other names describe what was cut."""

_OPEN: Final = "CLG.MDFO"
_CLOSE: Final = "CLG.MDFC"
_ACTIONS: Final = frozenset({"DELETED", "REPLACED", "INSERTED", "RENUMBERED"})
_LEVELS: Final = frozenset({"STRUCTURE", "TEXT"})
_UNIT_TAGS: Final = frozenset({"ARTICLE", "CONS.ANNEX", "ANNEX"})

_ATTRIBUTE: Final = re.compile(r'([\w.]+)\s*=\s*"([^"]*)"')
_ACT: Final = re.compile(r"\d{5}[A-Z]{1,2}\d{4}")
_LEGACY_ACT: Final = re.compile(r"(\d)(\d{2})([A-Z]{1,2}\d{4})")


class Mark(NamedTuple):
    """One edit a consolidation marks: the act behind it, where in that act, and what it did."""

    act: str | None
    location: str
    action: str


@dataclass(frozen=True)
class CutDocument:
    """A document without its deleted text, and what was taken out of it."""

    root: Element
    deleted: tuple[DeletedUnit, ...]
    tally: Counter[str]
    """`spans`, `implicit`, `crossing`, `reinserted` and `repeated`, then `UNREAD_MARKS`."""


@dataclass(frozen=True, eq=False)
class _Span:
    """One usable deletion, from its opening mark to its closing one."""

    opened: Element
    closed: Element
    act: str | None


def cut_deletions(root: Element) -> CutDocument:
    """`root` without its marks and without the text they delete. `root` is not modified."""
    tally: Counter[str] = Counter()
    cutter = _Cutter(_usable_spans(root, tally))
    living, _ = cutter.copy(root, unit_may_start=True)
    if cutter.unnumbered:
        tally["unplaced"] += cutter.unnumbered
    alive = {_location(unit) for unit in _top_level_units(living)}
    deleted: dict[ProvisionLocation, DeletedUnit] = {}
    for element, raw_act in cutter.units:
        unit = _deleted_unit(element, raw_act, tally)
        if unit is None:
            continue
        if unit.location in alive:
            tally["reinserted"] += 1
        elif unit.location in deleted:
            tally["repeated"] += 1
        else:
            deleted[unit.location] = unit
    return CutDocument(root=living, deleted=tuple(deleted.values()), tally=tally)


def marks_in(node: Element, opened: dict[str, Mark]) -> list[Mark]:
    """Every edit marked as starting in `node`, in order. `opened` is kept as marks close."""
    found: list[Mark] = []
    for item in node.iter():
        if not is_instruction(item):
            continue
        target, _, rest = (item.text or "").partition(" ")
        if target not in (_OPEN, _CLOSE):
            continue
        said: dict[str, str] = dict(_ATTRIBUTE.findall(rest))
        if target == _CLOSE:
            opened.pop(said.get("IDREF", ""), None)
            continue
        mark = Mark(said.get("ACTIVE.DOC"), said.get("ACTIVE.LOC", ""), said.get("ACTION", ""))
        opened[said.get("ID", "")] = mark
        found.append(mark)
    return found


def printed_location(unit: Element) -> ProvisionLocation | None:
    """Where a unit still carrying its marks sits, or `None` when it has no readable number."""
    return _location(_unmarked(unit))


def _usable_spans(root: Element, tally: Counter[str]) -> tuple[_Span, ...]:
    """Every deletion whose two marks pair up, in document order; every odd mark is counted."""
    opened: dict[str, tuple[Element, dict[str, str]]] = {}
    closed: dict[str, Element] = {}
    ambiguous: set[str] = set()
    for node in root.iter():
        target, _, rest = (node.text or "").partition(" ")
        if not (is_instruction(node) and target.startswith("CLG.")):
            continue
        attributes: dict[str, str] = dict(_ATTRIBUTE.findall(rest))
        key = attributes.get({_OPEN: "ID", _CLOSE: "IDREF"}.get(target, ""))
        if not key:
            tally["unreadable"] += 1
        elif target == _OPEN and key in opened:
            tally["duplicate_id"] += 1
            ambiguous.add(key)
        elif target == _OPEN:
            opened[key] = (node, attributes)
        elif key not in opened or (key in closed and key not in ambiguous):
            tally["orphan_close"] += 1
        else:
            closed.setdefault(key, node)

    parents = {child: parent for parent in root.iter() for child in parent}
    spans: list[_Span] = []
    for key, (node, attributes) in opened.items():
        problem = _problem(attributes)
        if problem is not None:
            tally[problem] += 1
        end = closed.get(key)
        if end is None:
            tally["unclosed"] += 1
            continue
        if problem or key in ambiguous or attributes["ACTION"] != "DELETED":
            continue
        tally["spans"] += 1
        if attributes.get("COMMAND") == "IMPLICIT":
            tally["implicit"] += 1
        if parents[node] is not parents[end]:
            tally["crossing"] += 1
        spans.append(_Span(opened=node, closed=end, act=attributes.get("ACTIVE.DOC")))
    return tuple(spans)


def is_instruction(node: Element[Any]) -> bool:
    """A processing instruction's tag is the function that makes one, not a string."""
    return not isinstance(node.tag, str)


def _problem(attributes: dict[str, str]) -> str | None:
    """Why an opening mark cannot be acted on, or `None`."""
    action, level = attributes.get("ACTION"), attributes.get("LEVEL")
    if not action or not level:
        return "unreadable"
    if action not in _ACTIONS:
        return "unknown_action"
    return None if level in _LEVELS else "unknown_level"


@dataclass
class _Cutter:
    """One walk in document order, so a span that crosses the markup needs no rule of its own."""

    spans: Sequence[_Span]
    units: list[tuple[Element, str | None]] = field(default_factory=list)
    """Units dropped whole: the uncut element, and the act its outermost span names."""
    unnumbered: int = 0
    """Living units whose number was deleted, so the tree cannot place them."""

    def __post_init__(self) -> None:
        self._opens = {span.opened: span for span in self.spans}
        self._closes = {span.closed: span for span in self.spans}
        self._inside: dict[_Span, None] = {}

    def copy(self, element: Element, unit_may_start: bool) -> tuple[Element, bool]:
        """`element` without deleted text, and whether anything of it is alive."""
        outermost = next(iter(self._inside), None)
        copy = Element(element.tag, dict(element.attrib))
        alive = outermost is None
        if alive:
            copy.text = element.text
        is_unit = unit_may_start and element.tag in _UNIT_TAGS
        unit_below = unit_may_start and not is_unit and element.tag not in INLINE
        last: Element | None = None
        for child in element:
            living = ""
            if is_instruction(child):
                self._pass(child)
            else:
                below = unit_below and child.tag not in SKIPPED_SUBTREES
                kept, child_alive = self.copy(child, below)
                if child_alive:
                    copy.append(kept)
                    last, alive = kept, True
                else:  # a space can outlive its element, and it still separates two words
                    living = kept.text or ""
            living += (child.tail or "") if not self._inside else ""
            alive = alive or bool(living.strip())
            if living and last is None:
                copy.text = (copy.text or "") + living
            elif living and last is not None:
                last.tail = (last.tail or "") + living
        if is_unit and not alive and outermost is not None:
            self.units.append((element, outermost.act))
        elif is_unit and _location(copy) is None and _location(_unmarked(element)) is not None:
            self.unnumbered += 1
        return copy, alive

    def _pass(self, mark: Element) -> None:
        if mark in self._opens:
            self._inside[self._opens[mark]] = None
        elif mark in self._closes:
            del self._inside[self._closes[mark]]


def _top_level_units(element: Element) -> Iterator[Element]:
    """The units of a document, by the rule the tree is built with: none inside another's text."""
    if element.tag in _UNIT_TAGS:
        yield element
        return
    for child in element:
        if child.tag in _UNIT_TAGS or child.tag not in INLINE | SKIPPED_SUBTREES:
            yield from _top_level_units(child)


def _unmarked(element: Element) -> Element:
    return _Cutter(()).copy(element, unit_may_start=False)[0]


def _deleted_unit(element: Element, act: str | None, tally: Counter[str]) -> DeletedUnit | None:
    unmarked = _unmarked(element)
    location = _location(unmarked)
    if location is None:
        tally["unplaced"] += 1
        return None
    deleted_by = act_key(act)
    if deleted_by is None:
        tally["unread_act"] += 1
    return DeletedUnit(location=location, heading=_heading(unmarked), deleted_by=deleted_by)


def _location(unit: Element) -> ProvisionLocation | None:
    if unit.tag == "ARTICLE":
        code, value = LocationCode.AR, article_value(unit)
    else:
        code, value = annex_segment(unit) or (LocationCode.AN, None)
    segment = None if value is None else LocationSegment(code=code, value=value)
    return None if segment is None else ProvisionLocation(segments=(segment,))


def _heading(unit: Element) -> str | None:
    """The heading a living unit gets in the tree; a test holds the two rules equal."""
    if unit.tag == "ARTICLE":
        return title_of(unit, "STI.ART", "TI.ART") or None
    if unit.find("TITLE/STI") is not None:
        return title_of(unit, "TITLE/STI") or None
    return group_subject(unit) or title_of(unit, "TITLE/TI") or None


def act_key(raw: str | None) -> str | None:
    """`32024R0791` as it is, `308R1272` as `32008R1272`, anything else `None`."""
    if raw is None or _ACT.fullmatch(raw):
        return raw
    legacy = _LEGACY_ACT.fullmatch(raw)
    if legacy is None:
        return None
    century = "19" if legacy[2] >= "52" else "20"  # the first acts are of 1952
    return f"{legacy[1]}{century}{legacy[2]}{legacy[3]}"
