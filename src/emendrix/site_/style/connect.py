"""Connecting an AI client: the header's pill, the ask card, the `/connect/` page and its parts.

The pill is the one filled thing the header bar holds, and on `/connect/` it steps down to an
outline, since a link to the page a reader is on asks nothing of them. The bar pays for its
width: the navigation's gaps and the search box narrow on every screen, the label shortens and
the box narrows again below the shell width, and below 72rem the navigation takes the first row
alone so the search box, the pill and the account link wrap together and the account link is
never left on a row by itself. On a phone the first row keeps the wordmark and the scrolling
navigation, and the second holds the search box, the pill and the account link, the first two
44px tall; the box gives up its width to the other two, so the account link is never left on a
third row. The pill is never hidden at any width; only its long label is clipped where the
short one shows, so its accessible name stays whole.

The ask card is a tinted panel with a rule in the link colour down its start edge: its heading
row holds an outlined button, so the pill stays the one fill on screen, its questions follow on
one row, and its note closes it. Where an act's or an amending act's title block leaves its
right-hand column empty on a wide screen, the card takes that column and stacks.

The glyph and the chip are written for more than the one page: the chip is the
markup any page uses to offer a question to copy, and it keeps one box with or without the
script, because its right padding is the slot the script's copy glyph lands in. An install box
reserves the room for its copy button the same way, so enhancing a page moves nothing.

The address line is one row at desktop: a label, the endpoint's install box and a note, stacked
on a phone, where a one-line box keeps its copy button at its right. The picker is six tiles that
are in-page links without the script and tabs with it; the selected tile says so with a 2px edge
and a drawn check as well as a tint, so colour never says it alone, and only then is the chosen
panel one bordered surface under its tiles. Every block of the page holds to one 52rem column.
On this page alone a chip takes the speech-bubble corner of the question in "what your AI
receives", so the ask and the rows it is answered with read as one exchange; the shared chip
rule every other page's ask card reads keeps its plain corners.
The steps are a numbered rail. Every colour is a token, so both schemes come from the palette, and
the forced-colours and print rules for these components live in `media` with the others.

This text is minted, not escaped, like every module of the package.
"""

from __future__ import annotations

from typing import Final

__all__ = ["CONNECT"]

