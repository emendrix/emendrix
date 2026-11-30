"""The parts of a search both kinds share: the query as searched, its vector, fusion, excerpts.

Fusion is reciprocal rank fusion: a document's score is the sum, over the halves that found it,
of `1 / (RRF_K + rank)`, ranks counted from 1. Ties break by the document's key, so one query
over one index always lists the same order. An excerpt is comparison text, never verbatim text,
at most `EXCERPT_CHARS` long: one sentence where one ends in time, else cut at a word with `[…]`.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final, Protocol

from emendrix_service.search.embedder import Embedder, EmbedFailed
from emendrix_service.search.models import Match
from emendrix_service.search.query_rows import MARK_START, MARK_STOP, DocHit, Headline

__all__ = [
    "CUT",
    "EXCERPT_CHARS",
    "QUERY_CHARS",
    "RRF_K",
    "Fused",
    "Marks",
    "Vector",
    "body_opening",
    "collapse",
    "cut",
    "embed_query",
    "fuse",
    "headline_excerpt",
    "marked_excerpt",
    "marks_in",
    "normalise",
    "opening_excerpt",
]

RRF_K: Final = 60
QUERY_CHARS: Final = 200
EXCERPT_CHARS: Final = 300
CUT: Final = "[…]"

SHORTEST_SENTENCE: Final = 40
"""Characters before a full stop may end the first sentence, so `1.` or `Art.` does not."""

_END: Final = re.compile(r"[.!?;](?=\s|$)")

_LABEL: Final = re.compile(r"(?:article\s+\d+[a-z]*|annex(?:\s+[ivxlcdm]+)?)(?=\s|$)", re.I)
_NUMBER: Final = re.compile(r"(?:\d+(?:\.\d+)*\.|\([0-9a-z]+\))(?=\s|$)")

Vector = tuple[tuple[float, ...], tuple[str, str]]
"""A query's vector, and the model and revision that made it."""

Marks = tuple[tuple[int, int], ...]
"""Half-open `[start, end)` offsets into a text, in code points: sorted and disjoint."""


class _Keyed(Protocol):
    @property
    def key(self) -> tuple[str, ...]: ...


@dataclass(frozen=True)
class Fused[H: _Keyed]:
    """One document after fusion: its score and the halves that found it."""

    hit: H
    score: float
    keyword: bool
    semantic: bool
    exact: bool = False

    @property
    def match(self) -> Match:
        if self.exact:
            return "exact"
        if self.keyword and self.semantic:
            return "keyword+similar"
        return "keyword" if self.keyword else "similar"


def normalise(query: str) -> str:
    """The query as searched: whitespace collapsed, at most `QUERY_CHARS` characters."""
    return " ".join(query.split())[:QUERY_CHARS].strip()


async def embed_query(embedder: Embedder | None, query: str) -> Vector | None:
    """The query's vector, or `None` when there is no embedder or it did not answer."""
    if embedder is None:
        return None
    answer = await embedder.embed([query], purpose="query")
    if isinstance(answer, EmbedFailed) or len(answer.vectors) != 1:
        return None
    return answer.vectors[0], (answer.model, answer.revision)


def fuse[H: _Keyed](
    keyword: Sequence[H], semantic: Sequence[H], *, k: int = RRF_K
) -> tuple[Fused[H], ...]:
    """Both halves fused by reciprocal rank, best first, ties by key."""
    scores: dict[tuple[str, ...], float] = {}
    hits: dict[tuple[str, ...], H] = {}
    found: dict[str, set[tuple[str, ...]]] = {"keyword": set(), "semantic": set()}
    for half, ranked in (("keyword", keyword), ("semantic", semantic)):
        for rank, hit in enumerate(ranked, start=1):
            if hit.key in found[half]:
                continue
            found[half].add(hit.key)
            hits.setdefault(hit.key, hit)
            scores[hit.key] = scores.get(hit.key, 0.0) + 1.0 / (k + rank)
    order = sorted(scores, key=lambda key: (-scores[key], key))
    return tuple(
        Fused(
            hit=hits[key],
            score=scores[key],
            keyword=key in found["keyword"],
            semantic=key in found["semantic"],
        )
        for key in order
    )


def collapse(fused: Sequence[Fused[DocHit]]) -> tuple[Fused[DocHit], ...]:
    """The best document of each `(corpus, act, unit)`, in the order given."""
    seen: set[tuple[str, str, str]] = set()
    kept: list[Fused[DocHit]] = []
    for entry in fused:
        if entry.hit.unit_key not in seen:
            seen.add(entry.hit.unit_key)
            kept.append(entry)
    return tuple(kept)


