"""A deterministic word-level diff for the unified track-changes view.

The stored provision texts are verbatim and stay verbatim; this module renders a
*comparison* of two of them. Which tokens differ is decided on words alone, so the amount
of whitespace between two words never counts as a change, and neither does a line break:
the matcher is built from `str.split()` and sees no whitespace at all.

What the matcher ignores, the rendering keeps. Stored text carries a line break at every
block boundary the source document opened, so a provision has a title, a subtitle and a
paragraph per line, and a view that joined every token with a single space would throw that
structure away and hand the reader one wall of prose. So each token is recorded with the
separator that followed it, `\\n` where the whitespace run that followed it contained a line
break and a space otherwise, and a span is rendered with the separators its own tokens had.

The two halves are deliberately independent: adding a line break to a document changes what
this module *renders* and cannot change what it *reports*, which is the property the tests
pin.

`SIMILARITY_FLOOR` exists because `difflib` on two texts with almost nothing in common
produces a wall of struck-through text interleaved with insertions, which reads worse than
the two texts shown whole. Below the floor the page falls back to stacked before/after
blocks and says so.

Every comparison is word by word. Above `ALIGN_ABOVE` the words are aligned in two steps by
`aligning`, because one matcher run over a classification table takes tens of seconds.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from difflib import SequenceMatcher
from typing import Any, Final, Literal

from cydifflib import SequenceMatcher as CompiledMatcher  # type: ignore[import-untyped]
from pydantic import BaseModel, ConfigDict, Field

from emendrix.site_.aligning import Block, align, line_starts

__all__ = [
    "ALIGN_ABOVE",
    "SIMILARITY_FLOOR",
    "Comparison",
    "DiffSpan",
    "Opcode",
    "Tokens",
    "assemble",
    "compare",
    "opcodes",
    "similarity",
    "tokenise",
    "word_diff",
]

ALIGN_ABOVE: Final = 20_000
"""Above this many words on either side, the texts are aligned in two steps rather than one.

`difflib` with `autojunk=False` costs roughly the product of the two counts: measured on
2026-08-13, 39 287 words took 0.3 seconds, 48 815 took 4.9 and CLP's Annex VI, at 266 289, took
34.6. The threshold sits below that knee, so no single run of the matcher over words reaches it.
"""

SIMILARITY_FLOOR: Final = 0.5
"""Below this token-level ratio the unified view degenerates and the page stacks instead.

0.5 is where less than half of the shorter text survives into the longer one; at that point
the diff is mostly markup and the reader is better served by two clean texts.
"""

_WHITESPACE: Final = re.compile(r"\s+")

Opcode = tuple[Literal["equal", "replace", "delete", "insert"], int, int, int, int]
"""One `SequenceMatcher.get_opcodes()` row: what to do, and the two token ranges it covers."""

Separator = Literal[" ", "\n", ""]
"""What sits between two tokens once the run of whitespace is reduced to its one decision.