CONNECT: Final = """\
.cx-glyph { flex: none; width: 1rem; height: 1rem; fill: none; stroke: currentColor;
            stroke-width: 1.5; stroke-linecap: round; }
/* The copy mark, drawn here so the script adds a bare span: two offset squares, the back one
   an outline corner. Copied, the back square goes and the front one turns into a check. */
.cx-copy { position: relative; display: inline-block; flex: none; width: 1rem; height: 1rem; }
.cx-copy::before, .cx-copy::after { content: ""; position: absolute; box-sizing: border-box;
                                    width: .6rem; height: .6rem; border-radius: 2px; }
.cx-copy::before { left: .1rem; top: .1rem; border-top: 1.5px solid currentColor;
                   border-left: 1.5px solid currentColor; }
.cx-copy::after { right: .1rem; bottom: .1rem; border: 1.5px solid currentColor; }
.is-copied .cx-copy::before { display: none; }
.is-copied .cx-copy::after { right: .3rem; bottom: .25rem; width: .35rem; height: .65rem;
                             border-width: 0 1.75px 1.75px 0; border-radius: 0;
                             rotate: 45deg; }
.ask-q {
  position: relative; display: inline-block; max-width: 100%; box-sizing: border-box;
  padding: .4rem 2.1rem .4rem .75rem; margin: 0;
  background: var(--mark); color: var(--fg); border: 1px solid transparent;
  border-radius: var(--radius); font: 400 var(--text-meta)/1.4 var(--sans); text-align: left;
  quotes: none; -webkit-user-select: all; user-select: all; cursor: text;
}
.ask-q::before, .ask-q::after, .ask-q q::before, .ask-q q::after { content: none; }
button.ask-q { cursor: copy; -webkit-user-select: none; user-select: none; }
button.ask-q:hover { border-color: var(--edge); text-decoration: none; }
button.ask-q:focus-visible { outline: 3px solid var(--link); outline-offset: 2px; }
.ask-q .cx-copy { position: absolute; right: .6rem; top: 50%; translate: 0 -50%;
                  color: var(--muted); }
button.ask-q:hover .cx-copy, .ask-q.is-copied .cx-copy { color: var(--link); }
.ask-q.is-copied { border-color: var(--link); }
.copy-hint { display: block; margin: .35rem 0 0; font-size: var(--text-label); color: var(--fg); }

header.bar .connect {
  display: inline-flex; align-items: center; gap: .45rem; flex: none;
  padding: .45rem .95rem .45rem .75rem; border: 1px solid transparent;
  border-radius: var(--radius-pill); background: var(--link); color: var(--bg);
  font: 600 var(--text-meta)/1.4 var(--sans); text-decoration: none; white-space: nowrap;
}
header.bar .connect:hover { text-decoration: underline; text-underline-offset: .18em; }
header.bar .connect:focus-visible { outline: 3px solid var(--link); outline-offset: 2px; }
header.bar .connect[aria-current="page"] { background: transparent; color: var(--link);
                                           border-color: var(--link); }
header.bar .connect + .account { margin-left: calc(var(--space-2) - var(--space-4)); }
.connect-short { display: none; }

/* The top margin collapses into the block above, and there is none below, so the card moves
   what follows it by its own height. */
.ask {
  display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: .6rem var(--space-4);
  align-items: center; max-width: 62rem; margin: var(--space-3) 0 0;
  padding: .8rem var(--space-3) .75rem; background: var(--panel);
  border: 1px solid var(--rule); border-left: 4px solid var(--link); border-radius: var(--radius);
}
.ask-h { display: flex; align-items: center; gap: .5rem; grid-column: 1; margin: 0;
         font: 600 var(--text-body)/1.35 var(--sans); letter-spacing: 0; color: var(--fg);
         text-wrap: balance; }
.ask-h .cx-glyph { color: var(--link); }
.ask-go { grid-column: 2; grid-row: 1; margin: 0; }
.ask-go .button { white-space: nowrap; padding: .4rem .95rem; }
.ask-qs { display: flex; flex-wrap: wrap; gap: var(--space-2); grid-column: 1 / -1; margin: 0;
          padding: 0; list-style: none; }
.ask-note { grid-column: 1 / -1; max-width: none; margin: 0; font-size: var(--text-label);
            line-height: 1.45; color: var(--muted); }

.cx-lede { max-width: 52rem; font-size: var(--text-lede); line-height: 1.5;
           margin: 0 0 var(--space-4); }
.endpoint { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-2) var(--space-3);
            max-width: 52rem; margin: 0 0 var(--space-5); }
.endpoint-label { font: 600 var(--text-meta)/1.4 var(--sans); color: var(--muted); }
.endpoint-note { margin: 0; font-size: var(--text-meta); color: var(--muted); }
.install { position: relative; max-width: 52rem; margin: var(--space-2) 0 var(--space-3); }
.endpoint .install { flex: 0 1 26rem; margin: 0; }
.install pre {
  margin: 0; padding: .7rem 6.5rem .7rem .9rem;
  background: var(--panel); color: var(--fg); border: 1px solid var(--edge);
  border-radius: var(--radius); font: 400 .875rem/1.55 var(--mono);
  white-space: pre-wrap; overflow-wrap: anywhere;
}
.install code { font: inherit; background: none; padding: 0; -webkit-user-select: all;
                user-select: all; }
.copy {
  position: absolute; top: .4rem; right: .4rem;
  display: inline-flex; align-items: center; gap: .35rem; min-height: 2rem;
  padding: .3rem .65rem; border: 1px solid var(--edge); border-radius: var(--radius);
  background: var(--bg); color: var(--fg); font: 600 var(--text-label)/1.2 var(--sans);
}
.copy:hover { border-color: var(--link); color: var(--link); text-decoration: none; }
.copy.is-copied { border-color: var(--link); color: var(--link); }

.picker ul { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: var(--space-2);
             max-width: 52rem; margin: 0 0 var(--space-2); padding: 0; list-style: none; }
.picker a { position: relative; display: flex; flex-direction: column; gap: .15rem; height: 100%;
            box-sizing: border-box; padding: .7rem .85rem .75rem; border: 1px solid var(--edge);
            border-radius: var(--radius); background: var(--panel); color: var(--fg);
            text-decoration: none; }
.picker a b { padding-right: 1.1rem; font-weight: 600; font-size: var(--text-body);
              line-height: 1.3; }
.picker a span { font-size: var(--text-label); line-height: 1.35; color: var(--muted); }
.picker a:hover { border-color: var(--link); }
.picker a:hover b { color: var(--link); }
.picker a:focus-visible { outline: 3px solid var(--link); outline-offset: 2px; }
/* One pixel more edge, one pixel less padding: selecting a tile moves nothing. */
.picker a[aria-selected="true"] { border: 2px solid var(--link); background: var(--mark);
                                  padding: calc(.7rem - 1px) calc(.85rem - 1px)
                                           calc(.75rem - 1px); }
.picker a[aria-selected="true"]::after { content: ""; position: absolute; top: .7rem;
  right: .8rem; width: .35rem; height: .65rem; border: solid var(--link);
  border-width: 0 1.75px 1.75px 0; rotate: 45deg; }
.picker a[aria-selected="true"] b { color: var(--fg); }

.client { max-width: 52rem; margin: 0 0 var(--space-5); }
.client[hidden] { display: none; }
.client > h3 { font-size: var(--text-h3); margin: 0 0 var(--space-2); }
/* Boxed only once the script has made the tiles tabs: without it six panels stack unboxed. */
.client[role="tabpanel"] { padding: var(--space-4); background: var(--panel);
  border: 1px solid var(--edge); border-top: 3px solid var(--link); border-radius: var(--radius); }
.client[role="tabpanel"] > :last-child { margin-bottom: 0; }
.client[role="tabpanel"] .install pre { background: var(--bg); }
.client-note { margin: 0 0 var(--space-3); font-size: var(--text-meta); line-height: 1.5; }
.client-note strong { font-weight: 600; }
ol.how { counter-reset: how; list-style: none; margin: 0 0 var(--space-3); padding: 0; }
ol.how > li { counter-increment: how; position: relative; padding: 0 0 var(--space-3) 2.6rem; }
ol.how > li::before {
  content: counter(how); position: absolute; left: 0; top: .05rem;
  display: grid; place-items: center; width: 1.7rem; height: 1.7rem; border-radius: 50%;
  border: 1px solid var(--edge); background: var(--panel); color: var(--fg);
  font: 600 var(--text-meta)/1 var(--sans);
}
ol.how > li:not(:last-child)::after { content: ""; position: absolute; left: .85rem; top: 2rem;
                                      bottom: .3rem; border-left: 1px solid var(--rule); }
ol.how strong { font-weight: 600; }
ol.how > li > .install:last-child { margin-bottom: 0; }
.checked, .scope-note { max-width: 52rem; }
.checked { margin: 0; font-size: var(--text-label); color: var(--muted); }
.button--big { display: inline-flex; align-items: center; gap: .5rem; padding: .7rem 1.25rem;
               font-size: var(--text-body); }

.asks { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--space-4);
        max-width: 52rem; margin: 0 0 var(--space-5); }
.asks h3 { margin: 0 0 var(--space-2); font-size: var(--text-meta); color: var(--muted);
           letter-spacing: .01em; }
.asks ul { display: grid; gap: var(--space-3); margin: 0; padding: 0; list-style: none; }
.asks .ask-q { display: block; width: 100%; }
.asks .ask-q, .verify .ask-q { border-radius: var(--radius) var(--radius) 0 var(--radius); }
.verify { max-width: 52rem; margin: 0 0 var(--space-4); }
.verify h3 { margin: 0 0 var(--space-2); font-size: var(--text-body); }
.verify-q { margin: 0 0 var(--space-2); }
.verify-expect { margin: 0 0 var(--space-2); font-size: var(--text-meta); color: var(--fg); }
.cx-help { font-size: var(--text-meta); }
.cx-help summary { cursor: pointer; color: var(--link); }
.cx-help summary:focus-visible { outline: 3px solid var(--link); outline-offset: 2px; }
.cx-help ul { margin: var(--space-2) 0 0; padding-left: 1.1rem; line-height: 1.6; }
.cx-help code { font-family: var(--mono); font-size: .8125rem; overflow-wrap: anywhere; }

.receives { max-width: 52rem; margin: 0 0 var(--space-5); border: 1px solid var(--rule);
            border-radius: var(--radius); background: var(--panel); }
.receives figcaption { padding: .6rem var(--space-3); border-bottom: 1px solid var(--rule);
                       font-size: var(--text-label); color: var(--muted); }
.receives figcaption b { color: var(--fg); }
.rx-q { display: flex; justify-content: flex-end; margin: 0;
        padding: var(--space-3) var(--space-3) 0; }
.rx-q span { padding: .5rem .85rem; border-radius: var(--radius) var(--radius) 0 var(--radius);
             background: var(--mark); font-size: var(--text-meta); }
.rx-call { margin: var(--space-3) var(--space-3) var(--space-2); font-size: var(--text-meta);
           color: var(--muted); }
.rx-call code { font-family: var(--mono); font-size: .8125rem; color: var(--fg); }
.rx-rows { margin: 0 var(--space-3) var(--space-3); padding: 0; list-style: none;
           border-left: 2px solid var(--edge); }
.rx-rows li { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: .1rem var(--space-3);
              padding: .55rem 0 .55rem .9rem; border-bottom: 1px solid var(--rule); }
.rx-rows li:last-child { border-bottom: 0; }
.rx-what { font-weight: 600; font-size: var(--text-meta); }
.rx-facts { grid-column: 1; font-size: var(--text-label); color: var(--muted); }
.rx-rows .tag { grid-column: 2; grid-row: 1 / span 2; align-self: center; }
.rx-foot { max-width: none; margin: 0; padding: .6rem var(--space-3);
           border-top: 1px solid var(--rule); font-size: var(--text-label); color: var(--muted); }

.scope2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-4);
          max-width: 52rem; margin: 0 0 var(--space-4); }
.scope2 h3 { margin: 0 0 var(--space-2); font-size: var(--text-body); }
.scope2 ul { margin: 0; padding-left: 1.1rem; font-size: var(--text-meta); line-height: 1.6; }
.scope-note { margin: 0 0 var(--space-4); font-size: var(--text-meta); color: var(--fg); }

@media (max-width: 40rem) {
  .picker ul { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .picker a { min-height: 44px; }
  .asks, .scope2 { grid-template-columns: minmax(0, 1fr); gap: var(--space-3); }
  .verify .ask-q { display: block; width: 100%; }
  /* A list item, not a flex box: only a list item keeps the disclosure triangle. */
  .cx-help summary { display: list-item; box-sizing: border-box; min-height: 44px;
                     padding-block: .7rem; }
  .install pre { padding-right: .9rem; padding-top: 3.4rem; }
  .install--line pre { padding-top: .7rem; padding-right: 6.5rem; }
  .copy { min-height: 44px; min-width: 44px; justify-content: center; }
  .install--line .copy { top: 50%; translate: 0 -50%; }
  .endpoint-label { flex-basis: 100%; }
  .endpoint .install { flex: 1 1 100%; }
  .client[role="tabpanel"] { padding: var(--space-3); }
  .ask-q { min-height: 44px; }
  header.bar .connect { order: 2; min-height: 44px; box-sizing: border-box;
                        padding: 0 .9rem 0 .75rem; margin-left: auto; }
  header.bar .connect + .account { margin-left: 0; }
  #search input { min-height: 44px; }
  /* A small basis the box grows from: wider than what the navigation's row leaves, so it never
     joins that row, and narrow enough that the pill and the account link fit beside it. */
  #search, header.bar:has(> .account--in) #search { flex: 1 1 4.5rem; min-width: 0; order: 1; }
  .ask { grid-template-columns: minmax(0, 1fr); gap: .6rem;
         padding: .8rem var(--space-3) var(--space-3); }
  .ask-h { align-items: flex-start; }
  .ask-h .cx-glyph { margin-top: .2rem; }
  .ask-go { grid-column: 1; grid-row: 3; }
  .ask-go .button { display: block; padding-block: .7rem; text-align: center; }
  .ask-qs li:nth-child(n+2) { display: none; }
  .ask-qs .ask-q { display: block; width: 100%; }
  .rx-rows li { grid-template-columns: minmax(0, 1fr); }
  .rx-rows .tag { grid-column: 1; grid-row: auto; justify-self: start; }
}
@media (min-width: 40.01rem) and (max-width: 64rem) {
  .picker ul { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
/* Clipped, never hidden: where the short label shows, the long one is still the link's name. */
@media (max-width: 79.99rem) {
  .connect-long { position: absolute; width: 1px; height: 1px; margin: -1px; padding: 0;
                  overflow: hidden; clip-path: inset(50%); white-space: nowrap; border: 0; }
  .connect-short { display: inline; }
}
@media (min-width: 40.01rem) and (max-width: 79.99rem) { #search { flex-basis: 12rem; } }
@media (min-width: 40.01rem) and (max-width: 71.99rem) {
  header.bar nav { flex-basis: calc(100% - 8rem); }
}
@media (min-width: 64rem) {
  .intro { display: grid; grid-template-columns: minmax(0, 1fr) 23rem; gap: var(--space-5);
           align-items: start; margin-bottom: var(--space-4); }
  .intro-text > :last-child { margin-bottom: 0; }
  .ask--aside { grid-template-columns: minmax(0, 1fr); margin: 0; }
  .ask--aside .ask-go { grid-column: 1; grid-row: 3; }
  .ask--aside .ask-go .button { display: block; padding-block: .55rem; text-align: center; }
  .ask--aside .ask-qs { flex-direction: column; }
  .ask--aside .ask-q { display: block; width: 100%; }
}
"""
