"""The search page's result rows: one row per answer, read like one of the site's own lists.

Right after `search` in the cascade, and relied on by nothing before it. A rule here may rely on
`base` (`.facts`, `.ext`), `identity` (`.caption`) and `account_pages`, whose `.strip` is the
account pages' summary row: the history strip below shares the name, so every rule for it is
scoped to `.hit` and resets what that rule sets.

The class names are a contract with the service's templates, listed by name in the style tests so
a rename fails there first. The markup they are written against:

- **The results** are `ol.hits` of `li.hit`. A row opens with `p.caption.caption--act`, the act's
  name in the act's colour and square, as the home page's version cards draw it, with its tags
  after it; then an `h3.hit-head` whose link holds the label and a `.ttl`; then a serif
  `p.excerpt` of the law's own words with `<mark>` on the matched terms.
- **A change row's excerpt** is `p.excerpt.excerpt--redline`, a short cut around the first
  difference, whose `del` and `ins` are drawn as the site's diff draws them.
- **The meta line** is one `p.meta` of facts and links, left-aligned, its ` · ` separators
  written by the service. A provision row's opens with `span.strip`, `aria-hidden`, holding one
  empty `span` per version that changed the unit, oldest first; the words after it carry the
  dates.
- **Under the row**, a `p.facts` says where the words matched when nothing shown marks them, a
  `p.also` names the same unit's other changes grouped under it, and a `p.twin` a textually
  similar unit.

A `<mark>` keeps its meaning without its tint by its weight, and under forced colours it is drawn
in the system's highlight pair. No colour is new: the caption takes `--type-act`, the redline
`--ins` and `--del`, the strip `--type-version` on a `--rule` hairline.

This text is minted, not escaped, like every module of the package.
"""

from __future__ import annotations

from typing import Final

__all__ = ["SEARCH_ROWS"]

SEARCH_ROWS: Final = """\
.hits { list-style: none; padding: 0; margin: 0 0 var(--space-4); max-width: 52rem; }
.hit { padding: var(--space-3) 0; border-top: 1px solid var(--rule); }
.hit > :last-child { margin-bottom: 0; }
.hit .caption { flex-wrap: wrap; margin-bottom: var(--space-1); }
.hit .caption .tag { margin-left: auto; }
/* The caption's word is the act's name, so its colour and shape are the act's. */
.caption--act { --type: var(--type-act); }
.caption--act::before { border-radius: 1px; }
.hit-head { margin: 0 0 var(--space-1); font-size: var(--text-h3); line-height: 1.3; }
.hit-head .ttl, .named h2 .ttl { font-weight: 400; color: var(--fg); }
.hit-head .ttl::before, .named h2 .ttl::before
  { content: "\\00b7\\00a0"; content: "\\00b7\\00a0" / ""; }
/* The law's own words, in the face the site keeps for them. */
.excerpt { max-width: var(--measure); margin: var(--space-1) 0 var(--space-2);
           font: 400 var(--text-legal)/1.55 var(--serif); }
/* The declarations of `.diff ins` and `.diff del`, repeated rather than shared: `evidence`
   comes later in the cascade, and a row's redline must not wait on the evidence module. */
.excerpt--redline ins, .excerpt--redline del
  { padding: 0 .1em; border-radius: 2px; color: var(--fg); }
.excerpt--redline ins { background: var(--ins); text-decoration: underline;
                        text-underline-offset: .2em; text-decoration-thickness: 1px; }
.excerpt--redline del { background: var(--del); text-decoration: line-through;
                        text-decoration-thickness: 1px; }
/* One line of facts and links, in reading order: nothing is pushed to the far edge. */
.hit .meta { margin: 0; font-size: var(--text-meta); line-height: 1.55; color: var(--muted); }
.hit .facts { margin: var(--space-1) 0 0; }
/* A small cousin of the act page's rail: discs on a hairline, the newest drawn larger so the
   strip ends where the history does. Scoped to `.hit` to undo the account pages' `.strip`. */
.hit .strip {
  display: inline-flex;
  flex-wrap: nowrap;
  align-items: center;
  gap: .35rem;
  margin: 0 var(--space-2) 0 0;
  padding: 0;
  vertical-align: -.05em;
  background: linear-gradient(var(--rule), var(--rule)) center / 100% 1px no-repeat;
}
.hit .strip > span { flex: none; width: .45rem; height: .45rem; border-radius: 50%;
                     background: var(--type-version); }
.hit .strip > span:last-child { width: .6rem; height: .6rem; }
/* A match is said by its weight as well as its tint. */
mark { background: var(--mark); color: var(--fg); font-weight: 600; }
.twin, .also { max-width: var(--measure); margin: var(--space-2) 0 0; padding-left: var(--space-4);
               border-left: 2px solid var(--rule); font-size: var(--text-meta); }
"""
