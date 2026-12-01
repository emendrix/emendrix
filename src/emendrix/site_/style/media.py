"""The two media that replace the screen's colours: paper and forced colours.

Last in the cascade, and here rather than with the chrome and the evidence they mostly undo
for one reason: an override beats a screen rule of the same specificity only by coming after
it, and the screen rules these override are spread across every module before this one. They
were split off `evidence` on 2026-09-18, when the forced-colours block joined the print block
and the two together had no room left there under the size cap. The seam is the medium: every
rule here answers "what happens when the page is not a screen in the site's own palette".

**Print.** Coming last is not enough on its own: a two-class or pseudo-class selector outranks
a one-class one whatever the order, so `.chg:target`, the two tinted verbatim blocks, the named
sides and the tinted note of the alert shape are named again rather than left to the blanket
line. The block takes the header's navigation, the search mount, the offer to connect an AI
and the pager off the page, drops the background tints that cost ink and say nothing on paper,
and keeps the disclaimer, which every user-facing output of this project carries. Paper is
white and ink is black, the one place the sheet names a colour that is not a token, because a
printed page has no scheme to follow.

**Forced colours.** The reader's system palette replaces every token, and anything drawn only
as a background vanishes, as the timeline's nodes once did. So every boundary that carries
meaning is redrawn in `CanvasText`, and the nodes on both rails are rings in the system colours
with `forced-color-adjust: none`, the newest still filled. The diff marks keep their underline
and strike-through, which is what they always said themselves with.

This text is minted, not escaped, like every module of the package.
"""

from __future__ import annotations

from typing import Final

__all__ = ["MEDIA"]