`""` only ever follows the last token of a text, where there is nothing to separate it from.
"""


class DiffSpan(BaseModel):
    """One run of tokens: kept, removed, or added.

    `text` carries the separators its own tokens had, so a span that spanned a block boundary
    in the source still reads as two lines. `sep` is what follows the span, which the page
    needs because the boundary between two spans is a boundary between two texts and only
    this module knows what stood there.
    """

    model_config = ConfigDict(frozen=True)

    kind: Literal["equal", "deleted", "inserted"]
    text: str = Field(min_length=1)
    sep: Separator = " "


class Comparison(BaseModel):
    """One comparison of two texts: the spans, and the share of the words both texts have."""

    model_config = ConfigDict(frozen=True)

    ratio: float = Field(ge=0.0, le=1.0)
    spans: tuple[DiffSpan, ...] = ()


def _split(text: str) -> tuple[list[str], list[Separator]]:
    """The tokens, and for each one the separator that followed it in the source."""
    tokens = text.split()
    separators: list[Separator] = []
    position = 0
    for token in tokens:
        position = text.index(token, position) + len(token)
        run = _WHITESPACE.match(text, position)
        if run is None:
            separators.append("")
            continue
        separators.append("\n" if "\n" in run.group() else " ")
        position = run.end()
    return tokens, separators


def _render(tokens: Sequence[str], separators: Sequence[Separator], lo: int, hi: int) -> str:
    """Tokens `lo:hi` rejoined with the separators that stood between them."""
    parts: list[str] = []
    for index in range(lo, hi):
        parts.append(tokens[index])
        if index < hi - 1:
            parts.append(separators[index] or " ")
    return "".join(parts)


def _following(separators: Sequence[Separator], hi: int) -> Separator:
    """What followed the last token of a run ending at `hi`."""
    return separators[hi - 1] if 0 < hi <= len(separators) else " "


class Tokens(BaseModel):
    """Both texts cut into the tokens the matcher compares, and the separators the page renders.

    Cut once per comparison. The matcher and the renderer both read it, and so does the check
    that a stored answer still describes these texts, so none of them tokenises again.
    """

    model_config = ConfigDict(frozen=True)

    a: tuple[str, ...] = Field(description="The tokens of the older text, in order.")
    a_separators: tuple[Separator, ...] = Field(description="What followed each token of `a`.")
    b: tuple[str, ...] = Field(description="The tokens of the newer text, in order.")
    b_separators: tuple[Separator, ...] = Field(description="What followed each token of `b`.")


def tokenise(before: str, after: str) -> Tokens:
    """Both texts as words."""
    a, a_separators = _split(before)
    b, b_separators = _split(after)
    return Tokens(
        a=tuple(a),
        a_separators=tuple(a_separators),
        b=tuple(b),
        b_separators=tuple(b_separators),
    )


def opcodes(tokens: Tokens) -> tuple[Opcode, ...]:
    """What the matcher makes of two token sequences. The one place a matcher is run."""
    a, b = tokens.a, tokens.b
    if max(len(a), len(b)) <= ALIGN_ABOVE:
        return tuple(_matcher(a, b).get_opcodes())
    shared = align(
        a,
        line_starts(tokens.a_separators),
        b,
        line_starts(tokens.b_separators),
        blocks=lambda x, y: _matcher(x, y).get_matching_blocks(),
        ceiling=ALIGN_ABOVE,
    )
    return _as_opcodes(shared, len(a), len(b))


def _as_opcodes(shared: Sequence[Block], a_words: int, b_words: int) -> tuple[Opcode, ...]:
    """Shared runs as `get_opcodes` gives them: no gaps, `equal` alternating with the rest."""
    ops: list[Opcode] = []
    i = j = 0
    for x, y, size in (*shared, (a_words, b_words, 0)):
        if x > i and y > j:
            ops.append(("replace", i, x, j, y))
        elif x > i:
            ops.append(("delete", i, x, j, y))
        elif y > j:
            ops.append(("insert", i, x, j, y))
        if size and ops and ops[-1][0] == "equal":
            ops[-1] = ("equal", ops[-1][1], x + size, ops[-1][3], y + size)
        elif size:
            ops.append(("equal", x, x + size, y, y + size))
        i, j = x + size, y + size
    return tuple(ops)


def assemble(tokens: Tokens, ops: Sequence[Opcode]) -> Comparison:
    """The comparison the page renders, built from the tokens and the matcher's opcodes.

    The ratio is `difflib`'s own formula, `2 * M / T` with `M` the tokens inside matching
    blocks, and the matching blocks of non-zero size are exactly the `equal` opcodes, so this is
    the float `SequenceMatcher.ratio()` returns for the same input, not an approximation of it.
    """
    matched = sum(a1 - a0 for tag, a0, a1, _, _ in ops if tag == "equal")
    total = len(tokens.a) + len(tokens.b)
    return Comparison(
        ratio=2.0 * matched / total if total else 1.0,
        spans=_spans(ops, tokens.a, tokens.a_separators, tokens.b, tokens.b_separators),
    )


def compare(before: str, after: str) -> Comparison:
    """Both texts as one sequence of spans, plus the ratio.

    One `SequenceMatcher` answers both questions. Building two, which is what calling
    `similarity` and then `word_diff` does, doubles the cost of the most expensive thing the
    site build does.
    """
    tokens = tokenise(before, after)
    return assemble(tokens, opcodes(tokens))


def _matcher(a: Sequence[Any], b: Sequence[Any]) -> SequenceMatcher[Any]:
    # autojunk=False: the heuristic silently degrades matches on long texts and would make
    # the rendering depend on text length in a way no reader could predict. It is also the
    # reason `ALIGN_ABOVE` exists: with the heuristic off, cost grows with the square
    # of the token count, and a 266 000-token provision takes tens of seconds a side.
    # `cydifflib` is `difflib` compiled, not another algorithm; a test holds its output equal.
    matcher: SequenceMatcher[Any] = CompiledMatcher(a=a, b=b, autojunk=False)
    return matcher


def similarity(before: str, after: str) -> float:
    """Token-level similarity in [0, 1], the quantity `SIMILARITY_FLOOR` is compared to."""
    return compare(before, after).ratio


def word_diff(before: str, after: str) -> tuple[DiffSpan, ...]:
    """The two texts as one sequence of spans, in reading order."""
    return compare(before, after).spans


def _spans(
    ops: Sequence[Opcode],
    a: Sequence[str],
    a_separators: Sequence[Separator],
    b: Sequence[str],
    b_separators: Sequence[Separator],
) -> tuple[DiffSpan, ...]:
    """The opcodes rendered back into spans, in reading order."""
    spans: list[DiffSpan] = []

    def add(kind: Literal["equal", "deleted", "inserted"], text: str, sep: Separator) -> None:
        if text:
            spans.append(DiffSpan(kind=kind, text=text, sep=sep))

    for tag, a0, a1, b0, b1 in ops:
        if tag == "equal":
            add("equal", _render(a, a_separators, a0, a1), _following(a_separators, a1))
            continue
        if a1 > a0:
            # A removal shown next to its replacement is separated by a space whatever stood
            # after it, because the two are alternatives rather than consecutive text.
            add(
                "deleted",
                _render(a, a_separators, a0, a1),
                " " if b1 > b0 else _following(a_separators, a1),
            )
        if b1 > b0:
            add("inserted", _render(b, b_separators, b0, b1), _following(b_separators, b1))
    return tuple(spans)
