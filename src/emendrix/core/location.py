"""Where in an act a change lands: the canonical provision location.

A location is a path of `(code, value)` segments (`AR 5 PA 1 ALN 1 PTA (bb)`, `AN III`) parsed
from, and serialised back to, one canonical string. The string is the identity: it is what
changes are keyed by, what goes in sets, and what appears in the JSON output.

This module knows the *grammar* of that path and nothing else. It does not know which corpus
produced it, what a "regulation" is, or how to fetch anything. The vocabulary of codes it is
built from lives in `location_codes.py`; codes outside that vocabulary are carried as
`UnknownCode` rather than rejected, because coverage gaps are counted, not crashed on.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any, Final, Self

from pydantic import BaseModel, ConfigDict, Field, model_serializer, model_validator

from emendrix.core.location_codes import (
    LocationCode,
    LocationSegment,
    SegmentCode,
    UnknownCode,
    is_known_code,
)
from emendrix.core.ordering import SortKey

__all__ = ["POINT_CODES", "ProvisionLocation", "normalize_location"]

# The raw corpus value spells each code as a `{CODE|authority-uri}` template, one per segment:
# the committed notice fixtures carry
# `{AN|http://publications.europa.eu/resource/authority/fd_370/AN} 4` for what this project
# keys as `AN 4` (verified 2026-08-05 against the live notices, and re-checkable in
# `tests/fixtures/eu/`).
_TEMPLATE: Final = re.compile(r"\{(\w+)\|[^}]*\}")


def normalize_location(raw: str) -> str:
    """Canonicalise a raw location string: strip `{CODE|uri}` templates, collapse spaces.

    `'{AR|http://…/fd_370/AR} 52 {PA|…/PA} 4'` → `'AR 52 PA 4'`.
    """
    return " ".join(_TEMPLATE.sub(r"\1", raw).split())


def _parse_segments(raw: str) -> tuple[LocationSegment, ...]:
    """Split a normalised location string into segments.

    The grammar is positional, not lexical: at a segment boundary the next token is the
    code (known, or `UnknownCode`), and the token after it is that code's value unless
    it is itself a known code. That rule alone reproduces every form the live notices
    carried on 2026-08-05, including valueless codes (`AN IX ALN`), stray tokens
    (`AR 3 .20 PO B)`) and values that are not numbers (`PTA (bb)`, `NOTE A`).
    """
    tokens = normalize_location(raw).split()
    segments: list[LocationSegment] = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        code: SegmentCode = LocationCode(token) if is_known_code(token) else UnknownCode(raw=token)
        value: str | None = None
        if index + 1 < len(tokens) and not is_known_code(tokens[index + 1]):
            value = tokens[index + 1]
            index += 1
        segments.append(LocationSegment(code=code, value=value))
        index += 1
    return tuple(segments)


# Codes whose value is conventionally written in parentheses when a human reads the
# location aloud: `Art. 5(1)(bb)`. Everything else gets a spelled-out label.
_PARENTHESISED: Final = frozenset(
    {
        LocationCode.PA,
        LocationCode.ALN,
        LocationCode.PTA,
        LocationCode.PO,
        LocationCode.PT,
        LocationCode.PTI,
        LocationCode.TIRE,
        LocationCode.FR,
    }
)
POINT_CODES: Final = frozenset(
    {LocationCode.PO, LocationCode.PTA, LocationCode.PTI, LocationCode.TIRE}
)
"""Codes of a point: an `ALN` directly before one of these is what the label rule can leave out."""

_HUMAN_LABELS: Final[dict[LocationCode, str]] = {
    LocationCode.TIT: "title",
    LocationCode.PRT: "part",
    LocationCode.SCT: "section",
    LocationCode.SECTION: "section",
    LocationCode.SBS: "subsection",
    LocationCode.TXT: "text",
    LocationCode.TEXT: "text",
    LocationCode.TAB: "table",
    LocationCode.TABL: "table",
    LocationCode.COL: "column",
    LocationCode.NOTE: "note",
    LocationCode.FOOTNOTE: "footnote",
    LocationCode.AN: "annex",
    LocationCode.APP: "appendix",
    LocationCode.AR: "article",
}


def _render_head(segment: LocationSegment) -> str:
    """`Art. 5`, `Annex III`, `Annex`, `Title II`; a code with no reading stays as written.

    A head carrying no value is a real form: a change can be keyed to a whole annex or a whole
    title rather than to a numbered one, and eight committed changes carry one (counted
    2026-09-03). Those rendered as the raw metadata code until then, so a reader met `AN` where
    every neighbour said `Annex III`. A code with no entry in `_HUMAN_LABELS`, known or not,
    has no word this module can spell for it and keeps the spelling the corpus used:
    capitalising a code is a guess at a reading, and the vocabulary is empirical.
    """
    code = segment.code
    if code is LocationCode.AR and segment.value is not None:
        return f"Art. {segment.value}"
    reading = None if isinstance(code, UnknownCode) else _HUMAN_LABELS.get(code)
    if reading is None:
        return str(segment)
    label = reading.capitalize()
    return label if segment.value is None else f"{label} {segment.value}"


def _render_tail(segment: LocationSegment) -> str:
    code = segment.code
    if code in _PARENTHESISED and segment.value is not None:
        return segment.value if segment.value.startswith("(") else f"({segment.value})"
    label = code.raw if isinstance(code, UnknownCode) else _HUMAN_LABELS.get(code, str(code))
    return f" {label}" if segment.value is None else f" {label} {segment.value}"


def _word(segment: LocationSegment) -> str | None:
    code = segment.code
    if isinstance(code, UnknownCode) or code in _PARENTHESISED or segment.value is None:
        return None
    return _HUMAN_LABELS.get(code)


def _extends(segment: LocationSegment, following: LocationSegment) -> bool:
    word = _word(segment)
    return (
        word is not None
        and word == _word(following)
        and following.value is not None
        and following.value.startswith(f"{segment.value}.")
    )


def _extended_at(tail: Sequence[LocationSegment]) -> tuple[int, ...]:
    """Positions in `tail` of each segment the next one does not extend."""
    return tuple(
        index
        for index, segment in enumerate(tail)
        if index + 1 == len(tail) or not _extends(segment, tail[index + 1])
    )


def _extended(tail: Sequence[LocationSegment]) -> tuple[LocationSegment, ...]:
    """`tail` without each segment the next one extends: the same word, its value plus `.`."""
    return tuple(tail[index] for index in _extended_at(tail))


def _dropped_alineas(segments: Sequence[LocationSegment], kept: frozenset[str]) -> frozenset[int]:
    """Tail positions of each `ALN` directly before a point whose parent prefix is not `kept`.

    The prefix is the canonical string of every segment before the `ALN`, the head included,
    built from the segments so that a value such as `(bb)` or an unknown code stays whole.
    """
    return frozenset(
        index - 1
        for index in range(1, len(segments) - 1)
        if segments[index].code is LocationCode.ALN
        and segments[index + 1].code in POINT_CODES
        and " ".join(str(segment) for segment in segments[:index]) not in kept
    )


class ProvisionLocation(BaseModel):
    """A path of segments identifying a provision inside one act.

    The canonical string is the identity: locations are compared, hashed, set-membered and
    serialised by it, so parsing round-trips exactly,
    `ProvisionLocation.parse(s).canonical == normalize_location(s)`.
    """

    model_config = ConfigDict(frozen=True)

    segments: tuple[LocationSegment, ...] = Field(min_length=1)

    @model_validator(mode="before")
    @classmethod
    def _accept_canonical_string(cls, data: Any) -> Any:
        if isinstance(data, str):
            return {"segments": _parse_segments(data)}
        return data

    @model_serializer
    def _serialize(self) -> str:
        return self.canonical

    @classmethod
    def parse(cls, raw: str) -> Self:
        """Parse a raw or canonical location string. Raises if it holds no segment."""
        return cls(segments=_parse_segments(raw))

    @property
    def canonical(self) -> str:
        """The canonical string form: the identity of this location."""
        return " ".join(str(segment) for segment in self.segments)

    @property
    def top_level(self) -> ProvisionLocation:
        """The top-level unit this location sits in (the unit of change)."""
        return ProvisionLocation(segments=self.segments[:1])

    @property
    def depth(self) -> int:
        return len(self.segments)

    def child(self, code: SegmentCode, value: str | None = None) -> ProvisionLocation:
        """This location extended by one segment."""
        return ProvisionLocation(segments=(*self.segments, LocationSegment(code=code, value=value)))

    def contains(self, other: ProvisionLocation) -> bool:
        """True if `other` is this location or lies within it (`AR 5` contains `AR 5 PA 1`)."""
        return other.segments[: len(self.segments)] == self.segments

    def is_within(self, other: ProvisionLocation) -> bool:
        """True if this location is `other` or lies within it."""
        return other.contains(self)

    @property
    def sort_key(self) -> tuple[tuple[int, str, SortKey], ...]:
        return tuple(segment.sort_key for segment in self.segments)

    def __lt__(self, other: ProvisionLocation) -> bool:
        return self.sort_key < other.sort_key

    @property
    def human(self) -> str:
        """Display form: `Art. 5(1)(bb)`, `Annex III`, `Annex VI part C section 6.6.2`.

        Not authoritative: the canonical string, not this, is the identity. It is `spelled` with
        each tail segment dropped that the next one extends, the same word and the next value
        starting with this one's plus `.`, because that number already names its parent:
        `AN VII SECTION 4 SECTION 4.5 SECTION 4.5.5` reads `Annex VII section 4.5.5`. The head
        is never dropped. It is `labelled(None)`: every alinea printed.
        """
        head, *tail = self.segments
        return _render_head(head) + "".join(_render_tail(segment) for segment in _extended(tail))

    def labelled(self, kept: frozenset[str] | None) -> str:
        """`human`, leaving out each alinea the act does not print before a point.

        `kept` is the version's alinea set (`emendrix.core.alineas.alinea_set`): the parents
        where two or more alineas hold points. An `ALN` segment directly followed by a point
        code is left out unless the canonical prefix before it is in `kept`, so MDR
        `AR 2 ALN 1 PO 42` reads `Art. 2(42)` while AI Act `AR 43 PA 1 ALN 2 PTA (a)` keeps its
        `(2)`. `None` means the set is unknown and prints every level, exactly `human`. The
        extended-number drop runs first and the alinea drop second; they never meet, because an
        `ALN` and a point are both parenthesised. `spelled` stays the prompts' form.
        """
        if kept is None:
            return self.human
        head, *tail = self.segments
        dropped = _dropped_alineas(self.segments, kept)
        shown = (tail[index] for index in _extended_at(tail) if index not in dropped)
        return _render_head(head) + "".join(_render_tail(segment) for segment in shown)

    @property
    def spelled(self) -> str:
        """Every segment rendered: `Annex VII section 4 section 4.5 section 4.5.5`.

        The form every model and judge prompt and the human worksheet read, because a prompt's
        bytes key its recording, and a shorter label would orphan every recording made with it.

        A head segment with no value reads as its word alone, `Annex` or `Title`, because a
        change keyed to a whole annex is a real form and its code is not a word a reader knows.
        A code the vocabulary has no reading for keeps the spelling the corpus used.
        """
        head, *tail = self.segments
        return _render_head(head) + "".join(_render_tail(segment) for segment in tail)

    def __str__(self) -> str:
        return self.canonical
