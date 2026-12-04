"""Reading a typed act-and-provision reference: `MDR 10(9)`, `Article 10`, `AR 10 PA 2`.

Every rule here is a string rule over names and canonical locations, and nothing else is guessed:

- `split_act` finds the act a reference opens with, or else closes with, by any of its names,
  case ignored and at a space boundary, the longest name first; a closing name may follow `of`
  or `of the` (`Article 6(1) of the AI Act`), and that connective is dropped;
- `read_reference` reads what follows the act through `parse_location`, a leading digit read as
  an article (`10(9)` as `Article 10(9)`), dropping only trailing parenthesised groups until the
  rest is read, and keeps what it dropped as unread;
- `read_location` reads a provision named without an act, and also accepts `Art`, any case of
  `article` and `annex`, and a canonical string whose every role is a code of the vocabulary;
- `read_citation` reads a whole citation, an act and a provision in either order or one of the
  two alone, and says in its `status` how much of it was read.

A point below a paragraph is spelled two ways in the record (see `locations`), so `(a)` after a
paragraph is never mapped to a code: it is returned as unread, and `unread_sentence` says so.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Final, Literal

from emendrix_record.locations import _KNOWN_CODES, _segments, parse_location

__all__ = [
    "CitationRead",
    "CitationStatus",
    "act_names",
    "read_citation",
    "read_location",
    "read_reference",
    "split_act",
    "unit_of",
    "unread_sentence",
]

_LAST_GROUP: Final = re.compile(r"\([^()]+\)$")
_ARTICLE_WORD: Final = re.compile(r"^(?:article|art\.?) ?(?=\d)", re.IGNORECASE)
_ANNEX_WORD: Final = re.compile(r"^annex (?=\S)", re.IGNORECASE)
_TOP_LEVEL: Final = re.compile(r"^(?:AR|AN) ")
_VALUE: Final = re.compile(r"\([^()\s]+\)|[^()\s]+")
_CONNECTIVE: Final = re.compile(r"\s+of(?: the)?$", re.IGNORECASE)


def unit_of(location: str) -> str:
    """The top-level unit a canonical location lies in: its first role and value."""
    return " ".join(location.split(" ")[:2])


def act_names(label: str, key: str, aliases: Iterable[str]) -> tuple[str, ...]:
    """Every name a reference may call an act by, case-folded: label, key, then aliases."""
    return tuple(name.casefold() for name in (label, key, *aliases) if name)


def split_act[A](
    query: str, acts: Sequence[A], names: Callable[[A], Iterable[str]]
) -> tuple[A, str] | None:
    """The act a query opens with, or else closes with, and the rest of the query.

    `names` gives an act's case-folded names (`act_names`). A name opens the query when the
    query is that name or starts with it and a space, and closes it when the query ends with a
    space and it; the longest opening name wins, and a closing name is tried only when none
    opens the query. A closing name may be preceded by `of` or `of the`, which is dropped from
    the rest; nothing is dropped anywhere else in the query.
    """
    folded = query.casefold()
    opening: list[tuple[int, A, str]] = []
    closing: list[tuple[int, A, str]] = []
    for act in acts:
        for name in names(act):
            if folded == name or folded.startswith(name + " "):
                opening.append((len(name), act, query[len(name) :].strip()))
            elif folded.endswith(" " + name):
                rest = query[: len(query) - len(name)].rstrip()
                closing.append((len(name), act, _CONNECTIVE.sub("", rest).strip()))
    for found in (opening, closing):
        if found:
            _, act, rest = max(found, key=lambda item: item[0])
            return act, rest
    return None


def read_reference(rest: str) -> tuple[str, str] | None:
    """The canonical location `rest` names, and the trailing groups dropped to read it.

    A point below a paragraph is spelled two ways in the record, so it is never mapped to one;
    the reference is read to its paragraph instead, and only a trailing `(…)` is ever dropped.
    """
    reference = f"Article {rest}" if rest[:1].isdigit() else rest
    dropped = ""
    while True:
        location = parse_location(reference)
        if location is not None:
            return location, dropped
        group = _LAST_GROUP.search(reference)
        if group is None:
            return None
        reference, dropped = reference[: group.start()], group.group() + dropped


def _canonical(text: str) -> bool:
    segments = _segments(text)
    return bool(segments) and all(
        code in _KNOWN_CODES and value is not None and _VALUE.fullmatch(value) is not None
        for code, value in segments
    )


def read_location(text: str) -> tuple[str, str] | None:
    """The canonical location a provision reference with no act names, and what was not read.

    Whitespace runs are collapsed first. A string opening with `AR ` or `AN ` is read as
    canonical and returned whole, but only when every role in it is a code of the vocabulary and
    carries one value, bare or wholly in parentheses (`AR 10(2)` is not canonical). Otherwise
    `Art`, `Art.` and `article` in any case are read as `Article`, `annex` in any case as
    `Annex`, and the result is read by `read_reference`, so a bare `10(2)` is an article and a
    deeper point is dropped into the unread part. `Article 6 bis`, `§ 4` and
    `Recital 12` give `None`.
    """
    collapsed = " ".join(text.split())
    if _TOP_LEVEL.match(collapsed):
        return (collapsed, "") if _canonical(collapsed) else None
    reference = _ARTICLE_WORD.sub("Article ", collapsed, count=1)
    reference = _ANNEX_WORD.sub("Annex ", reference, count=1)
    return read_reference(reference) if reference else None


CitationStatus = Literal["exact", "prefix", "act_only", "location_only", "not_a_reference"]


@dataclass(frozen=True)
class CitationRead[A]:
    """What a citation was read as, and how much of it.

    `status` is `exact` when an act and the whole provision were read, `prefix` when an act and
    a provision were read with trailing groups left in `unread`, `act_only` when the citation
    names an act and nothing else, `location_only` when it names a provision and no act was
    found, and `not_a_reference` when no provision reads, with the act kept if one was found.
    `unread` is what of the citation was not read: the dropped trailing groups of a `prefix` or
    a `location_only` read, the whole provision part of a `not_a_reference`, else empty.
    Whether an act that was not found exists elsewhere is the caller's to say.
    """

    act: A | None
    location: str | None
    unread: str
    status: CitationStatus


def read_citation[A](
    text: str, acts: Sequence[A], names: Callable[[A], Iterable[str]]
) -> CitationRead[A]:
    """An act-and-provision citation read by `split_act`, then `read_location` on the rest.

    Whitespace runs are collapsed first. The provision is read by the same rules as one named
    without an act, so `Art 10`, `article 10` and `annex iv` read here too.
    """
    collapsed = " ".join(text.split())
    split = split_act(collapsed, acts, names) if collapsed else None
    if split is None:
        found = read_location(collapsed)
        if found is None:
            return CitationRead(None, None, collapsed, "not_a_reference")
        return CitationRead(None, found[0], found[1], "location_only")
    act, rest = split
    if not rest:
        return CitationRead(act, None, "", "act_only")
    found = read_location(rest)
    if found is None:
        return CitationRead(act, None, rest, "not_a_reference")
    location, unread = found
    return CitationRead(act, location, unread, "prefix" if unread else "exact")


def unread_sentence(label: str, act_label: str, unread: str) -> str:
    """The one note saying what of a provision reference was not read, and why."""
    return (
        f"Read as {label} of {act_label}; “{unread}” was not read, because a point below a "
        "paragraph is written two ways in the record and is not guessed."
    )
