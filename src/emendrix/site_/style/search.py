"""The search page: its box, its controls and filters, the answer card and the ways in.

After `account_pages` in the cascade and relied on by nothing before it; the result rows follow
it in `search_rows`. A rule here may rely on `forms` (fields, `button`, `.secondary`,
`form.stack`), `tags`, `identity` (`.masthead`, `.caption`) and `pages` (`.doors`). The page is
rendered by a search service into the account shell, which links this sheet and nothing else, so
every look that page has is defined here and the service carries no CSS of its own. Its pages
run no script, so every interaction is a form submission, a `<details>` or a `:has()` selector,
and nothing here waits on one.

The class names are a contract with the service's templates, listed by name in the style tests so
a rename fails there first. The markup they are written against:

- **The box** is `form.searchbar` holding its label, the `input[type="search"]`, the submit
  button and a `.hint` paragraph, all as direct children: the field and the button share the
  first row, and anything else takes a row of its own.
- **The controls** are one `.controls` row under one rule, holding a form whose `.scope` holds
  one `<button>` per scope, the current one `aria-pressed="true"` and told by weight and an
  underline, never by colour alone, then the filters.
- **The filters** are `details.refine`, whose `summary` says "Filters" and names the current
  ones in a `span`, holding a `.panel` with a `form.stack` whose buttons sit in an `.actions`
  row. Closed, the summary is a quiet text control at the row's end; open, the details takes the
  whole width under the tabs, so the panel never covers the results. Applied filters repeat as
  `.chips`, each `.chip` a submit button whose words say what it removes.
- **The answer card** is `.named` with a variant, `.named--provision`, `.named--act`,
  `.named--substance` or `.named--missing`, holding a caption, a heading, an excerpt and facts
  and an `.actions` row.
- **The example searches**, when there is no query, are `.doors.ways`, each door holding an
  `.examples` row of one-line forms that wraps.

The header's own box is hidden on this page by `:has()`, the one place the sheet hides
`#search`, because a page that shows two search boxes asks a reader which one is the search. No
colour is new: the masthead takes the index look. The first heading after the search masthead
sits close under the controls, at the size of a row's heading so the results are what the eye
lands on: the controls keep no margin, the masthead pads its foot by `--space-3` and that
heading's top margin shrinks to `--space-3`, so the masthead's own `--space-4` margin decides the
gap: 16px + 24px = 40px at every width.

This text is minted, not escaped, like every module of the package.
"""

from __future__ import annotations

from typing import Final

__all__ = ["SEARCH"]

