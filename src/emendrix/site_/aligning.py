"""Which words two very large texts share, found without comparing every word with every other.

`difflib` costs roughly the product of the two word counts, which is fine for an article and
hopeless for a classification table. So a large pair is narrowed first: lines that hold the same
words are matched whole, and the matcher runs word by word only inside the stretches between them.
A line is compared by its words and a blank one is ignored, because the source breaks the same
table into lines differently from one version to the next and a moved break is not a change.

A stretch still too large is cut at words that occur exactly once on both sides, which in these
tables are the identifiers, and each piece is taken in turn.

Everything returned is a run of identical words in the order both texts have them. A shorter
alignment may exist that this does not find; a change it hides cannot.
"""

from __future__ import annotations

from bisect import bisect_left
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from itertools import pairwise
from typing import Final

__all__ = ["KEEP_FLOOR", "Block", "align", "line_starts"]

Block = tuple[int, int, int]
"""`(a, b, size)`: `size` equal words from `a` in the older text and from `b` in the newer."""

Blocks = Callable[[Sequence[object], Sequence[object]], Iterable[Block]]
"""The matcher: the blocks two sequences share, in order. Empty blocks are ignored."""

KEEP_FLOOR: Final = 0.5
"""Below this share of the shorter side, a stretch is shown as replaced whole.

Two unrelated table rows share stray words such as a hazard code, and marking around each of them
gives a reader confetti. Taken over the shorter side, so a text that survives inside a much
longer one is still recognised as unchanged.
"""


def line_starts(separators: Sequence[str]) -> tuple[int, ...]:
    """The index of the first word of every line that has a word, then the number of words."""
    if not separators:
        return (0,)
    after_breaks = (at + 1 for at, sep in enumerate(separators) if sep == "\n")
    return (0, *(at for at in after_breaks if at < len(separators)), len(separators))


def align(
    a: Sequence[str],
    a_lines: Sequence[int],
    b: Sequence[str],
    b_lines: Sequence[int],
    *,
    blocks: Blocks,
    ceiling: int,
) -> tuple[Block, ...]:
    """The runs of words both texts have, in order, for two texts too large to match directly."""
    out: list[Block] = []

    def gap(a0: int, a1: int, b0: int, b1: int) -> None:
        if a0 == a1 or b0 == b1:
            return
        if max(a1 - a0, b1 - b0) <= ceiling:
            found = [block for block in blocks(a[a0:a1], b[b0:b1]) if block[2]]
            if sum(size for _, _, size in found) >= KEEP_FLOOR * min(a1 - a0, b1 - b0):
                out.extend((a0 + i, b0 + j, size) for i, j, size in found)
            return
        i, j = a0, b0
        cuts = _anchors(a[a0:a1], b[b0:b1])
        for x, y in cuts:
            gap(i, a0 + x, j, b0 + y)
            out.append((a0 + x, b0 + y, 1))
            i, j = a0 + x + 1, b0 + y + 1
        if cuts:
            gap(i, a1, j, b1)

    i = j = 0
    for x, y, size in blocks(_lines(a, a_lines), _lines(b, b_lines)):
        if not size:
            continue
        gap(a_lines[i], a_lines[x], b_lines[j], b_lines[y])
        out.append((a_lines[x], b_lines[y], a_lines[x + size] - a_lines[x]))
        i, j = x + size, y + size
    gap(a_lines[i], len(a), b_lines[j], len(b))
    return tuple(out)


def _lines(words: Sequence[str], starts: Sequence[int]) -> list[tuple[str, ...]]:
    return [tuple(words[lo:hi]) for lo, hi in pairwise(starts)]


def _anchors(a: Sequence[str], b: Sequence[str]) -> list[tuple[int, int]]:
    """Words occurring once on each side, as the longest list of them that is in order on both."""
    in_a, in_b = Counter(a), Counter(b)
    where = {word: at for at, word in enumerate(b) if in_b[word] == 1}
    points = [(at, where[word]) for at, word in enumerate(a) if in_a[word] == 1 and word in where]
    ends: list[int] = []
    last: list[int] = []
    before: list[int] = []
    for index, (_, at) in enumerate(points):
        place = bisect_left(ends, at)
        if place == len(ends):
            ends.append(at)
            last.append(index)
        else:
            ends[place] = at
            last[place] = index
        before.append(last[place - 1] if place else -1)
    chain: list[tuple[int, int]] = []
    index = last[-1] if last else -1
    while index >= 0:
        chain.append(points[index])
        index = before[index]
    return chain[::-1]
