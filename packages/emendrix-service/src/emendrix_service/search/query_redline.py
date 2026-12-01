"""Where a change result's words are stored, its excerpt, and the cut around its first difference.

The cut is the search service's own, made at query time over two comparison texts with
`difflib` over whitespace-split words: an excerpt of a change already recorded, never the
record's redline, which the change's page carries whole. It reads no law and decides nothing
about whether the provision changed; the record already says it did. It never carries a count.
"""

from __future__ import annotations

from collections.abc import Sequence
from difflib import SequenceMatcher
from itertools import groupby
from operator import itemgetter
from typing import Final, Literal

from emendrix_record.locations import within
from emendrix_service.db.search_read import OPENING
from emendrix_service.db.search_read_changes import NodeAt
from emendrix_service.search.models import RedlinePart
from emendrix_service.search.query_rank import CUT, body_opening, opening_excerpt
from emendrix_service.search.query_rows import ChangeDetail, ChangeDocHit

__all__ = [
    "CONTEXT",
    "LIMIT",
    "RedlineCut",
    "change_excerpt",
    "change_places",
    "change_redline",
    "redline",
    "redline_places",
]

CONTEXT: Final = 8
"""Words of unchanged text kept before the first difference, and after the last one shown."""

LIMIT: Final = 300
"""Visible characters in a cut, its `[…]` markers included: the store-the-law cap."""

TAIL: Final = 50
"""Words at the end of a text cut at `OPENING` where a difference may be the cut's own."""

DELETED: Final = "DELETED"
MODIFIED: Final = "MODIFIED"

_OPENED: Final = f"{CUT} "
_CLOSED: Final = f" {CUT}"

Kind = Literal["same", "deleted", "inserted"]
RedlineCut = tuple[RedlinePart, ...]


def _first_leaf(changed: Sequence[str]) -> str | None:
    """The first coordinate, in record order, that no later one lies within."""
    for index, here in enumerate(changed):
        if not any(within(later, here) for later in changed[index + 1 :]):
            return here
    return None


def change_places(hit: ChangeDocHit, detail: ChangeDetail) -> tuple[NodeAt, ...]:
    """Where the changed words are stored: the first changed leaf the record names, then the
    change's node, then its unit, which is always last.

    A change is read at the version it produced; a deletion at the one it removed words from.
    """
    version = detail.from_version if detail.change_type == DELETED else detail.version
    at = (hit.corpus, hit.act_key, detail.unit, version)
    order = (_first_leaf(detail.changed_within), detail.location, detail.unit)
    named = dict.fromkeys(where for where in order if where and where != detail.unit)
    return *((*at, where) for where in named), (*at, detail.unit)


def redline_places(places: tuple[NodeAt, ...], detail: ChangeDetail) -> tuple[NodeAt, ...]:
    """The same nodes at the version the change started from; none unless it is MODIFIED.

    A modified leaf keeps its coordinate in both versions, so one coordinate reads both sides.
    """
    if detail.change_type != MODIFIED:
        return ()
    return tuple(
        (corpus, act, unit, detail.from_version, where) for corpus, act, unit, _, where in places
    )


def change_excerpt(
    places: tuple[NodeAt, ...], texts: dict[NodeAt, str], heading: str | None
) -> str:
    """The changed provision's own words, cut; never the explanation, which a model wrote.

    A node below the unit starts with its own number, as the change's page prints it; the whole
    unit is shown from its first body sentence.
    """
    *below, unit = places
    for place in below:
        if place in texts:
            return opening_excerpt(texts[place])
    return body_opening(texts[unit], heading) if unit in texts else ""


def change_redline(
    places: tuple[NodeAt, ...], befores: tuple[NodeAt, ...], texts: dict[NodeAt, str]
) -> RedlineCut:
    """The cut at the first place stored at both versions, in `change_places` order."""
    for after, before in zip(places, befores, strict=False):
        if after in texts and before in texts:
            old, new = texts[before], texts[after]
            return redline(old, new, truncated=OPENING in (len(old), len(new)))
    return ()


