"""The list of provisions an event's page opens with, and the count of blocks it appears above.

Split out of `act_event` on 2026-09-03, when the index gained a label and the page around it
gained a column to put the index in. The seam is the one the markup already draws: the index is
a map of the page rather than part of it, it is the only thing on an event page that reads the
whole entry at once, and it is what has to change when the map learns to say more about a block
than that the block exists.

Two decisions carry it:

- **It is a table of contents, not a set of coordinates.** A coordinate an event touched twice
  is listed twice, once per block, each link on the anchor that block carries. Sorting or
  folding the list would make it a different claim from the page below it.
- **It is a grid of coordinates until there is room for a column.** Forty-five provisions cost
  a few lines of height as a grid and a screen of scrolling as a column, so the grid, each
  coordinate marked by its kind's glyph, is what a phone gets; the stylesheet turns it into the
  sticky column at the width the act page's own index becomes one, and the count line is the
  label the column needs when it stands on its own.
- **It is a map of where the text moved, not only of what moved.** Each item carries the
  characters that change inserted and deleted, and its decade of those characters as a class the
  sheet sets a weight from, so a page of forty-five changes shows at a glance which few of them
  are most of the text. It is a size and never a judgement; `site_/magnitude.py` says so.
"""

from __future__ import annotations

from emendrix.output import ChangelogEntry
from emendrix.site_.magnitude import magnitude_html, weight_class
from emendrix.site_.markup import Html, count, escape
from emendrix.site_.pages.prose import title_span
from emendrix.site_.pages.texts import RenderedText
from emendrix.site_.tags import kind_tag

__all__ = ["INDEX_ABOVE", "INDEX_ID", "touched"]

INDEX_ABOVE = 6
"""How many changes an event needs before its page opens with a list of them.

It draws the line between two maps, so every page with changes names them near its top. At or
above six the page opens with this index; the MDR postponement in the golden has nine, the AI
Act's Digital Omnibus event 45. From one to five the masthead names the changes on one line
instead (`pages/version_changes.py`), because on a phone even one change can start below the
first screen. Zero prints neither, so an untouched event never opens with an empty
map. It is the one threshold both read: the index and its count line, the column it becomes on a
wide screen, the context bar pinned while the page scrolls (`pages/context_bar.py`), the
`Index` link closing every change, and the way back to the top all key off it, so a page can
never carry half of that set.
"""

INDEX_ID = "changes-index"
"""The index's `id`: what the context bar and every change's way back link to."""


def touched(
    entry: ChangelogEntry,
    anchors: tuple[str, ...],
    texts: tuple[RenderedText, ...],
    kept: frozenset[str] | None = None,
) -> list[Html]:
    """The in-page index: one link per change block, in the order the page carries them.

    `anchors` is the page's own fragment per change, handed in rather than recomputed, so the
    index and the blocks point at the same ids by construction. `texts` arrives the same way
    and for the same reason: the kind, the count and the weight beside a link are all the same
    values the block itself prints, so the map and the page cannot disagree about a change.

    Each link names the provision's title after its coordinate where the change carries one,
    whole in the markup; the sheet cuts it to one line with an ellipsis, so nothing is cut from
    the text a screen reader or a search engine reads.

    The count opens the list because at the width where it stands as a column beside the
    changes it needs a label of its own: a bare column of coordinates says what it holds only
    to a reader who has already read the page it maps.

    It counts the blocks below, which is what the list has an entry for, and so says `change`
    rather than `provision`: a coordinate one event touched twice is two blocks and one
    provision, and the event's own facts line already states how many provisions were touched.
    Two numbers on one page under one noun would be read as one of them being wrong.

    The characters follow the count, summed over the same blocks, so the label says how much
    text this event moved as well as in how many places. It is the sum of exactly what the
    page below prints, never a second measurement of anything.

    `kept` is the version's alinea set, which each coordinate is labelled with; `None` where
    it is unknown prints every level.
    """
    inserted = sum(text.inserted for text in texts)
    deleted = sum(text.deleted for text in texts)
    lines = [
        Html(f'<nav class="touched" id="{INDEX_ID}" aria-label="Changes in this version">'),
        Html(
            f'<p class="small muted">{escape(count(len(entry.changes), "change"))} '
            f"in this version · {escape(f'+{inserted:,} −{deleted:,}')} characters</p>"
        ),
        Html("<ol>"),
    ]
    for emitted, anchor, text in zip(entry.changes, anchors, texts, strict=True):
        change = emitted.change
        title = title_span(change)
        lines.append(
            Html(
                f'<li class="{escape(weight_class(text))}">'
                f'<a href="#{escape(anchor)}"><span class="loc">'
                f"{escape(change.location.labelled(kept))}</span>{title}</a> "
                f"{kind_tag(change.change_type)} {magnitude_html(text)}</li>"
            )
        )
    lines.extend((Html("</ol>"), Html("</nav>")))
    return lines
