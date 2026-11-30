"""The ask card: a content page's offer to put its own question to the reader's AI.

A complementary landmark under the page's title block, or on a version page after the list
of what changed, named by a small `h2`. Its heading row holds the heading and an outlined
"Connect your AI" button, so the header's filled pill stays the one filled thing on screen;
the questions follow as copyable chips, in the markup the `/connect/` page uses, and a one-line
note closes it. The note says the AI reads the record and links each fact, never that it
explains the law, and it ends "Not legal advice".

The card has no dismiss button because dismissing would have to be remembered, and the site
stores nothing on a reader's machine. Every value is escaped here and nowhere else, so a caller
hands plain names.

On the act and the amending-act pages the card stands beside the title block in the column the
block leaves empty on a wide screen: `beside` wraps the block's lines and the card in the grid
the sheet lays out, and the card carries `ask--aside`. Below that width it is the inline card.
"""

from __future__ import annotations

from typing import Final

from emendrix.site_.ask_questions import Question
from emendrix.site_.markup import Html, escape, join
from emendrix.site_.pages.connect_glyph import GLYPH

__all__ = ["ask_card", "beside"]

_NOTE: Final = (
    "ChatGPT, Claude or a coding agent reads Emendrix's record and links each fact to its page. "
    "Not legal advice."
)


def ask_card(
    root: str, heading: str, questions: tuple[Question, ...], *, aside: bool = False
) -> Html:
    """The card, or nothing where the page has no question to offer."""
    if not questions:
        return Html("")
    chips = join(
        [Html(f'<li><q class="ask-q" data-copy>{escape(q.text)}</q></li>') for q in questions], ""
    )
    variant = " ask--aside" if aside else ""
    return Html(
        f'<aside class="ask{variant}" aria-labelledby="ask-h">'
        f'<h2 id="ask-h" class="ask-h">{GLYPH}{escape(heading)}</h2>'
        f'<p class="ask-go"><a class="button secondary" href="{root}connect/">Connect your AI</a>'
        f'</p><ul class="ask-qs">{chips}</ul><p class="ask-note">{escape(_NOTE)}</p></aside>'
    )


def beside(lines: list[Html], card: Html) -> list[Html]:
    """A title block's lines with the card in the column beside them, or the lines alone."""
    if not card:
        return lines
    return [
        Html('<div class="intro"><div class="intro-text">'),
        *lines,
        Html("</div>"),
        card,
        Html("</div>"),
    ]