def redline(before: str, after: str, *, truncated: bool) -> RedlineCut:
    """The first difference between two comparison texts, as same/deleted/inserted parts.

    Words are whitespace-split tokens, compared with `SequenceMatcher(autojunk=False)`; the cut
    keeps up to `CONTEXT` words of `same` before the first non-equal run, then the runs after it
    while the visible text stays within `LIMIT` characters and no more than `CONTEXT` unchanged
    words follow the last difference shown, and marks each cut end with a `same` part `"[…] "`
    or `" […]"`. A part holds the space before it when a word precedes it, so the parts joined
    read as prose with single spaces. Equal texts give none, and so does a `truncated` pair
    whose first difference starts within the last `TAIL` words of either text, where it may be
    the cut's own. Pure and deterministic.
    """
    old, new = before.split(), after.split()
    if old == new:
        return ()
    codes = SequenceMatcher(None, old, new, autojunk=False).get_opcodes()
    first = next(index for index, code in enumerate(codes) if code[0] != "equal")
    _, start, _, other, _ = codes[first]
    if truncated and _in_tail(start, other, old, new):
        return ()
    tokens: list[tuple[Kind, str]] = []
    whole = not truncated
    for tag, a1, a2, b1, b2 in codes[first:]:
        if truncated and tag != "equal" and _in_tail(a1, b1, old, new):
            break
        if tag == "equal":
            tokens.extend(("same", word) for word in old[a1:a2])
            continue
        tokens.extend(("deleted", word) for word in old[a1:a2])
        tokens.extend(("inserted", word) for word in new[b1:b2])
    lead = old[max(start - CONTEXT, 0) : start]
    kept, opened, complete = _keep(lead, start > len(lead), tokens)
    return _parts(kept, opened, ended=whole and complete)


def _in_tail(start: int, other: int, old: Sequence[str], new: Sequence[str]) -> bool:
    return start >= len(old) - TAIL or other >= len(new) - TAIL


def _keep(
    lead: list[str], opened: bool, tokens: list[tuple[Kind, str]]
) -> tuple[list[tuple[Kind, str]], bool, bool]:
    """`lead`, then as many of `tokens` as fit, whether text precedes what is kept, and
    whether every token was kept.

    The lead gives way first so the first difference always shows; a first word too long for
    the room alone is cut at a character.
    """
    room = LIMIT - len(_CLOSED)
    first = len(tokens[0][1])
    while lead and len(_OPENED) + len(" ".join(lead)) + 1 + first > room:
        lead, opened = lead[1:], True
    kept: list[tuple[Kind, str]] = [("same", word) for word in lead]
    used = (len(_OPENED) if opened else 0) + len(" ".join(lead))
    unchanged = 0
    for kind, word in tokens:
        unchanged = unchanged + 1 if kind == "same" else 0
        cost = len(word) + (1 if kept else 0)
        if unchanged > CONTEXT or used + cost > room:
            if all(each == "same" for each, _ in kept):
                kept.append((kind, word[: max(room - used - (1 if kept else 0), 1)]))
            return kept, opened, False
        kept.append((kind, word))
        used += cost
    return kept, opened, True


def _parts(kept: list[tuple[Kind, str]], opened: bool, *, ended: bool) -> RedlineCut:
    """Runs of one kind as parts, each after the first holding the space before it."""
    parts = [RedlinePart(kind="same", text=_OPENED)] if opened else []
    for index, (kind, run) in enumerate(groupby(kept, key=itemgetter(0))):
        text = " ".join(word for _, word in run)
        parts.append(RedlinePart(kind=kind, text=f" {text}" if index else text))
    if not ended:
        parts.append(RedlinePart(kind="same", text=_CLOSED))
    return tuple(parts)