MEDIA: Final = """\
@media print {
  #search, header.bar nav, header.bar .account, header.bar .connect, .skip, .tabs, .ask,
  .copy, .copy-hint { display: none; }
  body { background: white; color: black; }
  main, header.bar, footer { max-width: none; padding-left: 0; padding-right: 0; }
  /* A scroll box cannot be scrolled on paper, so both indexes print whole. */
  .sidebar { max-height: none; overflow: visible; }
  .event-layout .touched { position: static; max-height: none; overflow: visible; }
  /* Navigation, like the header's: a permalink, a pinned line and a way back to the top or to
     the index of a sheet of paper are all instructions a printed page cannot carry out. */
  .permalink, .backtop, .context, .to-index, .pager, .tags-help, .define { display: none; }
  /* A search row's history strip is drawn from tints; its dates are written beside it. */
  .hit .strip { display: none; }
  /* A row cannot be opened on paper either, so the gathered ones print whole, for the reason
     both indexes do. Named with the same two classes the screen rule uses, since a shorter
     selector would not outrank it. */
  .quiet .chg > *:not(h3) { display: block; }
  .quiet .chg > .to-index { display: none; }
  .stat, .disclaimer, .sidebar, .touched, .diff, .verbatim, .lbl, .loop li, .tag
    { background: transparent; }
  /* Named again because a two-class or pseudo-class selector outranks a one-class one
     whatever the order: what these tints say is already written beside them, in the label
     above a whole inserted or deleted provision, in the name of each side, and in the
     fragment that brought a reader to one block. */
  .verbatim.ins, .verbatim.del, .lbl .side-before, .lbl .side-after, .chg:target
    { background: transparent; }
  .chg:target, .chg.step:target > h2 { box-shadow: none; }
  .glossary dt:target { background: transparent; box-shadow: none; }
  /* And the tinted note of the one shape that is an alert, for the same reason and by the
     same rule: what its tint says is written in it, in its lead and beside it in its tag. */
  .differ-kind .differ { background: transparent; }
  /* The tints inside a diff are the only ones that say something no word beside them does,
     so they stay, and nothing is redeclared for them: the screen rules already underline an
     insertion and strike a deletion, which is what a printer with no colour reads. */
  a { color: inherit; }
  /* The band is a tint and costs ink; its top rule is what says where the page begins. */
  .masthead { background: none; box-shadow: none; clip-path: none; border-image: none;
              border-top: 2px solid currentColor; }
  .version-masthead { background: none; box-shadow: none; clip-path: none; }
  /* An entry table cannot scroll on paper, so it prints whole; its marks keep their lines. */
  .entries-scroll { overflow: visible; }
}
/* Forced colours replace every colour with the reader's own, and a mark drawn only as a
   background vanishes. So every boundary that is the information becomes `CanvasText`, and the
   rail's nodes are drawn as rings the system palette keeps, the newest still filled. */
@media (forced-colors: active) {
  .tag, .elided, .disclaimer, .touched, .sidebar, .diff, .verbatim, #search input,
  form.searchbar input[type="search"], .named, .chip, .hit
    { border-color: CanvasText; }
  .tag--differ-kind, .differ-kind .differ { border-width: 2px; }
  .differ-kind .differ { border-left-width: 3px; border-left-color: CanvasText; }
  .event::before, .chg.step::before {
    background: Canvas; border-color: CanvasText; forced-color-adjust: none;
  }
  .event:first-of-type::before, .chg.step:first-of-type::before
    { background: CanvasText; }
  .diff ins, .excerpt--redline ins { text-decoration: underline; }
  .diff del, .excerpt--redline del { text-decoration: line-through; }
  /* The caption's shape is a fill, so it is drawn as a ring the system palette keeps. */
  .caption::before, .context p::before
    { background: Canvas; border-color: CanvasText; forced-color-adjust: none; }
  .masthead { border-image: none; border-top-color: CanvasText; }
  /* A transparent border is painted in the system colour too, so every other item's is
     drawn as the ground and only the current one stays underlined. */
  header.bar nav a { border-bottom-color: Canvas; }
  header.bar nav a[aria-current="page"] { border-bottom-color: CanvasText; }
  /* The account pages' states, each kept as a line: the current tab its underline, the
     current list and the chosen card a doubled border, the coverage dot a ring. */
  .tabs a { border-bottom-color: Canvas; }
  .tabs a[aria-current="page"] { border-bottom-color: CanvasText; }
  .lists a[aria-current="true"], .choice:has(input:checked)
    { border: 2px solid CanvasText; box-shadow: none; }
  .act-coverage::before { border: 1px solid CanvasText; }
  /* The search page's current scope keeps its underline, and a match its highlight. */
  .scope button { border-bottom-color: Canvas; }
  .scope button[aria-pressed="true"] { border-bottom-color: CanvasText; }
  mark { forced-color-adjust: none; background: Highlight; color: HighlightText; }
  /* A row's history strip as the rail draws its nodes: rings, the newest filled. */
  .hit .strip > span
    { background: Canvas; border: 1px solid CanvasText; forced-color-adjust: none; }
  .hit .strip > span:last-child { background: CanvasText; }
  header.bar .account, .panel, .banner, .choice, .danger-zone, .state-on, .state-off, textarea
    { border-color: CanvasText; }
  /* An entry table's grid and its differing cells, and the marks inside them. */
  .entries th, .entries td, .entries td.differs { border-color: CanvasText; }
  .entries ins { text-decoration: underline; }
  .entries del { text-decoration: line-through; }
  /* Connecting an AI client: every box keeps its edge, the chosen tile a doubled one and its
     check, and the chosen panel its heavier top edge. */
  .ask, .ask-q, .install pre, .copy, .picker a, .receives, .client[role="tabpanel"],
  ol.how > li::before { border-color: CanvasText; }
  .ask { border-left-color: LinkText; }
  header.bar .connect { border-color: LinkText; }
  header.bar .connect[aria-current="page"] { border-width: 2px; }
  .picker a[aria-selected="true"] { border: 2px solid Highlight; box-shadow: none; }
  .picker a[aria-selected="true"]::after { border-color: Highlight; }
  .client[role="tabpanel"] { border-top-color: Highlight; }
  .cx-help summary { color: LinkText; }
}
"""
