"""The query's words marked in a row's text: an excerpt, a heading or a redline fragment.

Marks are half-open code-point offsets into the plain text the engine answered. Every slice of
that text is escaped on its own and only the tags this module writes are left unescaped, so a
`Markup` from here is safe whatever the stored text holds. Two marks with only whitespace
between them are drawn as one, so a phrase reads as one highlighted run rather than a row of
boxes.
"""

from __future__ import annotations

from collections.abc import Sequence

from markupsafe import Markup, escape

from emendrix_service.search.models import RedlinePart

__all__ = ["excerpt_markup", "heading_markup", "merge_marks", "redline_markup"]

Span = tuple[int, int]

_TAGS = {"same": ("", ""), "deleted": ("<del>", "</del>"), "inserted": ("<ins>", "</ins>")}


def merge_marks(text: str, marks: Sequence[Span]) -> tuple[Span, ...]:
    """`marks` in order, one out of order or out of range skipped, whitespace-joined ones merged."""
    kept: list[Span] = []
    at = 0
    for start, end in marks:
        if start < at or end <= start or end > len(text):
            continue
        if kept and not text[kept[-1][1] : start].strip():
            kept[-1] = (kept[-1][0], end)
        else:
            kept.append((start, end))
        at = end
    return tuple(kept)


def _marked(text: str, marks: Sequence[Span], offset: int = 0) -> str:
    """`text` escaped, with the parts of `marks` (offsets shifted by `offset`) inside it marked."""
    out: list[str] = []
    at = 0
    for start, end in marks:
        start, end = max(start - offset, at), min(end - offset, len(text))
        if end <= start:
            continue
        out.append(str(escape(text[at:start])))
        out.append(f"<mark>{escape(text[start:end])}</mark>")
        at = end
    out.append(str(escape(text[at:])))
    return "".join(out)


def excerpt_markup(excerpt: str, marks: Sequence[Span]) -> Markup:
    """`excerpt` escaped, each mark's span wrapped in `<mark>`."""
    return Markup(_marked(excerpt, merge_marks(excerpt, marks)))


def heading_markup(heading: str, marks: Sequence[Span]) -> Markup:
    """A heading escaped, with the query's words in it marked, as an excerpt's are."""
    return excerpt_markup(heading, marks)


def redline_markup(parts: Sequence[RedlinePart], marks: Sequence[Span]) -> Markup:
    """The fragment's parts in order, removed words in `<del>`, added ones in `<ins>`.

    `marks` index the parts' joined text, so a mark crossing a part's edge is split there and
    every `<mark>` nests inside the part it falls in. No spoken prefix is added: the change page's
    redline writes bare `<del>` and `<ins>`, and the two read alike.
    """
    joined = "".join(part.text for part in parts)
    merged = merge_marks(joined, marks)
    out: list[str] = []
    offset = 0
    for part in parts:
        end = offset + len(part.text)
        inside = [(start, stop) for start, stop in merged if start < end and stop > offset]
        opening, closing = _TAGS[part.kind]
        out.append(f"{opening}{_marked(part.text, inside, offset)}{closing}")
        offset = end
    return Markup("".join(out))