SEARCH: Final = """\
/* One search box per page: on the search page the page's own box is the search. */
body:has(.masthead--search) header.bar #search { display: none; }
form.searchbar { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: var(--space-2);
                 align-items: stretch; max-width: 52rem; margin: 0 0 var(--space-3); }
form.searchbar > :not(input, button, .visually-hidden) { grid-column: 1 / -1; margin: 0; }
/* Two classes and an attribute, so it outranks the stacked form's field rule and lifts its cap. */
form.searchbar input[type="search"] {
  width: 100%;
  max-width: none;
  min-height: 3rem;
  margin: 0;
  padding: .5rem .9rem;
  border: 1px solid var(--edge);
  border-radius: var(--radius);
  background: var(--panel);
  color: var(--fg);
  font: 400 var(--text-lede)/1.3 var(--sans);
}
form.searchbar input[type="search"]::placeholder { color: var(--muted); opacity: 1; }
form.searchbar input[type="search"]:focus-visible
  { outline: 3px solid var(--link); outline-offset: 1px; }
form.searchbar button { min-height: 3rem; padding: 0 var(--space-4); }
form.searchbar .hint { font-size: var(--text-meta); color: var(--muted); }
.scope { display: flex; flex-wrap: wrap; gap: 0 var(--space-4); margin: 0 0 var(--space-3);
         border-bottom: 1px solid var(--rule); }
.scope button {
  margin-bottom: -1px;
  padding: .6rem 0;
  border: 0;
  border-bottom: 2px solid transparent;
  border-radius: 0;
  background: transparent;
  color: var(--fg);
  font-weight: 400;
}
.scope button[aria-pressed="true"] { font-weight: 600; border-bottom-color: var(--link); }
/* The tabs and the filters share one row and its rule; an open panel wraps to the full width. */
.controls { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 0 var(--space-4);
            max-width: 52rem; margin: 0 0 var(--space-3); border-bottom: 1px solid var(--rule); }
.controls .scope { border-bottom: 0; margin: 0; }
.controls form { margin: 0; }
.refine { max-width: 52rem; margin: 0 0 var(--space-4); }
.controls .refine { margin: 0 0 0 auto; }
.controls .refine[open] { flex-basis: 100%; margin-left: 0; }
/* The results sit close under the controls; other pages keep the shared rhythm. */
.masthead--search { padding-bottom: var(--space-3); }
.masthead--search .controls { margin-bottom: 0; }
.masthead--search ~ h2 { margin-top: var(--space-3); font-size: var(--text-h3); }
/* A quiet control set like the tabs beside it, so the two share a baseline. */
.refine > summary { padding: .6rem 0; color: var(--link); cursor: pointer;
                    font: 600 var(--text-meta)/1.4 var(--sans); }
.refine > summary span { color: var(--muted); font-weight: 400; }
.refine > .panel { padding: var(--space-3); }
.refine form.stack { max-width: none; margin: 0; }
.refine .actions { grid-column: 1 / -1; }
.actions { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-2) var(--space-4);
           margin: 0; }
.chips { display: flex; flex-wrap: wrap; gap: var(--space-2); list-style: none; padding: 0;
         margin: 0 0 var(--space-3); }
.chips li, .chips form { margin: 0; }
.chip {
  display: inline-flex;
  align-items: center;
  gap: .4rem;
  min-height: 2rem;
  padding: .2rem .7rem;
  border: 1px solid var(--edge);
  border-radius: 999px;
  background: transparent;
  color: var(--link);
  font: 600 var(--text-meta)/1.3 var(--sans);
}
/* The cross is drawn and silent; the chip's words say what it removes. */
.chip::after { content: "\\2715"; content: "\\2715" / ""; font-size: .8em; }
.scope button:focus-visible, .chip:focus-visible, .refine > summary:focus-visible
  { outline: 3px solid var(--link); outline-offset: 2px; }
.named {
  --type: var(--muted);
  max-width: 52rem;
  margin: 0 0 var(--space-4);
  padding: var(--space-4);
  background: var(--panel);
  border: 1px solid var(--rule);
  border-top: 4px solid var(--type);
  border-radius: var(--radius);
}
.named--provision { --type: var(--type-provision); }
.named--act, .named--substance { --type: var(--type-act); }
/* Nothing was found at the place named: a dashed boundary, as a tag with no text has. */
.named--missing { border: 1px dashed var(--edge); border-top: 4px solid var(--edge); }
.named--missing .caption::before { display: none; }
.named h2 { margin: 0 0 var(--space-2); font-size: var(--text-h3); line-height: 1.3; }
.named > :last-child { margin-bottom: 0; }
.named--provision .caption::before { width: .45rem; height: .9rem; border-radius: 1px; }
.doors.ways .examples { display: flex; flex-wrap: wrap; gap: var(--space-2);
                        margin: var(--space-2) 0 0; }
.doors.ways .examples form { margin: 0; }
@media (min-width: 40rem) {
  .refine form.stack { grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr)); }
}
/* A phone stacks the button under the field, and every control is a full finger high. */
@media (max-width: 40rem) {
  form.searchbar { grid-template-columns: minmax(0, 1fr); }
  form.searchbar button { width: 100%; }
  .scope button, .refine > summary { min-height: 44px; }
  .chip { min-height: 2.75rem; }
}
"""
