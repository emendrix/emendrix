"""The one symbol of connecting an AI client: two nodes joined by a line.

A fixed string rather than an asset, because it is drawn inline beside words and costs about two
hundred bytes. It carries no paint: `fill`, `stroke` and the stroke's width are the sheet's
(`.cx-glyph` in `style/connect.py`), so the glyph takes the colour of the text it sits in, in
both schemes and in forced colours, and the markup names no colour the palette does not. It is
decoration, hidden from assistive technology; the words beside it carry the meaning.
"""

from __future__ import annotations

from typing import Final

from emendrix.site_.markup import Html

__all__ = ["GLYPH"]

GLYPH: Final = Html(
    '<svg class="cx-glyph" viewBox="0 0 16 16" aria-hidden="true" focusable="false">'
    '<path d="M4.5 9.25a2.25 2.25 0 1 0 0 4.5 2.25 2.25 0 0 0 0-4.5ZM11.5 2.25a2.25 2.25 0 1 0 0 '
    '4.5 2.25 2.25 0 0 0 0-4.5ZM6.1 9.9l3.8-3.8"/></svg>'
)