def cut(text: str, limit: int = EXCERPT_CHARS) -> str:
    """`text` whitespace-collapsed, cut at a word and marked when longer than `limit`."""
    flat = " ".join(text.split())
    if len(flat) <= limit:
        return flat
    room = flat[: limit - len(CUT) - 1]
    head = room.rsplit(" ", 1)[0] if " " in room else room
    return f"{head} {CUT}"


def opening_excerpt(text: str) -> str:
    """The first sentence of `text` when it ends within the limit, else its opening, cut."""
    flat = " ".join(text.split())
    for end in _END.finditer(flat, SHORTEST_SENTENCE):
        if end.end() > EXCERPT_CHARS:
            break
        return flat[: end.end()]
    return cut(flat)


def _after(text: str, start: str) -> str | None:
    """`text` past `start`, case-insensitively, when it begins with it as whole words."""
    if not start or not text.casefold().startswith(start.casefold()):
        return None
    rest = text[len(start) :]
    return rest.lstrip() if not rest or rest[0].isspace() else None


def body_opening(text: str, heading: str | None) -> str:
    """A whole unit's first body sentence: its number, heading and leading numbers skipped.

    Mechanical over the string, from the front only: the unit's own label (`Article 44`,
    `ANNEX VII`); then, only when the label was there, the record's heading, or else a run of
    words in capitals (an annex's title); then one paragraph number (`1.`, `2.1.`, `(a)`). It
    reads no law and guesses nothing; a text left empty gives the opening of the whole text.
    """
    flat = " ".join(text.split())
    rest = flat
    label = _LABEL.match(rest)
    if label is not None:
        rest = rest[label.end() :].lstrip()
        titled = _after(rest, " ".join((heading or "").split()))
        rest = titled if titled is not None else _past_capitals(rest)
    number = _NUMBER.match(rest)
    if number is not None:
        rest = rest[number.end() :].lstrip()
    return opening_excerpt(rest or flat)


def _past_capitals(text: str) -> str:
    """`text` past its leading words in capitals of two letters or more, holding no digit."""
    words = text.split(" ")
    count = 0
    for word in words:
        letters = sum(char.isalpha() for char in word)
        if letters < 2 or not word.isupper() or any(char.isdigit() for char in word):
            break
        count += 1
    return " ".join(words[count:])


def marks_in(excerpt: str, marked: str) -> Marks:
    """Where `marked`'s sentinels sit in `excerpt`; none when it is not `excerpt` marked."""
    body, flags = _unmark(marked)
    return _runs(flags, 0) if body == " ".join(excerpt.split()) == excerpt else ()


def _unmark(marked: str) -> tuple[str, list[bool]]:
    """`marked` without its sentinels, whitespace collapsed, and whether each character is marked.

    A collapsed run of whitespace is marked only when all of it was.
    """
    chars: list[str] = []
    flags: list[bool] = []
    inside = False
    space: bool | None = None
    for char in marked:
        if char in (MARK_START, MARK_STOP):
            inside = char == MARK_START
        elif char.isspace():
            space = inside if space is None else space and inside
        else:
            if space is not None and chars:
                chars.append(" ")
                flags.append(space)
            space = None
            chars.append(char)
            flags.append(inside)
    return "".join(chars), flags


def _runs(flags: Sequence[bool], shift: int) -> Marks:
    """Each run of marked characters as `(start, end)`, every offset moved by `shift`."""
    runs: list[tuple[int, int]] = []
    start: int | None = None
    for index, flag in enumerate((*flags, False)):
        if flag and start is None:
            start = index
        elif not flag and start is not None:
            runs.append((start + shift, index + shift))
            start = None
    return tuple(runs)


def marked_excerpt(headline: Headline) -> tuple[str, Marks]:
    """A keyword headline, marked `[…]` on each side where the text goes on, and where its
    matched words sit in it; a mark the cut runs through is clipped, one it removes is gone.

    Marks are read only from a marked text that is the headline's own text with sentinels added;
    any other gives the excerpt of `text` with none.
    """
    body, flags = _unmark(headline.marked)
    if body != " ".join(headline.text.split()):
        body, flags = " ".join(headline.text.split()), []
    before = "" if headline.starts else f"{CUT} "
    after = "" if headline.ends else f" {CUT}"
    if len(before) + len(body) + len(after) > EXCERPT_CHARS:
        room = body[: EXCERPT_CHARS - len(before) - len(CUT) - 1]
        body, after = (room.rsplit(" ", 1)[0] if " " in room else room), f" {CUT}"
    return f"{before}{body}{after}", _runs(flags[: len(body)], len(before))


def headline_excerpt(headline: Headline) -> str:
    """A keyword headline, marked `[…]` on each side where the text goes on."""
    return marked_excerpt(headline)[0]
