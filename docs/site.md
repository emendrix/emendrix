# The site: a static reference tool, no backend, one script

What `emendrix site build` writes, what it deliberately does not write, and which flags decide
whether the absolute-address layer exists at all. The static site has no backend; an optional
account service can stand beside it on the same host, and `--accounts` is the one flag that links
to it ([`./accounts.md`](./accounts.md)). Start at [`../README.md`](../README.md) for how
to run it; the artifacts it renders are described in [`./output-format.md`](./output-format.md).
It reads the changelog repository (the events under each act, the registers beside them and the
twin maps under `twins/`), the watchlist and the newest committed evaluation report, and nothing
else: no page is built from the network or from the text store.

```bash
uv run emendrix site build --out site/ \
    --changelogs ~/regulatory-changelog \
    --site-url https://changes.example.invalid \
    --repo-url https://example.invalid/emendrix \
    --changelogs-url https://data.example.invalid/changelogs
```

A directory of files, not a page:

```
index.html            search, the latest versions, the one measured claim, and the ways to take the record away
404.html              the page a mistyped address gets, with a way back
acts/index.html       every watched act, by the sector the watchlist gives it, with a jump list
acts/<celex>/         one page per act: the whole watched history, newest first, as cards
acts/<celex>/<key>/   one page per version: its masthead, the changes and the verbatim text
acts/<celex>/<prov>/  one page per touched provision: its history, newest first
amendments/           every amending act a committed event names, newest first, grouped by year
amendments/<celex>/   one page per amending act: every watched act it amended, and what it moved
dates/                every date in the amended texts that has not arrived yet, by sector, nearest first
about/                who runs the site, how current the corpus is, and what it does here
methodology/          the metrics table with its caveats, the loop, the glossary of the site's words
feeds/                what the feeds are and where they are, by sector
feeds/all.xml         every amendment event, as Atom
feeds/<celex>.xml     one act's events, for a reader who watches only that act
feeds/acts/<celex>/<prov>.xml       one touched provision's changes, newest first, as Atom
feeds/acts/<celex>/provisions.opml  every provision feed of one act, for a feed reader's import
api/                  the JSON API: three ways in, its layout, its fields, the MCP server, and a CI example
api/v1/catalogue.json every watched act's names, and the address of each of its pages and its feed
api/v1/amending.json  every amending act a committed change names: its number, title, label, page and the acts it changed
api/v1/schema/        the JSON Schema of each document the API serves, one file each
api/v1/substances.json  every CAS and EC number with a page, and every Index No landing on one
api/v1/substances/<scheme>-<value>.json  one number's entries and changes as data
api/v1/twins/<pair>.json  one committed twin map, its bytes unaltered
connect/              how to connect an AI client to the MCP server, step by step, and what to ask it
substances/           every act whose table entries print a CAS or EC number, counted, and the lookup
substances/acts/<celex>/  one act's numbers, sorted, 2,000 to a page, continued under 2/, 3/ ...
substances/<scheme>-<value>/  one number: where it appears now, and every change to those entries
twins/                every pair of acts whose provisions are compared, when a twin map is committed
twins/<pair>/         one pair of acts: every pair of provisions with its score, and those with none
twins/<pair>/<prov>/  one pair of provisions differing beyond numbering: only where their texts differ
robots.txt            what crawlers may read, and where the sitemap index is
llms.txt              what the site offers a model, and how to fetch the record instead of the pages
.well-known/api-catalog       the RFC 9727 catalog naming the MCP endpoint and the JSON API
.well-known/ai-catalog.json   the AI Catalog listing the MCP server's card
sitemap.xml           every page, with the date its content last moved
sitemap-substances.xml  every canonical substance page and every act's list of numbers
sitemap-twins.xml     the twins index, every pair of acts' index and every twin page
sitemap_index.xml     the one address a search engine is given, naming the three sitemaps
search-index.json     act and instrument names, aliases, CELEX numbers, touched provisions and their titles
substance-index.json  every CAS, EC and Index number an entry prints, fetched only when a query can use it
search.<digest>.js    the one script; style.<digest>.css is the one stylesheet
sans-400.<digest>.woff2, sans-600.<digest>.woff2, serif-400.<digest>.woff2
                      the three self-hosted faces the stylesheet loads
icon.svg              the favicon; og.png is the link-preview card
```

**The stylesheet, the script and the three font files carry a digest of their own bytes in
their names**, and that is a caching decision.
An edge that gives an asset a one-day lifetime will happily serve yesterday's stylesheet beside
today's pages, which is what the live site did on 2026-09-04: the edge held 14 424 bytes of CSS
where the origin had 22 056, so a layout that had shipped was invisible until somebody purged
the cache by hand. A name that moves with the content makes that unrepresentable: a build that
changes the bytes writes a new URL and a build that does not leaves the URL alone, so an asset
may be cached for as long as the edge likes and no deploy needs a purge.

The other four keep fixed names on purpose. `search-index.json` and `substance-index.json`
change on every build and are served with the short lifetime the pages carry, and the script
fetches each by a path relative to the site root. `icon.svg` and `og.png` are identity rather than code: a link-preview image whose
address moves breaks the card every social site has already cached for the pages that name it.
**They are the one part of the tree that still needs a manual purge**, so an operator who
changes either should purge that one path at the edge and expect previews to refresh slowly.

The builder writes its own files and deletes nothing, so a rebuild into a directory a previous
build wrote leaves the previous stylesheet, script and fonts beside the new ones: a few unreferenced
kilobytes, harmless, and useful for the seconds in which a reader is still loading a page that
names them. Sweep them whenever the directory is worth tidying, or let a deployment that
replaces the directory whole do it.

**The fonts are the site's own files, and so the no-third-party promise holds.** Two open-licence
families, chosen on 2026-09-18, subset to the characters the corpus and the site use and committed
as WOFF2 under `src/emendrix/site_/static/fonts/`, beside their SIL Open Font License 1.1 texts
and a README naming each upstream file by release, URL and SHA-256. `scripts/subset_fonts.py`
regenerates them from those upstream files and refuses one whose hash differs; the build copies
the committed bytes and subsets nothing. The serif (Source Serif 4, renamed "Emendrix Serif" as
the licence requires of a modified copy) is only ever the law's own words: official titles,
provision text and diffs. The sans (IBM Plex Sans, renamed "Emendrix Sans") is always the site
speaking. Three files, 66,268 bytes, against a budget of 180 KB and four files that a test holds.
The stylesheet loads each by a bare relative `url()`, which resolves against the stylesheet at the
root, so the tree still works from a subpath and from `file://`; a server's content security
policy has to allow `font-src 'self'` for them. Every face swaps in over a metric-matched system
fallback, so text is readable before a font arrives and wherever one is refused. Firefox refuses a
font file above the page's own directory under `file://`, so a local copy opened there reads in the
fallback below the root, which keeps the layout.

**Colour is spent semantically and nowhere else**, and every colour is a lower-case `#rrggbb`
token declared in both schemes in `style/tokens.py`, which a test enforces by computing WCAG 2.1
contrast over every pair the sheet paints: 4.5:1 for text and 3:1 for a component boundary, in
both schemes. The families are the ground and its text, the two diff tints, one hue for links and
one kept visibly apart from it for an alert, one colour per kind of change with a neutral pair
for provenance, and one colour per page type. Colour never carries a meaning alone: an insertion
is also underlined and a deletion struck through, and a word, a glyph or a border style always
says what a colour says. `scripts/make_og_image.py` and `static/icon.svg` copy a few of the light
values by hand and move in the same commit as they do.

Four things about that tree are not visible in the listing. Every page states its own canonical
address, so the two ways a static host serves one page, with and without the `index.html`, do not
read as two pages. Every page advertises the feeds that cover it in its `<head>`, so a reader's
feed reader finds them from a visit rather than from the feeds page. `sitemap.xml`, `sitemap_index.xml` and
that whole head block, canonical, Open Graph, Twitter card and JSON-LD alike, need an absolute
address and are omitted entirely without `--site-url`, which is the rule the feeds already follow;
`robots.txt` and the favicon link need no base and are written either way, so the only thing
`robots.txt` loses is its `Sitemap:` line. That line names the index rather than the sitemap, and
the index names the sitemap: one address for a search engine to keep, behind which the sitemap may
be split or renamed without the submitted address moving. `robots.txt` allows every path except
the account service's `/account/` and `/u/`, listed before `Allow: /` so that a parser applying
the first matching rule reads them too: each act and provision page links its own
`/account/watch` address, and a crawler walking them reaches per-reader pages never worth indexing. And every `<lastmod>` comes from the
corpus, an act's newest event or the report's run date, never from the build clock, so a rebuild
that changed nothing tells a crawler nothing changed, and an act nothing has happened to yet
carries no `<lastmod>` at all rather than a guessed one.

No `<lastmod>` is ever later than the date the build was made for. An act's newest event is dated
by the day its changes take effect, and a consolidation is routinely notified before it applies,
so the corpus can hand the sitemap a date that has not arrived. A page's content cannot have moved
after the build that wrote it, so such a date is left out and the newest date the build can stand
behind is published instead; where a page has none, it carries no `<lastmod>`, which is the answer
a quiet act already gets. Clamping to the build date would be worse than omitting: it would stamp
every affected URL with the one value this file refuses to put in a `<lastmod>`.

The evidence is on the site rather than behind a link out of it, one page per version. An act's
own page is the timeline: a version card per version, headed by the version's name as its one
link, carrying the anchor every feed entry was published under. That split is a weight decision: an act's history is
unbounded and one backfilled act served 6.1 MB as a single page, where an event is bounded by
one consolidation. The event page lists the provision changes with the sentences that survived
the citation gate, and each change opens onto the before and after text in full: a **unified
word diff** computed at build time by
`difflib.SequenceMatcher` over whitespace-split tokens, with deleted and inserted spans marked in
place. Below a similarity of 0.5 the texts are shown stacked instead, labelled as too different
to diff inline, because an inline rendering of a rewrite is noise wearing the clothes of a
comparison. The stored text is never touched: the diff is a comparison-time rendering, the same
category as the whitespace handling inside the comparison functions.

**Every comparison is word by word, however large the text.** One run of the matcher over an annex
of 266 000 words takes half a minute, so above 20 000 words the lines that hold the same words are
matched first and the matcher runs only between them (`site_/aligning.py`). Lines are compared by
their words: a consolidation often breaks the same table into lines differently from the one before
it, and a moved line break is not a change. Where less than half of the shorter side of a stretch
survives, the stretch is shown as replaced whole. Until 2026-12-26 a large text was compared by its
lines as printed, so a moved line break marked the whole line, and character counts for large
provisions before and after that date are not comparable.

Every change, and the index entry that points at it, carries a figure such as `+1,204
−318`, opening the facts line under the change's heading on an event page: the characters the comparison below it marked inserted and deleted. It is measured on that one
comparison rather than computed again, it is labelled `characters` wherever it is totalled, and
it is **not a measure of legal effect**, which the methodology page states in full; the index
gives each link a weight by decade of characters so a page of forty-five changes shows where
the text actually moved.

An event of six changes or more opens with an index of the provisions it touched, and from
60rem wide that index is a sticky column beside the changes rather than a block above them, so a
reader forty blocks down can still see the map. Narrower than that it is a grid of coordinates,
each marked by its kind's glyph (`+` inserted, `−` deleted, `#` renumbered, `»` deferred,
unmarked for modified) with the kind's words kept in the accessibility tree at no size, which
costs a few lines where a column would cost a screen.

**Long pages keep their place.** `INDEX_ABOVE` in `pages/event_index.py` is the one threshold
for every device a long version page carries, so a page never has half of them: the index, with
`id="changes-index"`; a context bar under the version's masthead (`pages/context_bar.py`),
one line naming the act as a link to its page, the version by its name and `Index`, pinned to
the top of the screen with `position: sticky` as the page scrolls; an `Index` link closing
every change, gathered rows with no text included, where it shows when the row opens; and
`Back to top` at the foot, each with its arrow drawn by the sheet. The bar is a `<div>` holding a `<p>`, not a landmark, since the
page already names four, and it follows the masthead in the markup so a keyboard reader meets it
once. Nothing scrolls under it: the page's `scroll-padding-top` is the bar's height wherever the
bar exists, so a fragment link and a link reached by the keyboard both land below it, and the
sticky index column starts below it too. The bar and every `Index` link are hidden in print. All of
it is CSS; the site's one script does none of it. From one to five changes the page carries
none of these; its masthead names the changes on one line instead, so every page with changes
maps them near its top, and zero prints neither.

Every change heading, on an event page and on a
provision page alike, ends with a `§` permalink to that change's own anchor, which is the
anchor both pages already publish. Its accessible name is `Link to this change`, and a `title`
carrying the same words says what the symbol is to a sighted reader on hover. The citations a change's sentences carry are printed once
for the change, in first-mention order and deduplicated by the pair of address and label,
rather than after every sentence: a change whose sentences all cite the same before-and-after
pair used to print that pair once per sentence. **This is a rendering decision and nothing
below the page moves**: the committed Markdown and JSON keep every citation on the sentence
that carried it, which is the form the citation gate resolves and the eval harness counts.

The same changes are published a second way, under the provision. `acts/<celex>/<prov>/` is one
coordinate's whole history, newest first: a step per event that touched it, each with the date
and its clock, linked to that version's page, the change type, the instrument that made it, the
applies-from line and the sentences that survived the gate. The path segment is the slug of the canonical location string
(`ar-6`, `an-xvii`, and `an` or `tit` for a change keyed to a whole annex or title), never a
human reading of it, because a second numbering for one coordinate is a second thing to keep in
step and the published corpus writes both `AN 4` and `AN IV`. Since 2026-10-08 the pipeline
reads a legacy `AN 4` as the `AN IV` the markup names, but changelogs published before that date
keep `AN 4` until `emendrix repair signals` corrects them forward, so the site still meets both.
**The newest step carries its verbatim text
in full and every older step links the block on the event page that holds its own**: one
committed change carries 4.1 million characters of before-and-after text and one coordinate has
been touched by 47 events, so a page repeating the evidence per step would multiply the heaviest
page on the site by its own history. The step ids are the anchors the event pages already
publish, so nothing addressable moved when these pages arrived.

Where a change moved a machine-readable date, the event page and the provision page print those
dates under its applies-from line: the dates its new text names and the ones its old text named,
in the ISO form, as the parser read them off the source's own date markup and never as a reading
of what any of them governs. The act's own page gathers every one of them under **Dates the
amended text names**, sorted by the date rather than by the event, each row linking the
provision's page and the change block that moved it, and folded behind a summary above twelve
rows. It is a list of dates the text contains and never a schedule: whether a provision applies
from one of them is stated for each change under "applies from" and nowhere else, which is the
line the section's own lede points at.

Every event that does name an amending act says which one, on every surface it appears on: the
version page's `<title>`, its description and its masthead, the act page's version card, the
front page's card, the acts index row's date fact and the Atom entry's title and summary. The
name is, in order, the short name the watchlist declares under `[[amending_acts]]`, the official
number rendered from the CELEX by the numbering convention in force for its year
(`Regulation (EU) 2020/561`, `Directive (EU) 2015/2366`), and the key itself; the reading happens
at the CLI boundary, which is the one place in the site generator allowed to know what a CELEX
is. **An amending act is named one way and goes one place**: `Made by X` on a version and
`Amended by X` on a provision's step both link X's page on this site, the key follows as a small
identifier, and EUR-Lex follows that as a secondary link. Every link to EUR-Lex on the site,
these, the one on an amending act's own page, an act's and a provision history's own and the
disclaimer's, is written by `site_/outbound.py`, drawn with an arrow by the sheet and announced
to a screen reader as external, so none can look like an internal one. The arrow carries empty
alternative text, as every glyph the sheet draws in place of a word does, so it is not read out
after the words that already say it. **No link's words carry an arrow either.** `Previous
version`, `Next version`, `Index`, `Back to top`, `What these mean` and the other links that
point somewhere with an arrow get it from a class in the sheet (`.go`, `.back`, `.up`,
`.up-after`), drawn beside the words with empty alternative text, so a screen reader names the
link by its words alone; `tests/site_/test_vocabulary.py` asserts that no link's text in the
golden tree holds `←`, `→`, `↑` or `↗`. The `→` between two version codes is meaning and sits
outside any link. Where a committed document
recorded the amending act's official title, the version's masthead prints it verbatim as its
lede and the version card prints it uncut under the line. None of it is authored: a label is a
label, a number is mechanical and reversible, and a title is the corpus's own words.

Each named instrument also has a page of its own under `/amendments/<celex>/`, addressed by the
key the corpus published and never by a year-and-number reading of it, and every event page
links it. It gathers what the event pages already carry, under the instrument instead of under
the act: every watched act the instrument amended as an H2, the version card of each version it
made there as an H3 under it, and under each card the coordinates that version's changes
attribute to that instrument and to no other, because one consolidation can fold several
instruments and crediting each of them with all of the work would be a claim the corpus did not
make. A card on that page does not say `Made by` the act the page is about, and still names any
other amending act the version folded in. Where an instrument moved more than one watched act,
the version page names the others beside the link. `/amendments/` is
the roster of every instrument a committed event names, newest first by the newest event each
produced and grouped under the year of that date; an instrument the watchlist names a short
name for and no event names gets no row and no page, a declared label not being evidence that
anything happened. Every version page also carries the versions either side of it in its own
act's history, as `← Previous version` and `Next version →` with each date under it, at the top
of the page and again at its foot, as two landmarks named apart. The previous version is the
older one and carries `rel="prev"`, the timeline running newest first.

## A version: its masthead, its card, its tags

A version appears in two places and is drawn two ways. **On its own page it has a masthead**
(`pages/version_masthead.py`), under the page's H1 and before its changes, in the version's band.
A version with one to five changes, too few for the in-page index, opens it with a line naming
them (`pages/version_changes.py`): `Changes: Annex II · SUBSTANCES OR PRODUCTS CAUSING ALLERGIES
OR INTOLERANCES`, each coordinate a link to its block on the anchor the page already computed,
its title after it outside the link, in the entry's own order. On a phone the amending act's
official title can fill the first screen, and this line is what says there what changed. It is a
landmark, `Changes in this version`, the name the index carries, since a page has one or the
other and never both. Then `Made by` the amending act, its official title as a readable serif lede, a status sentence
placing the version in its act's history (`Version 5 of 5 recorded for FIC Regulation, the
newest.`), a dates line that states the clock the heading did not name (`First seen by emendrix
on 4 September 2026, …; that is not a legal date.`, or `In force date not stated.`), the tally,
and, small and secondary, the two consolidated versions with `v1` and `v2` named once. Where a
version the page names is coded with a date other than its in-force date (the FIC version coded
20180101 is in force from 31 December 2015), a note under the codes says what the code's date
is; the coded date is the one the composition root resolved, never read out of the code by a
page. Then the `What changed` H2 opens the changes, so
the page's outline reads version, what changed, each change. **In a list it is a card**
(`pages/version_card.py`): the version's name as its one link, `Made by` and the official title,
the tally without the per-shape tags, and the identifiers. The act's timeline sets the cards as
H2 under a `Versions, newest first` H2; an amending act's page sets them as H3 under each act's
H2. The two share the helpers that read the document's facts and never their markup, and the
card keeps `id="{entry.key}"` on the act page, which every feed `<id>` points at.

**A tally is a total and a few tags** (`site_/tags.py`). The total is always printed: `1 change
in this version`, or the sentence for a version that touched nothing or has no text to show.
Then only the categories present, each a `<span class="tag tag--{kind}">` that counts itself:
`2 substantive`, `6 dates only`, `1 without text`, `3 where sources differ`, and on the
version's own page one tag per shape the disagreements take (`Not in every list`, `No text
found`, `Kinds differ`), then `1 without an explanation`, `2 quoted verbatim`, or one of `All
explained` and `No explanations for this version`. A tag is an adjective, never a link, with one
look per kind everywhere. A category with a count of zero is not printed: what a row of zeros
once guaranteed is kept by printing the total always and the sources-differ tag whenever its
count is not zero. Every number is the committed document's own. One link follows the tags,
`What these mean →`, to the glossary.

**No page says "disputed".** It is the stored field's name and correct in the JSON, the metrics,
the code and the committed changelog's Markdown, but on a page with a not-legal-advice
disclaimer a newcomer reads it as a claim about the law, where it is a claim about emendrix's
three sources. Pages say **sources differ**, and never `disputed`, `contested` or `conflict`,
in any visible text or `<title>`; `tests/site_/test_vocabulary.py` asserts it over the golden
tree and the scale tree. **One stated exception**: the methodology page's measured table keeps
its row `Disputed changes (signals disagree)`, label and meaning, because both are rendered from
the evaluation report's own metric rows that the README's published table shares. The glossary
says that row counts the same thing without printing the word again. The one stored reason the
explain stage records for a change with no text names the stored word, so the site prints that
reason in its own words; every other stored reason is printed as written.

## One change: its heading, where its sources differ, and who is speaking

A change block (`pages/act_event.py`, and the step of a provision page, `pages/provision.py`,
both through `pages/prose.py`) is read in this order:

- **The heading leads with what a reader scans for**: the coordinate, linked to its provision's
  history, then the provision's title, then the kind of change as a tag in sentence case
  (`Modified`, `Inserted`, `Deleted`, `Renumbered`, `Deferred`), each kind with its own colour
  and a glyph or border style, then the `§` permalink. A screen reader names it `Art. 1 Subject
  matter, Modified`. A provision step's heading is the version's name, linked to the version's
  page, then the tag, then the characters on the newest step only.
- **A coordinate names each level once.** Its label is `ProvisionLocation.human`, which the
  record mirrors as `site_label` for the service and the MCP server: an article reads `Art. 5(1)`,
  a paragraph or point in parentheses, every other level by its word, `Annex VI part C section
  6.6.2`. A level whose number extends the one before it under the same word, `4.5` under `4`,
  stands for both, so `AN VII SECTION 4 SECTION 4.5 SECTION 4.5.5` reads `Annex VII section
  4.5.5`; `section 1 section 2` and `part 1 section 1.1` keep both levels. The rule holds since
  2026-12-01. Every model and judge prompt reads `ProvisionLocation.spelled` instead, every
  level spelled, so no prompt changed with it.
- **A point names its alinea only where the act does.** A point is keyed under its alinea,
  `AR 2 ALN 1 PO 42`, though the act reads "point (42) of Article 2". Since 2026-12-03 every
  label of a coordinate at a known version goes through `ActSite.label_of`, which calls
  `ProvisionLocation.labelled` with that version's alinea set: an `ALN` directly before a point is
  left out unless two or more alineas of the same parent hold points in that version, so MDR
  `AR 2 ALN 1 PO 42` reads `Art. 2(42)` and the AI Act's `AR 43 PA 1 ALN 2 PTA (a)` keeps
  `Art. 43(1)(2)(a)`. The sets come from `labels/<corpus>-<key>.json` at the changelog
  repository's root, which `emendrix texts labels` derives from the text store, coordinates only.
  A change is labelled at the version it produced, a provision's history at its newest step's
  version, a twin pair's sides at the versions the twin map names, and a register's table at the
  version it was read from. An act with no file, a version the file does not list, or a file
  that does not validate prints every level, exactly `human`; the build names an unreadable file
  and goes on. A top-level unit has no alinea to drop, so the few call sites that only ever label
  one keep `human`. Labels the changelogs store, `Citation.label` in each committed change, keep
  the form they were written with: a page that prints a stored citation label prints it as
  stored, and those are corrected forward, never rewritten.
- **The provision's title** is decided once, in `subject.py`, for all four places a coordinate
  is printed with its title: this heading, the provision page's H1, the version's in-page index
  and the act page's index. It is the stored heading where that says more than the coordinate
  (the comparison folds case and whitespace). An annex whose stored heading is only its
  coordinate, `ANNEX II`, is titled from the first line of its own text under a stated rule:
  the text's first line must be the annex's title, and its second is taken only if it is 1 to
  200 characters, holds no lower-case letter and a run of three letters, opens with no
  numbering token and does not open with `CHAPTER`, `PART`, `SECTION`, `SUBSECTION`, `TITLE`,
  `ANNEX`, `APPENDIX`, `FOREWORD`, `CONTENTS`, `TABLE`, `INTRODUCTION` or `ENTRY`. When the
  rule is unsure it says nothing and the coordinate stands alone. The rule reads committed
  text, so it serves changelogs already published, and `tests/site_/test_subject.py` pins its
  measurement over the committed Formex packages: on 2026-09-19 it read 18 subjects, all 18
  agreeing with the XML's own structure, and none wrong. A title is printed character for
  character; one with no lower-case letter carries `ttl--caps`, which the sheet sets in small
  capitals so it does not shout, and the letters in the markup stay the law's.
- **A facts line**: on a version page the characters that moved, then `Applies from:` with a
  date, `no date changed` (the changelog's `unchanged` read as "the provision did not change")
  or `not readable` with its reason and a `why` link to `#applies-from`.
- **The twin note**, on a version page, under a change whose unit has a textual twin in another
  watched act, one line per such act (`site_/twin_note.py`). A twin is what a committed twin
  map (`twins/<pair>.json`, [`./output-format.md`](./output-format.md)) pairs: two units whose
  comparison texts reach the map's word-ratio floor, each the other's best match. The line reads
  `Twin in IVDR: Art. 106(1), textually similar (0.958), paired on both acts' texts of 10 January
  2025.` and then answers one question. The coordinate is the partner of the deepest coordinate
  the change touched that the map aligned a child for, else the unit's own twin; it links to the
  sister act's provision page where the site wrote one, else to that coordinate's article or
  annex on EUR-Lex in the version the pair was computed on. The score is the map's ratio as
  committed, `identical text`, or `identical text apart from numbering` for a pair the map marks
  `numbering_only`, always under the words `textually similar`, which is all the
  word twin means here: no note says a provision should change, is equivalent to another or has
  the same effect. **The pairing dates are said because they are not the event's**: the map is
  computed on each act's newest stored version, so a change from 2020 may carry a pair read off
  2025 texts. The answer is one of three, read off the committed record through the same
  attribution the amending act's own page uses: `The same amending act changed it: yes.` when an
  event of the sister act attributed to this change's instrument has a change touching the twin;
  `no.` when such an event touched only other units, or only other parts of the twin's unit; and `The record holds no IVDR version made
  by the same amending act.` when there is none. **It never says the act did not amend the
  twin**, because the record may simply not hold that event: an unwatched window, a consolidation
  still pending or a transition never backfilled all look like silence. A change whose event
  names no instrument gets the line without the answer, since there is no amending act to ask
  about. Where the two texts differ, the line ends `See where the two texts differ.`, linking the
  pair's twin page (below); an identical or numbering-only pair has no page and no such link.
  The line uses the
  sheet's muted secondary style and mints no `id`.
- **Where the sources differ**, the shape's tag with a small `What this means` link beside it to
  `methodology/#sources-differ` (the tag itself is never a link), then the lead and the detail.
  Three shapes, each with its own tag, lead and weight:

  | Shape | Tag | Lead | Weight |
  |---|---|---|---|
  | found in the text, another source did not list it | `Not in every list` | `Found in the text, but not every source lists it` | neutral provenance |
  | named by a source, no text to show | `No text found` | `A source lists it, but there is no text to show` | neutral provenance, dashed |
  | the sources named different kinds | `Kinds differ` | `The sources name different kinds of change` | the alert colour, `≠`, double border |

  Only the contradiction takes the alert colour: most changes where sources differ are the first
  shape, and an alarm on each of them made the whole site read as unreliable. The block carries
  the shape as a class, `differ-text`, `differ-none` or `differ-kind`, on the version page and on
  a provision step alike, so one change is graded one way wherever it is shown.

  The detail names the sources that found the change and the ones that did not, then says the
  change's `dispute_reason` in one plain sentence, then closes on the promise that every reading
  is shown and none is overruled. The sentence comes from one table in `site_/dispute.py`, one
  per code, in the same reader-facing source names: `Only the text comparison found it.`, `The
  source that does not name it is the EU's own amendment metadata.`, `Two sources name it, and
  neither carries any text.`, `No one kind of change is named by every source that found it.`
  and three more. It is read off the same verdicts as the stored code, so the page and an API row
  cannot name different reasons, and like the lead it describes the sources and never the law.
- **Two registers.** The model's sentences sit under a label, `Explanation, written by a model
  and checked against the cited text`, in the sans at the largest size on the block, behind a
  rule. The citations follow once, and where a label in them names `v1` or `v2` the line under
  them says `v1 is the previous version, v2 this one.` The law's words are behind a `<details>`
  whose summary reads `Text from EUR-Lex, before and after` (`Text from EUR-Lex` for one side):
  the serif, on a panel, held to the legal measure. **Its sides are named** above the text,
  `Previous version, in force 31 December 2015` and `this version, in force 1 April 2025`, each
  with its consolidation code beside it as a small identifier, and marked with the `−`/`+` and
  tint the text below uses; a one-sided change reads `Inserted in this version` or `Deleted in
  this version, from`. The previous version is dated by the recorded version that produced it,
  and named by its role alone where none did. On a version of fewer than six changes the text is
  open; a longer version, which has an index, keeps it closed.

**A table's entries** sit between the sentences and the text, on a version page, when the change
carries `table_entries` (`site_/entry_table.py`). The rows come from the act's own table markup,
keyed by the column the act numbers them by and diffed deterministically; no model reads or
writes any of it, and the page says only which entries were added, amended or removed and what
each row prints, never what a row means for a substance. Three states are kept apart: `null`
shows nothing, because the unit was never read as a table; a delta with no changes says `No keyed
table entry changed between these two versions. The text below shows where the provision did
change.`; a delta with changes opens on a count line, `38 entries added, 4 amended, 0 removed`,
followed where they apply by `(1 of the amended differ only in spacing, dash forms or accents)`
and `12 more changed only in whitespace and are not listed.` A whitespace-only difference is not
a change; a typography-only amendment is one, and sits in its own closed `<details>` under the
amended table, counted in its summary. Where either version has gaps, one sentence names them:
rows that carry no key, tables whose header could not be recognised, keys printed a different
number of times in the two versions. Each kind gets one `<table>` per table the unit holds,
captioned with the kind, the container and the table's ordinal, under the table's own header
rows with their spans, and led by an `Identifiers` column naming the entry's key (its name,
where the name is the key) and its CAS, EC and Index numbers. An amended entry shows its rows
before and after, the differing cells word-diffed. Per kind the first 50 entries are open,
entries 51 to 200 sit behind one `<details>` with their count, and past 200 only the keys are
listed, with their identifiers and a link to the change's file under `api/v1/`, where every row
is. A wide table scrolls inside its own box, never the page. A provision page's newest step shows
the same table above its text; an older step's table is on its version page, one link away.

**Where the rows can be named without misleading, one computed sentence names them**, above the
prose on the version page and on every step of a provision page, and in the provision's feed
(`output/row_note.py`). It says which rows are new, which read differently and which are gone, by
key, name and one identifier, ten by name at most and the rest counted, then what was not compared;
no model writes it, and it ends by saying so. It takes the place of the count line, of which only
`12 more changed only in whitespace and are not listed.` stays, because the sentence does not carry
that. The gap sentence, the headings and the rows stay too. The gap sentence gives both versions'
counts where they differ, and the computed one gives the larger. The sentence is left out, and the
count line stays whole, for a provision inserted or deleted whole and in four cases more: a row
that is gone has an identifier the later text still prints, so it may only have moved; a row that
differs holds the same letters and digits on both sides; a row differs only by cells that another
moved row of its table took or gave; or ten or more changed words are not accounted for by the
listed rows. Fewer than ten are said, as `Text outside these rows also
changed.` It never ranks rows, says what a row means or says that the listed rows are all that
changed.

**A provision page whose unit has a twin names it in its header**, one line per sister act under
the facts lines: `Twin in IVDR: Art. 106, textually similar (0.946), paired on both acts' texts
of 10 January 2025.` It names the unit's own twin with the unit pair's score, linked as the
version page's note links it, and carries no answer about an amending act, because a provision
page spans every event that touched the provision. Where the texts differ it ends with the same
`See where the two texts differ.` link to the twin page; for an identical or numbering-only pair
the coordinate's link, to the sister provision page or to EUR-Lex, is the only one.

**The glossary** is the last section of the methodology page, `Words this site uses`, at
`methodology/#glossary`, with an `id` on every term (`#sources-differ`, `#dates-only`,
`#first-seen`, …). Every tag kind the site prints maps to one of its terms, and a test holds the
two together. Every other heading on that page carries an `id` too: `#corpus`, `#measured`,
`#how-it-works`, `#built`.

`/dates/` is the one forward-looking page on the site. Everything else here is a record of
what has already happened; this gathers, across every watched act, the dates an amendment added
to or removed from a provision's text that fall after the date the build was made for, nearest
first, each row linking the provision's own history and the change block that moved the date.

The list is gathered by sector first and by year second, because a reader usually arrives
asking what their own sector's texts name. A sector is the watchlist's `domain`, grouped and
ordered by `sectors.py`, the one grouping the acts roster uses, so `Other` comes last on both
pages and an act never sits in two different places. A jump list of the sectors that have rows
opens the list, each with its number of rows, and each sector heading carries the id
`dates-{anchor}`, prefixed so it never collides with the roster's bare sector ids. Inside a
sector the rows keep their date order, one heading per year present, and each row is the same
sentence it always was. The order of the page is the lede first, which says what the list is and
is not, then the applies-from block, then the list, then the coverage panel `What this is a view
of`, which carries the build date and the reasons no applies-from date could be read as well as
the counts below. Content first and diagnostics after it; nothing was cut to get there.

A year heading more than a hundred years after the build year (`dates_list.FAR_YEARS`) reads,
for example, `2404 as the source's date markup reads it`, the qualifier linking the panel's
sentence that states the range of readings (`#date-range`). The row stays under its own year
and is counted like any other: a reading that far out is not a plausible date on its face, so
the heading says whose reading it is rather than letting it stand as a claim about that year,
and nothing is bucketed, clipped or folded.

Its whole design is a line that must not be crossed. `dates_added` and `dates_removed` are a
set difference over the source's own `<DATE ISO>` markup inside one provision, so the page knows
that a date appeared in the text and nothing at all about what the sentence around it does: the
corpus holds restriction-table cut-offs, one half of a written range, and prohibition dates in
an annex column, in that one field. *A date was added to this provision's text* is strictly
weaker than *this provision applies from that date*, and only the weaker claim is in the data.
The stronger one exists in exactly one field, `applies_from`, and it resolves for well under one
change in a hundred. So the two are two blocks with two headings rather than one list with a
caveat, the phrase "applies from" appears only in the block that is clock 2's own answer and in
the sentence pointing a reader at the applies line on a change, and a test refuses the page if
the word `deadline`, `obligation`, `requirement`, `schedule` or a dozen others like them ever
reaches it. There is no countdown, no highlighting of the nearest date and no grouping of
unrelated acts under a shared calendar day: two drafting teams reaching for the end of a year is
a coincidence, and a row that gathered them would assert a relationship the corpus does not hold.

Two things on it are counted rather than assumed. A date one amendment put into a provision and
a later one took back out is the one row a straightforward list renders wrongly, so each row
carries whatever later committed change of the same act removed that date from that provision,
and says exactly that. And the panel under the list opens the corpus's own coverage, so a reader
does not take the list for a complete one: how many committed changes moved no machine-readable
date at all, how `applies_from` answered across all of them with its stated reasons in the
corpus's own words, how many mentions are already behind, how many acts have nothing ahead, and
the two ends of the range the date markup produced, shown as read rather than clipped. Every one of those numbers is
counted at build time; none is typed into the page. What has already passed is folded to the
last ninety days, with the remainder counted and the route to it given, because each act's own
page carries its complete list in full.

"Ahead" means later than the date the build was made for, which arrives on the command line as
`--generated-on` and is the same date the footer prints on every page. Nothing under the render
path reads a clock, so two builds of one changelog repository on one date produce identical
bytes, and a build made on another day divides the list at another date, which the lede says.
The page carries no `<lastmod>` in the sitemap for the same reason `/about/` carries none: its
content moves with the build rather than with the corpus.

The roster page says what it covers before it lists anything. The lede counts the acts and
then says what kinds they are, in words the composition root chose from each CELEX's descriptor
(`Regulation`, `Directive`, `Decision`, and any other descriptor as its own letter), because
"67 acts" says nothing about whether the act a reader came for could be here at all. Under it
sits one fixed paragraph: every act is watched in its English text, no Directive is on the
watchlist, and a consolidated version with no English text is recorded as such rather than
translated. It is printed **only while the roster's own kinds make it true**, so the day a
Directive is watched the sentence goes rather than becoming the site being wrong about itself,
and the about page prints the same constant in "What it is not" so the two cannot drift. Each
domain heading carries an id, which is what an act page's neighbours line links to.

An act with no recorded event gets a page of facts rather than a page of apology. It carries the
act's identifiers and its domain, its own Atom feed, a link to the act **as published** on
EUR-Lex, the other watched acts the watchlist puts in its group, and one sentence saying what an
empty timeline means: no transition between two versions of it is in the changelog this site is
built from. **There is no date in it, because the site has none**: when an act was last checked
lives in the poller's own state file and reaches no committed artifact, and `emendrix backfill`
can still write an older transition tomorrow, so an empty timeline is a fact about the record and
never about time. The two EUR-Lex links are labelled apart, "on EUR-Lex" for the newest
consolidated version and "as published, on EUR-Lex" for the act as the Official Journal published
it, because they are two different documents: a page shows the consolidated one where an event
resolved one and the published one otherwise, which is the only one an act nothing has happened
to can have. Every act page with at least one neighbour in its domain closes its header with
them, up to six by name and then a link to the group on the roster; a domain is the watchlist's
label, so nothing there is inferred.

Some committed events name no amending act at all: their corroboration window turned up no
modification annotations and no amending-act instructions, so only the text comparison observed
them. The commonest shape is the act as published set against its own first consolidation, where
no amending act can exist yet. The site derives the class at build time from the committed
document's own fields (`site_/attribution.py`) and says the fact rather than a cause: the front
page leaves these events out of "Latest versions" and counts the exclusion in words, the acts
index counts them apart from the versions naming an amending act and never answers a date fact with one, the act
page keeps every one in place under the label "no amending act named" with one sentence saying
what it means, and the feeds keep every one with the same fact leading the summary. Nothing is
dropped: the difference in the published text is real and stays shown; what the pipeline did not
establish is which act, if any, caused it, and no page claims more than that.

## Every page says what it is and where it sits

A reader who lands cold from a search result or a feed on a deep page has, until the page tells
them, no idea whether they are looking at an act, one version of it or one provision's history.
So **every page below home opens with a masthead**, `<header class="masthead masthead--{kind}">`
inside `<main>`, holding three things in order: a breadcrumb, a caption naming the kind of page,
and the page's own heading. Home keeps its hero, which is its identity, and has no masthead.

| Kind | Pages | Caption | Heading |
|---|---|---|---|
| `act` | `acts/<celex>/` | `Act · {domain}`, or `Act` with no domain | the act's name |
| `version` | `acts/<celex>/<key>/` | `Version · {act}`, the act linked | `Version in force 1 April 2025`, or `Version detected …` |
| `provision` | `acts/<celex>/<prov>/` | `Provision history · {act}`, the act linked | `Annex II · {its title}`, the title only where one says more than the coordinate (see the provision's title above) |
| `amending` | `amendments/<celex>/` | `Amending act` | the amending act's short name |
| `index` | `acts/`, `amendments/` | `Index` | `All watched acts`, `Amending acts` |
| `prose` | `dates/`, `methodology/`, `about/`, `feeds/`, `api/`, `connect/`, `404.html` | what the page is about | its own heading |

The first four kinds are the objects a reader moves between, and each gets a band tinted in its
own colour with a shape before the caption; the rosters and the pages about the site share a
neutral rule. The caption always says the kind in words, so the colour and the shape are never
the only carriers. The not-found page prints no breadcrumb, an address that matches nothing
having no place in the tree.

**One trail, two renderings.** `site_/trail.py` builds each page type's trail once, as names and
site-root-relative paths. `identity.py` renders it as the visible breadcrumb, every rung a
relative link but the last, which is the page itself, unlinked and marked
`aria-current="page"`; on a phone the sheet shows only the parent rung, as a way back. `seo.py`
renders the same rungs as the JSON-LD `BreadcrumbList` a search engine prints under a result. A
test holds the two equal on every page that has both, so a reader and a crawler cannot be told
two different trails.

**The header bar marks the section a page belongs to** with `aria-current="page"`, by weight and
an underline rather than by colour alone: act, version and provision pages mark `All acts`,
amending-act pages and their roster mark `Amending acts`, and each page about the site marks
itself, `API` on `/api/` included. Home and the not-found page mark nothing. After the section
links come the search box, the "Connect your AI" pill (see "The header link and the ask card"
below) and, with `--accounts`, the account link. On a phone (up to 40rem) the wordmark heads
the bar and the seven section links sit in one row beside it that scrolls sideways, faded over
its last 1rem so the cut reads as more to come, with as much padding at its end so the last link
scrolls clear of the fade. That first row holds nothing else: the navigation's flex basis leaves
less room than any later item needs, so the row breaks after it whether or not the search box is
shown, and the search page, which hides the header's box, gets the same row as every other page.
The search box, the pill and the account link take the row under it, in that order; the box gives
up its width to the other two, so the account link is never left on a third row, and where the
box is hidden the pill and the link sit at the row's end. "All acts", "Amending acts" and "Dates
ahead" show whole at 390px, and at least "All acts" and "Amending acts" at 360px. Measured on
2026-12-03 in a phone viewport, the bar is 113px tall on every page, signed in or out; at 360px a
signed-out reader's box is 117px wide, under the 9rem it was planned to keep, and that was taken
over a third row, which would have stranded the account link and grown the bar by a row. Once the
row has been scrolled, its start fades too, over the first 1rem of scroll, so a reader sees
there is more to the left as well as to the right; at rest it starts at full contrast. That is
CSS alone, a registered
`--fade-start` length driven by a scroll timeline, behind `@supports (animation-timeline:
scroll())`, so a browser without scroll timelines keeps the end fade and nothing else changes.
Nothing is folded behind a menu: a menu would need a script to open, and it would hide the
site's structure.

**Every link is relative, except on the not-found page of a build given a site URL.** Relative
links are what let the tree work from `file://`, from a subpath and from a domain root alike. A
host serves `404.html` under whatever address a reader mistyped, though, and leaves the browser
there, so a relative stylesheet, script or link on it would resolve against
`/acts/nope/deeper/` and the page would render unstyled. With `--site-url`, every root-bound
reference on that one page (its links, the stylesheet, the icon, the script, the header bar and
the search box's `data-root`) starts from the site URL's path: `/` for `https://emendrix.eu`,
`/sub/` for `https://example.org/sub`. Without one, the page stays relative like the rest, as a
build with no base has nothing to write a root path against. A test walks the built tree and
holds every other page to relative references.

**Pages speak the reader's vocabulary; the stored one does not change.** On a page, an event is a
*version*, named by its date and the clock that date answers to, and an instrument is an
*amending act*. Headings and crumbs write a date as `1 April 2025` inside
`<time datetime="2025-04-01">`, built from a fixed month table and never from the locale. The ISO
form stays wherever a machine reads it: every `<title>`, every feed title and entry, the
`datetime` attribute and the committed changelogs. The JSON, the Markdown, the metrics and the
code keep `event`, `instrument` and `disputed`. **"Event" is not a reader word**: no page's
visible text or `<title>` says it, and `tests/site_/test_vocabulary.py` asserts that over the
golden tree and the scale tree. The one place a page prints it is the law's own verbatim text,
where the Medical Devices Regulation says "in the event that", and the test counts those per
page. The feeds' own summaries keep their wording, so a subscriber sees no churn.

## Every list names things the way the pages it leads to do

A list is a promise about the page each row opens, so a row names its object in the words that
page's heading uses, and each object in a row has one link, to its own page.

**Home** is the hero, then `Latest versions`, then the stat strip, then the lines counting what
the list leaves out. Each card is led by its act, a caption in the act's colour and shape
linking the act's page, and headed by the version's name, `Version in force 1 April 2025`,
linking the version's page. Under it: `Made by` and the amending act's short name in plain
text, the tally every version card prints, and the version pair as two small identifiers. One
link to the glossary sits above the cards rather than beside each tag. The stat strip is the
localisation figure in the sentence that says what it does not mean, set large beside it,
**after** the list: a stranger meets the versions before a measure of the engine that found
them, and the sentence, the number and the caveat are unchanged. It links the methodology
page's `#measured` section. Versions past the cap and versions naming no amending act are
counted in words, never dropped silently. The hero's act links use the long name where the
watchlist gives one, the name the act's own heading uses. After the stat strip and before the
counted lines comes `Take the record with you`, the three ways to take the record away as data
(see `/api/` below), so a stranger meets the versions, then how they were found, then how to
carry them into their own tools, and the counted remainder still closes the page.

**An act page's index follows its timeline in the markup.** A phone reads in markup order, so a
reader there meets the versions first, then the index, then the dates the text names; from
60rem the grid places the index in the left column by named area (`"index main" "index dates"`),
sticky and capped at the height of the screen with its own scroll, so a short timeline never
stands beside a taller box of links. It stays a `<details open>` at every width.

**An act page's index** lists `Touched provisions`, each with its kind tags and, where one says
more than the coordinate, the title of its newest change, the one the provision's own page is
headed by; the sheet cuts it to one line and the markup carries it whole. Then `Versions`,
each by its date, `detected` written out where no in-force date is known, and the short name of
the amending act that made it. No version pair is printed there: an act of two hundred versions
pays every byte of a row two hundred times. A version card whose code carries another date than
its in-force date says so in one note, `Coded 20180101, the date EUR-Lex gives this consolidated
text; in force from 31 December 2015.`, and a card whose two dates agree says nothing.

**The acts roster opens with a jump list of its sectors**, each with its count, each link the
fragment the sector heading has always carried, so no address moved. A row leads with the act's
name, the label and key beside it one step down, the official title in the law's face cut
visibly with `[…]` (the rule is below), then the dated words. **Sectors are decided in one place**,
`site_/sectors.py`: the watchlist's `domain`, `Other` where none is declared and always last,
then case-folded order. The acts roster and the feeds page both read it, so an act sits under
the same sector on both.

**The amending-acts roster** keeps its year headings and is not grouped by sector: one amending
act can change acts in several sectors, and sector headings would list it twice. Each row names
the amending act, its key, its subject (the recorded official title, cut visibly) and the
watched acts it changed, each linking its page, three by name and the rest counted, then the
date with its clock. The act names carry the sector.

**The amending-acts roster opens with a jump list of its years** (`site_/pages/roster_years.py`),
newest first, each with its count, each link the id of that year's section, `#y2026`, an address
from the day it shipped. Each year is a `<details>` whose summary is the year's `<h2>` and its
count, as in `2026 23 amending acts`; the two newest years are open and every older one is
closed, so a phone reads the recent years and one line per older year rather than every row ever
recorded. Measured on 2026-09-19 over the published changelogs at 390px, the page stood 47,338px
tall before the fold and 9,299px after it. Nothing is dropped: every row is in the markup, a
closed year opens on a click or on Enter, and with script off the page behaves the same. A jump
link lands on the year's summary, which a reader then opens. Folding was chosen over filtering,
which would need script or state, and over paging, which would move addresses. The cost is
find-in-page: Chrome and Firefox open a closed `<details>` to show a match inside it, Safari may
not, and there the jump list and the search box are the way to a row in an older year. The
summary keeps the heading inside it, which Chromium's accessibility tree exposes as a heading
under the disclosure control, so the page's outline still lists every year. It draws its
disclosure mark with empty alternative text, turns it when open, and hides the browser's own
marker.

**A roster's subtitle keeps what the act is about** (`site_/titling.py`). An official title opens
with the act's own number and date, which the row already stands for, so both rosters drop that
opening clause and mark its absence with `[…]`. Where the rest is still over the 120-character
cap, the cut keeps its head and the `as regards …` or `with regard to …` clause, where an
amending act's title states its subject, with `[…]` for each elision; with no such clause it
keeps the head alone, marked. A title whose opening the rule does not recognise is cut from the
start exactly as the changelog's headings cut it. Nothing kept is changed, no-break spaces
included. Measured on 2026-09-19 over the 140 distinct amending-act titles the published
changelog repository records, all over the cap: 113 now show their subject clause on the roster,
where the cut from the start showed 9. The changelog's own `short_title` is not changed, because
it renders the committed public changelogs.

**The methodology tables stack on a phone.** Under 40rem each row becomes a block: the measure
as its heading, then the result, `n` and the meaning, each under its column's words, printed
from the cell's `data-label` by the sheet, so nothing sits off screen in a scroll box. The header
row is hidden visually and kept for a screen reader, and the markup carries explicit table roles,
because `display: block` drops a table's semantics in WebKit.

**The feeds page** lists the global feed, then one feed per act under the same sector headings,
with one clause saying what Atom is. The note about the one reissue of 2026-09-05 follows the
list. No feed file and no entry id moved.

**One provision can be followed on its own** (`site_/provision_feeds.py`), since 2026-10-08.
Every provision with at least one committed change has an Atom feed at
`feeds/acts/<celex>/<prov>.xml`, where `<prov>` is the slug its page lives under, rendered from
the same provision history the page renders: one entry per change, newest first, titled with the
coordinate, the kind and the version's clock and date, summarised as the kind, the in-force and
applies-from dates, the dates added and removed, where the sources differ the one-line reason the
change's `dispute_reason` names, the computed sentence naming moved table rows where there is one,
the amending acts' numbers and the disclaimer. **No entry carries a provision's text or a cited
sentence**; the version page holds both, and the entry links it. The words of the law an entry can
carry are the names and numbers of the rows that sentence lists. An
entry's id is the change's own block on its version page, `<site>/acts/<celex>/<key>/#<anchor>`,
with the anchor the version page and the provision page already share. The act feed's id is
`<site>/acts/<celex>/#<key>`, an address on the act page with no version directory in it, so
the two can never be equal: a reader subscribed to both is told once about the version and once
about each change it made. Like the act feed's, the id moves only when `--site-url` does. A
provision with no change has no feed.

Each act with a change also has `feeds/acts/<celex>/provisions.opml`, an OPML 2.0 file listing
its provision feeds in the order the act page indexes them, so a feed reader can import a whole act
at article level. It carries the disclaimer as an XML comment and as its first outline, and no
`dateCreated`, which would be a clock read. Stock nginx has no `.opml` entry in its `mime.types`
and serves it as `application/octet-stream`, so a browser downloads it, which is what a reader
importing it wants; no server configuration is added for it. The feeds page lists each act's
file with the number of provision feeds in it.

**Each provision page leads its head with its own feed**, then the act's and the global one, and
carries one line under its header: `Follow this provision (Atom)`, and `Watch it from CI`, which
links `api/#watch-in-ci`, the example workflow that watches one provision from a repository.
Without `--site-url` no provision feed and no OPML file is written and the page carries neither
link. The build's summary line counts the provision feeds apart from the act and global feeds,
`N feeds, M provision feeds`, so the first number still means what it did.

**Search says `No results` on screen** as a row in the panel that is not an option, as well as
in the live region, so a sighted reader is not left looking at an empty box and the combobox
still reports no options. Each result's kind is a word in sentence case, `Act`, `Provision` or
`Amending act`, where the index holds a code; an alias reads `Act` like the name it stands for,
and an identifier reads as whichever of the two it leads to. The index's `kind` values are
unchanged.

**Search finds a provision by its title as well as its coordinate.** A reader who knows the FIC
Regulation's Annex II as the allergens annex types a word of its subject, so a provision's row in
`search-index.json` carries the title its own page prints, decided by `provision_title`, the rule
every page uses, from the newest change: a stored heading that says more than the coordinate, or,
for an annex headed only by its number, the subject its stored text opens with. `allerg` finds
`Annex II — FIC Regulation` under `SUBSTANCES OR PRODUCTS CAUSING ALLERGIES OR INTOLERANCES`, and
`prohibited` finds `Art. 5 — AI Act` under `Prohibited AI practices`. A row with nothing to add
carries no `title` key at all, and an act's official title is not indexed: it is long, and the
act is already found by its names. The script ranks every match on the label above every match
found only in a title, so typing a coordinate or an act's name returns what it did before, and
prints the title on a line of its own under the label, muted and cut to one line by the sheet
alone. The whole title stays in the row's text, so a screen reader hears the label, the title and
the kind as three phrases; a title with no lower-case letter is set in small capitals, as on the
pages, and its characters stay the law's.

**The titles more than double the index's compressed size, and every one is kept.** Measured on
2026-09-19 over the deployed watchlist and the published changelogs (3364 pages, 86 acts),
`search-index.json` grew from 290 547 to 390 668 bytes raw and from 22 083 to 51 764 bytes under
`gzip -9`, 134% more. The titles are distinct legal prose and compress to about 20.5 KB on their
own, so no budget much under that growth could hold them all, and a title dropped to fit one is a
provision a reader cannot find by the name they know it by. Fifty kilobytes is still fetched once,
on the first keystroke, and never on a page that is not searched.

## Substance pages: where a number appears

Every CAS and EC number an entry of a profiled table prints has a page at
`substances/<scheme>-<value>/`, `substances/cas-50-00-0/`, at the root and never under an act,
because one number can sit in entries of several acts. A number gets a page when the register
beside an act's changelog holds an entry printing it, or when either side of a recorded entry
change carries it, so an entry that was removed keeps its page for its history. Only the acts the
build shows are read, since a substance page links its act's page. An Index No is shown and
searched but has no page of its own: it is a row key, and a search for it lands on the page of
the first CAS number, else EC number, its entry carries.

**What a page says, in order.** The number, with the name the shortest current entry prints in
the heading; every other identifier the rows carry, each CAS and EC number linked to its own
page; the standing note; **Where it appears now**, one block per entry of the newest version
each act's register holds, naming the act, the annex and the key, the last recorded change to
that entry linked to the change block on its version page, the provision page where one exists,
and the row as the act prints it under the table's own header rows; the lookup; **Its history**,
every recorded change to an entry printing the number, newest first, with its date, its kind,
its rows before and after drawn as the event pages draw them, and the link to the change block;
then the sources: the act page and the EUR-Lex consolidated version the register was read from.
With `--accounts` a `Watch this substance` link follows, to
`/account/watch?substance=<scheme>-<value>`.

**The standing note**, on every page, the number filled in:

> Where CAS 50-00-0 appears: every table entry that prints it among its identifiers, in the
> newest version of each act this record holds, and every recorded change to those entries. Many
> entries name a group of substances and print no number, so absence here is not absence from
> the law. Not legal advice.

**Why absence is never claimed.** A table entry can name a group of substances ("lead
compounds") and print no number, so a number no entry prints may still be covered by one. The
pages therefore say where a number *appears* and nothing about what the law makes of the
substance, and absence has one wording: no entry in the record prints this number. A test reads
every page of the surface with its verbatim rows taken out and refuses the words that would say
more (restricted, banned, prohibited, permitted, allowed, approved, authorised, regulated,
compliant, safe, hazardous, "listed as", "classified as", "not found in", "not covered by"). The
rows themselves are the act's own words and may say any of them. An amendment is said to be by
"the act that change names", never the act that made it, because a change records the amending
acts its consolidation was read against and that list can be shorter than the consolidation's.

**Canonical EC pages.** An EC page whose entries and changes are exactly those of one CAS page it
links says nothing that page does not, so its `rel=canonical` names the CAS page and it is left
out of the sitemap; it is still written, so a link to it never breaks. Every other page is its
own canonical.

**Where the dates come from.** A change is dated by the in-force date of the version it was
recorded in, with its clock named as everywhere else on the site; an entry no recorded change
touched reads "No change to this entry since the first version the record holds", dated the
same way; a row the profile could not key is never compared and says so. Nothing on the page is
dated by the build.

**The index and the lists.** `substances/` carries the lead, the count of CAS and EC numbers per
act, and the lookup; with no register in the build it says so, because doors on other pages lead
to it. `substances/acts/<slug>/` lists one act's numbers, every one its register or its recorded
changes carry, sorted by their digits as numbers, at most 2,000 to a page, continued under
`2/`, `3/` and so on, so no list grows past a few hundred kilobytes.

**The second search file.** `substance-index.json` has the rows of `search-index.json` in the
same shape, kind `substance`: one label per canonical CAS, EC and Index number, its title the
name and the acts. A CLP table alone prints thousands of numbers, so the main index does not
carry them and does not move: the script fetches the second file only for a query that opens
with a digit, on any page, or from the first keystroke on a page whose `#search` carries
`data-substances` (the substance pages, the index and the lists, the act pages of acts with a
register, and event pages holding an entry table). A number matches exactly, by any reading of
it, or by its leading digits from four on, never in the middle; a name matches a title from three
letters. A number typed without hyphens is read in the script through its check digit, as CAS
by placing hyphens before the last digit and the two before it, and with exactly seven digits
also as EC, and every reading that passes is matched; a leading zero of a CAS number is dropped,
so `0050-00-0` finds `50-00-0`. The rules are the pipeline's own, and a test runs the script
under Node over values cut from the committed fixtures and holds every reading equal.

**Doors.** Home, after the stat strip and before the record's other doors, leads to
`substances/`; the act page of every act with a register, decided from the inputs and never from
a list, leads to that act's list beside its follow links; an event page says above its first
entry table that each number in the tables links to its page, and the numbers do link wherever a
page exists; the not-found page says a missing substance page is not a statement about the law;
`/api/` and `/llms.txt` name the two substance files. Each sentence is worded once, in
`site_/substance_doors.py`.

**Crawlers.** `sitemap-substances.xml`, named in `sitemap_index.xml` beside `sitemap.xml`, lists
every canonical substance page and every act's list page. A page's `<lastmod>` is the newest
in-force date of a recorded change naming the number, held to dates the build can stand behind;
a number only a register names carries none. `substances/` itself is in the main sitemap, and
`robots.txt` keeps allowing it. The structured data is a `BreadcrumbList` and a `WebPage` whose
`about` is each act as the same `Legislation` its own page declares, with `hasPart` naming the
annex, and nothing else: no type is claimed for the substance and no date for the page.

**As data.** `api/v1/substances.json` and `api/v1/substances/<scheme>-<value>.json` say the same
things as files, with the disclaimer; [`./api.md`](./api.md) §"Substances" describes them. The
second file's schema is `docs/schema/substance.schema.json`, generated from the model and served
under `api/v1/schema/`; after a change to the model, regenerate it from the repository root with

    uv run python -c 'from pathlib import Path; from emendrix.site_.substance_api import SubstanceFile; from emendrix.output.schemas import schema_document; Path("docs/schema/substance.schema.json").write_text(schema_document("substance", SubstanceFile), encoding="utf-8")'

and read the diff.

## Twin pages: where two acts' texts differ

A twin map committed in the changelog repository (`twins/<pair>.json`,
[`./output-format.md`](./output-format.md)) pairs the units of two watched acts whose texts are
textually similar, each the other's closest match by word ratio at or above the map's floor. The
site renders three kinds of page from it, and reads nothing else about twins: it never computes
a pair, and it never reads the text store the map was built from.

**A twin page per pair whose texts differ beyond numbering**, at `twins/<pair>/<prov>/`, where
`<pair>` is the map's
file stem (`eu-32017R0745--eu-32017R0746`) and `<prov>` the slug of the first act's unit, made
as a provision page's is (`ar-10`). Its title names both acts and both coordinates, `Medical
Devices Regulation Art. 10 and IVDR Art. 10: where the texts differ`, and the page says, in
order: the score, `textually similar (0.931)`, the dates of the two texts it was paired on and
whether the headings are the same; one sentence saying that textually similar means the words
match at that ratio and says nothing about what either provision requires, or whether one should
change because the other did; both units on EUR-Lex, at the article or annex anchor of the
versions paired, and their provision pages where the site wrote them; **Where the texts differ**,
the passages side by side, one row each, the first act on the left, stacked on a phone under
each act's name; **Aligned sub-provisions**, every child the map aligned with its own ratio; and
**Changes since the texts were paired**, every change the record holds to either unit in a
version dated after the one its act was paired on, newest first, each linking the change on its
version page, or a sentence saying the record holds none. A change at or before those versions is
already in the texts compared; where a paired version carries no readable date, every recorded
change to its unit is listed.

**What a twin page never shows is either provision whole.** Full provision text is the
publisher's to serve, and a page that quoted both sides whole would be a copy of the law under
another address. So the passages are the map's, not the page's: each is one differing span with
up to 6 unchanged words of context either side, from the comparison text with its spacing
collapsed, each side cut at 400 characters and marked `[…]` where cut, at most 12 to a pair,
the rest counted (`28 more passages not shown; read both on EUR-Lex.`). A pair whose shown
passages, context and markers included, would exceed 30% of either unit's comparison text shows
none, and the page says instead: `These two provisions differ too widely to excerpt here; read
both on EUR-Lex.` Over the MDR and IVDR 20250110 texts on 2026-10-19 that is 29 of the 65 twin
pages. The passages are set in the law's face, as the diffs are, and a note above them says they
are excerpts of the text as compared, not the verbatim text. A test reads every twin page of the
golden against both units' comparison text and refuses the whole text and any window of 1,000
characters of it.

**An identical pair has no page**, because it could only say that the two texts are the same.
The pair index lists it as `identical text`, unlinked. **Nor has a numbering-only pair**, one the
map marks `numbering_only` because the texts differ in their own numbers and the numbers they
refer to and in nothing else ([`./output-format.md`](./output-format.md) §"The twin map"): its
page could only show renumbering. The pair index lists it as `identical text apart from
numbering`, unlinked, and the count on the pair index and on `twins/` names both kinds. Over the
MDR and IVDR 20250110 texts on 2026-10-19, 19 of the 84 non-identical pairs are numbering-only,
so 65 twin pages are written.

**The pair index**, `twins/<pair>/`, lists every pair in the first act's document order with its
score, linked to its page where it has one, a withheld one marked `differ too widely to excerpt`;
then, per act, the provisions with no twin, each with its closest match only where that reached the
floor but is the twin of another. It links the map itself as JSON. **The twins index**, `twins/`,
lists the pairs of acts one line each; it is written only when a shown map exists, since nothing
links it otherwise. The act page of each act in a pair links its pair index in one line, `Textual
twins in IVDR`; an act in no pair carries nothing.

**The twin gloss.** Every twin page, pair index and twins index says `textually similar` in its
visible text, and no sentence says a provision should change, is equivalent to another or has the
same effect. The trail is home, `Textual twins`, the pair of acts, and on a twin page the pair of
units.

**Crawlers.** `sitemap-twins.xml`, named in `sitemap_index.xml` beside the other two, lists
`twins/`, each pair index and each twin page, so no identical or numbering-only pair; it is
written on every build with a site URL, empty
where no map is shown. A twin page's `<lastmod>` is the newest of the two paired versions' dates
and the dates of the changes it lists, a pair index's the newest over its pages, held to dates
the build can stand behind like every other. The pages are indexed and canonical to themselves;
the twin page's structured data is a `BreadcrumbList` and a `WebPage` about both acts, each with
`hasPart` naming its unit.

**As data.** `api/v1/twins/<pair>.json` is the committed map's bytes, copied unaltered, at the
path it has under the API root of a clone; [`./api.md`](./api.md) §"Twins" describes it.

## `/api/`: the record as files a program can fetch

The site writes the derived half of the JSON API and none of the record. `api/` is a page that
says, for a reader of the site, what [`./api.md`](./api.md) says for a programmer: where each file
lives, the three dates, what `disputed`, the signal statuses and the seven reasons mean, the two
lists of units no change carries, how a correction shows and how to poll. Its `curl` examples name
the first act and provision the build holds a change to, so a command copied off the page answers
on the deployment it came from, and it closes with an example GitHub Actions workflow at
`#watch-in-ci`, the same bytes as the one in `api.md` with the site's own address in it, which a
test holds. Just before it, `#mcp` documents the MCP endpoint: its tools and resources, what it
will not do, and the install line and a client's JSON configuration at `<site URL>/mcp`, or,
without a site URL, that the endpoint's address is not known for the build. Every address on it is absolute under `--site-url`; without one the page says the
API's addresses are not known for the build, as `/feeds/` does, links only the files the build
writes beside it and shows its examples against the hosted instance, marked as examples. The
licence is named only when `--changelogs-url` says where the record is published, because the
repository there is what states it.

**Every page points at it, and only points.** The header bar's seventh destination is `API`,
last, beside `Feeds`, the two being the ways to take the record away; the footer's paragraph
says on every page that the record is also served as JSON and to model clients over MCP, linking
`api/`; and the not-found page lists `The JSON API` beside its other ways back. Three pages print
the same block, `site_/pages/take_away.py`, which words the three doors once: the JSON API at
`api/`, the MCP server at `api/#mcp` and watching a provision from CI at `api/#watch-in-ci`,
each a name and one line of purpose. Home prints it as `Take the record with you`, About as
`Use the record in your own tools` after `The code and the data`, and `/api/` itself, under its
lede, as `Three ways in`, where each door is a jump down the same page and the first lands on
`#layout`. The block is drawn in rules alone, a 2px rule in the text colour over each door and
no fill, so it reads as neither the stat strip nor the not-legal-advice notice, and print and
forced colours keep it as drawn with no rule of their own. Three columns on a wide screen stack
into one on a phone. It reads nothing from the build, so it is the same bytes on every build,
and no fact about the API is restated in it: those stay on `/api/` and in
[`./api.md`](./api.md).

`api/v1/catalogue.json` is what the record cannot know: every watched act, quiet ones included,
sorted by corpus and key, with the watchlist's label, long name, aliases and sector, the act's
page and feed, its EUR-Lex link, one provision page per location a committed change names and one
event page per committed entry. Every address is minted by the function the builder writes that
page under: absolute with `--site-url`, and root-relative without one, when the feed is null
because no feed is written. It carries the disclaimer and says it is derived and not part of the
record. `api/v1/schema/` holds the JSON Schema of the index, the act index, the entry, the change,
the catalogue, the amending list and the substance file, the same bytes as
[`./schema/`](./schema/), since each carries a relative `$id`.

`api/v1/amending.json` names every amending act a committed change names, sorted by key, as the
site's pages name it: the official number rendered at the CLI boundary, the official title a
committed document recorded, the watchlist's label and the EUR-Lex link, each `''` where unknown,
with the address of its page and the watched acts its events belong to. An act that has no page,
because no change of a watched act names it, keeps its row with an empty `url` and `amends`. It
is where a reader beside the pipeline gets an instrument's name, since the record stores only
its key.

The site never writes `api/v1/index.json` or anything under `api/v1/<corpus>/`. Those are the
changelogs repository's own files, which the reference deployment serves from its volume as
committed; a copy in the site would be rewritten every build and, on a host without that route,
would answer with whatever the last build saw. How the route is set up is in
[`./api.md`](./api.md) §"Serving it yourself". `api/` carries no `<lastmod>` in the sitemap,
because its content moves with the build rather than with the corpus.

**`/llms.txt` tells a model the same thing in Markdown.** It follows the llms.txt convention's
shape: one `#` heading, the pitch as a blockquote, the disclaimer, then `##` sections of
`- [name](url): note` lines, the last `## Optional`. It reuses the API page's own text rather
than paraphrasing it: the lede, the MCP section whole, with its install line and client
configuration filled by the same expressions `/api/` uses, the three doors' names and purposes
from `take_away.py`, and links to the root index, the catalogue, the schemas, the CI example,
`/feeds/`, `/methodology/` and `/about/`. The only words of its own are the link names and their
short notes. Every link is absolute, so it is written only with `--site-url`, like the feeds and
the sitemap, and a test checks that each resolves in the built tree, save the root index, which
the deployment serves from the record. Its bytes are ASCII because a static host serves `.txt`
as `text/plain` with no charset, and ASCII decodes the same under every guess a client makes. It
is not a page: the sitemap does not list it, no page's head links it and `robots.txt` does not
name it.

**Two documents under `/.well-known/` say where the machine-readable doors are, since
2026-10-19.** With `--site-url`, the build writes `.well-known/api-catalog`, an RFC 9727 linkset
naming the MCP endpoint, whose description is the server card at `/mcp/server-card`, and the JSON
API at `api/v1/`, each with `/api/` as its documentation; and `.well-known/ai-catalog.json`, an AI
Catalog whose one entry is that card. The card itself is not a file the build writes: the MCP
server answers it. `llms.txt` links the card and both catalogs, and the `/api/` page's MCP section
names the card and the API catalog. The home page alone carries `<link rel="api-catalog">` in its
head, and under the ways to take the record away one sentence names `llms.txt` and the MCP
endpoint for a program that reads the page as text; a link on every page would move every golden
file for no route an agent lacks. Both documents are pure functions of the inputs, written only
with a site URL, and `--prune` never deletes them, so one the build stops writing must be removed
from the host by hand. Every surface that describes the server, and what to amend when it
changes, is listed in [`./mcp-discovery.md`](./mcp-discovery.md).

## `/connect/`: connecting an AI client

`/connect/` is the same route written for a person rather than a program: someone who already
uses ChatGPT, Claude, Claude Code, Cursor or VS Code, and wants it to read the record. Its
masthead is `prose`, captioned "Connect your AI". Under the lede one row gives the server's
address: a "Server address" label, the address in a box with its copy button, and a note that it
is read-only and needs no account or key, stacked on a phone. Then six tiles, one per kind of
client, each opening a panel of steps with the values to paste; then, under "Then ask it
something", a "Check it works" block and example questions, the rows an AI is handed, what it will
and won't do, and one line for developers. Every block below the
masthead holds to one 52rem column, so their right edges line up. The rules it is held to:

- **Every install value comes from `canonical_url(site_url, "mcp")`**, the expression `/api/` and
  `llms.txt` fill their install lines with: the address itself, the `claude mcp add` command,
  Cursor's install link (`cursor://`, the server's config as base64 JSON), the JSON for
  `~/.cursor/mcp.json` and for any client configured by a file, and VS Code's `code --add-mcp`
  command. Without `--site-url` the address is not known, and the page says so in the words
  `/api/` uses and shows no value at all. `tests/output/test_discovery_surfaces.py` holds the
  page to the endpoint the server's card names.
- **Vendor steps are dated.** Menus are facts about other people's software on one day, read from
  each vendor's own documentation on `CHECKED_ON` in `pages/connect_prose.py`, and every panel
  but "Other" says "Steps checked on" that date, rendered by `human_date`, never read from a
  clock. VS Code gets no install button, because its documentation does not describe an install
  link; it gets the command and the "MCP: Add Server" palette entry.
- **No vendor links.** The site links out only to EUR-Lex and its own repositories, a rule a test
  holds every page to, so a panel names the menu to open (written with `›`, never an arrow) and
  links nothing.
- **The check comes first.** "Check it works" asks the roster question the home page's ask card
  asks, byte for byte (a test holds the two equal), says that a working answer lists the acts
  Emendrix watches each with a link to its page here, and names no count, because the acts the
  record lists and the acts this build holds need not agree. Under it a closed `<details>`, "If it
  does not work", gives four remedies that restate the panels' own last steps and the address, so
  it adds no vendor fact the panels do not already date. It is shown only with `--site-url`, since
  it names the address and assumes a connection.
- **Questions come from fixed templates** filled with names the site already prints: an act's
  label, an amending instrument's short name, a provision's coordinate in its human form, a
  substance's number. The first "what changed" question names the newest entry's act, the second
  the instrument that made that entry, in the words its own page asks ("Which provisions did …
  change, and in which acts"), falling back to the next entry's act where no instrument is known.
  Each names Emendrix once, so a connected AI looks there rather than answering from memory, and
  each chip copies exactly the words it shows. No chip on this page prints a tool name: a reader
  asks in words, and the tools are listed on `/api/`, which "For developers" links. A question
  whose data the build does not hold is left out; the one about where the sources differ is asked
  only of an act that has such a change. On this page alone a chip takes the speech-bubble corner
  of the receives panel's question; the ask card on other pages keeps the plain chip.
- **The receives panel shows records, never an answer.** It lists the three newest changes across
  the record, each linked to its block on its version page, with the version, the instrument that
  made it and whether its sources agree, and it is left out when the record holds no change.
- **Behaviour lives in the one script, and the page is complete without it.** Without
  JavaScript the tiles are in-page links over six stacked panels, every value is a selectable
  `<pre>` and every question a quotation one click selects whole. The script adds a copy button
  to each `[data-copy]` element and turns the tiles into tabs; the sheet has already reserved the
  room each button takes, so enhancing moves nothing. Once the tiles are tabs, the selected one
  carries a 2px edge in the link colour and a drawn check, so its state is told by shape as well
  as colour, and the chosen panel becomes one bordered surface with a heavier top edge in the
  link colour, joined to the tiles above it. The box is keyed to the roles the script sets, so
  without the script the six stacked panels stay unboxed. On a phone the address line, and any
  box of the address that does not sit under a numbered step, keeps its copy button at its
  right; a longer value, or the address indented under a step where it would wrap beside the
  button, puts the button above its text.

The disclaimer is the footer's, as on every page; the scope section ends with one plain
sentence saying an AI's answer is its own reading of machine-computed records and not legal
advice, rather than repeating the disclaimer above the footer that carries it.

## `/privacy/` and `/terms/`: what is kept, and on what terms

Two prose pages one rung below home, linked from every page's footer beside "About this site" and
listed in the sitemap without a date, like `/about/`. Their words are constants in
`pages/legal_prose.py`; `pages/legal.py` lays them out. Every sentence states what the code does
and no more.

- **`/privacy/`** says what each part of an instance keeps about a reader. The static pages: no
  cookie, nothing stored, no other host asked. The MCP server: its per-day counts by tool, outcome
  and client name, and nothing else, and the address held in memory only as the key of its
  one-minute request window. With `--search`, the counts are kept 400 days by the search service
  and published as stored at `/usage/`, which the page links, and the search log (90 days, no
  address) has its own section; without it the page says a deployment with no search service
  counts nothing, and names no address nothing answers. With `--accounts` it links the account
  service's own notice at `/account/privacy` rather than restating it.
- **`/terms/`** says what the record is (free, as is, read-only), that it is not legal advice, in
  its own words, the MCP server's budget of 120 requests a minute from one address, that provision
  text comes one provision per call, by design, where the texts come from and on what reuse terms,
  and the code's licence. With `--changelogs-url` it links the methodology page's statement of the
  changelog data's licence.
- **The operator is not named on either.** `--operator`, `--operator-url` and `--contact` stay on
  `/about/`, the one page that names a deployment's facts; both pages link its "Who runs it"
  section when any of them is given, and say that none was configured when none is.
- **Neither prints the footer's word for trackers.** The golden counts that word once per page, in
  the footer's promise, so these pages say "no cookie" and "nothing stored" in their own words.

## The header link and the ask card

**Every page's header carries a filled pill, "Connect your AI"**, after the search box and before
the account link, outside the site's navigation, linking `connect/` under the page's own climb.
It is the one filled thing the bar holds; on `/connect/` it is marked `aria-current="page"` and
drawn as an outline instead. Below the shell width its label shortens to "Connect AI", with the
long label clipped rather than hidden so the link's name stays whole; below 72rem the navigation
takes the first row alone, so the search box, the pill and the account link wrap together and the
account link is never left on a row by itself; on a phone the pill follows the search box on the
second row and the account link closes it. To make room, the navigation's gaps and the search box narrowed on every screen, and
the script's placeholder became "Find an act or provision…", the box's label still naming
everything it finds. The pill is never hidden at any width, and paper drops it.

**Content pages carry an ask card**: home, every act, version, provision, amending-act,
substance and twin page, under the title block on every one but the version page. Prose pages, the not-found page and the
account shell carry the pill only. The card is an `<aside>` named by a small `h2`, "Ask your own
AI about …" with the page's own names, an outlined "Connect your AI" button on the heading row, up
to three questions as copyable chips in the markup `/connect/` uses, and one line: "ChatGPT,
Claude or a coding agent reads Emendrix's record and links each fact to its page. Not legal
advice." On act and amending-act pages it stands in the empty column beside the title block on a
wide screen (`ask--aside`); on a version page it follows the list of what changed, so the
changes lead a page whose masthead can run long. An inline card has a top margin, which collapses
into the block above, and no bottom margin, so it moves what follows it by its own height: 139px
at 1280x800 on a version and a provision page, where its bottom margin had made it 155px.

- **The questions are fixed templates over the page's own names** (`site_/ask_questions.py`): an
  act's label, a provision's coordinate in its human form, an instrument's short name, a
  substance's number, a version's date as a heading prints it. No clock is read and no model is
  called, so a card is a pure function of the build. Each names Emendrix once, and each chip
  copies exactly the words it shows. A question whose data the build lacks is left out, the one
  about where the sources differ is asked only of an act holding such a change, and an inline
  card keeps its leading questions only while they run to 128 characters together, the length
  that keeps them on one chip row at 1280px, and always keeps the first.
- **An act's label takes "the" only when it has more than one word**: "the AI Act", "the
  Medical Devices Regulation", but "GDPR", "REACH" and "MiCA".
- **The site's own words hold**: a question says "where the sources differ", never the word the
  record's field uses, carries no arrow, and never asks an AI to explain or interpret a
  provision, only to show, list or summarise what the record holds.
- **No dismiss button.** Dismissing would have to be remembered, and the site stores nothing on
  a reader's machine, so the card is always there and stays small: one chip on a phone.
- **The card says "Not legal advice"** in its own last line, beside the footer's disclaimer,
  because it is the one block on a content page that invites a reader to put a question to a
  model.

## No backend, and that is the more interesting decision

A minimal backend is the obvious alternative, and the static site has **none**. An optional
account service can stand beside it, linked only when the site is built with `--accounts` (below)
and described in [`./accounts.md`](./accounts.md); it is a separate process, and the static pages
set no cookie and store nothing either way. Static generation wins on longevity (files have no
dependencies to expire after six untouched months), on security surface (no server, no store, no
cookies, no analytics and no third-party request), and on ops cost (a volume and a web server that
serves files). The one concession is search: `search-index.json` is built at build time and read by a hand-written,
dependency-free script that renders the search box itself, so a reader without JavaScript meets
no dead control and still has `acts/` and the feeds. An architecture test holds the generator to
loading that one committed file and writing no markup of its own. The box is a combobox owning a
listbox of options: focus stays in the input, `ArrowDown` and `ArrowUp` move the highlight and
wrap at both ends, `Home` and `End` jump to them, `Enter` opens the highlighted result and
`Escape` empties the box and closes the list. An off-screen live region says how many results a
query found, politely, which is also what makes `Enter` on nothing highlighted honest: it opens
the first result, and the count of results has already been announced. Each result is a plain
link before it is an option, so the pointer, the middle click and copy-address never depended on
any of that.

The same script does two smaller things, each only on a page that has the elements for it. Every
element carrying `data-copy` gets a copy button (a question chip becomes the button itself, named
`Copy: ` and its question), which writes through the clipboard API, falls back to a selection,
and when both fail leaves the text selected and says which keys to press; one polite live region
says "Copied". On `/connect/` it turns the picker's six links into a tablist named by the "Which
AI do you use?" heading, following the WAI-ARIA tabs pattern, with the fragment kept in step
through `history.replaceState`. A page opened on a tile's fragment scrolls to the picker, and
again once the page has loaded, because the browser's own scroll to the fragment's panel comes
after the script has run. Neither stores anything or makes a request.

**The site loads that one script and no analytics of any kind, and that is a decision rather than
an omission.** Every page footer says "no cookies, no analytics, no third-party requests", and
analytics that cost nothing are paid for with a beacon script on every page: enabling one costs
that sentence, and the sentence is worth more than the numbers it would buy. What is used instead
adds nothing to the HTML. The host's own request statistics are derived server-side from traffic
it already proxies, which for a site whose product is a feed also gives the number that matters
most, how often `feeds/*.xml` was fetched. The two search consoles, which are the only place the
queries that surfaced a page and whether the act pages were indexed at all can be read, verify by
a DNS record and need no markup either; and if a verification file is used instead of a DNS record,
`write_site` never reads, moves or deletes anything it did not write, so a file dropped into the
deployed directory survives every rebuild, and `--prune` keeps both consoles' verification files
by name (below). No code was needed for either console, and none is
planned.

## `--site-url`, `--repo-url` and `--changelogs-url`

`--site-url` is the one fact the generator cannot infer, and everything absolute needs it: an Atom
link, an entry ID, a canonical address, an `og:image` and a sitemap `<loc>` are all absolute by
definition. Without it no feed file, no `sitemap.xml`, no `sitemap-substances.xml`, no `sitemap_index.xml` and no `llms.txt` is written, `/feeds/` says
why, and no page carries a canonical, an Open Graph tag or a JSON-LD block at all. All of it or none of it,
per page: a page carrying `og:title` with no `og:url` renders a preview that is wrong, which is
worse than a page with no preview. Entry IDs are the address an event is published at, the
act page's fragment under the site base, so a rebuild at one base never re-notifies a subscriber
and moving the base reissues every entry once; the entry's link follows the content to the event's
own page.

It also never prints where the changelog repository lives on the operator's machine. That path is
somebody's home directory, and a public site is the wrong place for it; the paths it does print
are the stable ones inside that repository. `--repo-url` turns those into links once a public home
exists, `--changelogs-url` names the changelog repository's own public home in the footer and on
the methodology page and turns the path each event page closes with into a link into that
repository, and all three URL flags are refused unless they are `https://`.

A `--repo-url` or a `--changelogs-url` on `github.com` yields file links, at
`<repo>/blob/main/<path>`, because that is where that host serves a committed file (verified for
the report on 2026-09-03 and for a changelog document on 2026-09-04). Any other home yields the
paths as text: the layout of a forge nobody has checked is a guess, and a link that 404s under the
sentence establishing where every figure on the methodology page came from is worse than no link
at all. The ref is `main` rather than the evaluation report's own revision, since `eval run`
records the revision of the tree it scored and the report is committed after it. An event page's
link is to the changelog file and never to a heading inside it: that host derives heading anchors
from heading text, so a deeper link would break silently the day a heading is reworded.

## `--operator`, `--contact` and `--watch-state`: the facts only a deployment has

Four flags carry things no committed artifact can know, and each renders on its own or not at all.
`--operator` and `--operator-url` name whoever runs this instance, `--contact` is an address a
reader may write to, and a build given none of them renders `/about/` without its "Who runs it"
section rather than with a placeholder where a person should be.

`--watch-state` is the fourth and points at the file the poller keeps its own record in, the path
`emendrix watch --state-file` names and, in the reference deployment, the file on the `state`
volume. With it `/about/` says two things it cannot otherwise know: the date the corpus was last
checked for changes published up to, and how many consolidations have been announced whose text is
not published yet, with the date the oldest of them was first seen. That is the difference between
a corpus that is quiet and one that has stopped, and it is the reader's to judge: the page states
the two facts and draws no verdict from them.

**The date is a cursor, not a run time.** Every poll reads a window ending at midnight that
morning, so what the file records is how far the corpus has been read, which is what the sentence
says. A missing, unreadable or foreign-schema file is not an error: the build says nothing about
polling and writes the page it writes without the flag, because a site that goes down over a
courtesy is worse than a page with one fewer sentence. Nothing is imported from the poller to read
it, the site being a rendering of documents somebody else wrote; the file's shape is pinned by a
test that builds a real state file and reads it back. The same record reaches
`api/v1/catalogue.json` per act, as `checked_through` and each act's `waiting` list (see
[`api.md`](./api.md) §"The catalogue"), so a program can tell a quiet act from a waiting one too.

## `--accounts`: linking an account service

An account service, if a deployment runs one, answers under `/account/` on the same host as the
site. The static site cannot know that, so a build says it with `--accounts`, which is off by
default and refused without `--site-url`. Without it nothing on the site links to `/account/` and
no file below is written. With it the build adds:

- **"Watch this provision"** on every provision page, after the feed and the CI example, linking
  `account/watch?act=<key>&loc=<canonical location>`, and **"Watch this act"** on every act page,
  after its Atom feed, linking `account/watch?act=<key>`. The act is named by its key, never by
  the page's slug, and both values are percent-encoded.
- **"Account"** at the end of the header bar on every page, after the search box and the
  "Connect your AI" pill and outside the site's navigation, linking `account/` with
  `class="account"`. The word is true whether the reader is signed in or not, and the address
  shows a signed-out reader the sign-in page. It sits in a slot of its own, still the bar's last,
  so an account service can put the reader's identity there without touching the navigation.
- One sentence on `/about/`, after "Nothing about a reader is stored anywhere.", naming the
  account service, the address and watchlists it holds, its one cookie and its privacy notice
  at `/account/privacy`. The static pages themselves still set no cookie and store nothing.
- **`account-shell.html`** at the site root. It is not a page for readers and nothing links to
  it. It is the site's own chrome, the header, the stylesheet, the search script and the footer
  with the disclaimer, with five markers an account service splits it on and fills, in this file
  order: `<!--emendrix:title-->` as the whole text of `<title>`, `<!--emendrix:description-->`
  as the whole value of `<meta name="description">`, which the service fills with a page's own
  sentence or with nothing, `<!--emendrix:account-->` where
  every static page has the `Account` link, which the service fills with the reader's identity
  or leaves empty, `<!--emendrix:content-->` as the whole of `<main id="content">`, and `<!--emendrix:footer-note-->` in the footer where every other page
  says it sets no cookies, since a page that keeps a reader signed in does. Every reference in it starts from the site URL's path, as on the not-found page,
  because the service serves these bytes under its own addresses. It is marked `noindex`,
  declares no canonical address and no link preview, and is left out of the sitemap.

The stylesheet carries the rules those pages need whether or not the flag is set: `form.stack`,
labels, text and email fields and `select`, `button` and `.button` with the `.secondary` and
`.danger` variants, `.check` rows, `.notice` and `.notice.alert`, and `table.list`, all drawn
from the site's tokens and so right in both colour schemes. It also carries the account pages'
own families: the header link and its signed-in form with an initial and the address (clipped,
never hidden, on a phone), the page head and tabs, panels and banners, the list switcher, the
watched acts and their item rows, settings sections with choice cards and option rows, row
lines, the danger zone, the first-visit steps, the `On` and `Off` words, a `textarea`, a `.back`
link and the `.button.small` and `.button.quiet` variants.

## `--search`: the header box as a form to the text search

A search service, if a deployment runs one, answers under `/search` on the same host as the site:
a page at `/search` and a JSON API under `/search/v1/`, both described in the service's own
documentation. The static site cannot know that, so a build says it with `--search`, which is off
by default and refused without `--site-url`, because the not-found page is served under whatever
address a reader typed and its form must start from the site's own root. Without the flag no file
carries a search form, `data-text-search` or a `/search/v1/` path. With it:

- **The header's search mount is a form.** On every page, and in `account-shell.html`, the empty
  `<div id="search">` becomes `<form id="search" ... data-text-search role="search" method="get"
  action="<root>search">` holding a visually hidden label and `<input type="search" name="q">`,
  so the box searches the text without JavaScript. The form is the mount rather than a wrapper
  around it, so the sheet's `#search` rules lay out the same one field either way. Under the
  account shell the service's pages drop the script, so the form is what works there.
- **The script adopts the form's field** instead of adding its own, keeps the name search it has
  always run, and ends every list it shows, `No results` included, with one more option, `Search
  the text for "<query>"`, a link to the form's action with the query. A query under two
  characters shows no list and so no such row. `Enter` with no row highlighted is left to the
  browser, which submits the form; with a row highlighted it opens that row, as before. The row
  exists only in the live page, built by the script from the form's action, so the script still
  makes no request but the two index fetches and no static file carries a search URL.
- **The not-found page** carries a second form to the same place, empty, under the sentence `Or
  search the text of the watched acts.` and named apart from the header's by its `aria-label`.
- **The `/api/` page and `llms.txt`** carry a short Search paragraph, before the MCP section on
  the page and as its own section after the MCP server's in the file, naming
  `/search/v1/provisions`, `/search/v1/changes` and `/search/v1/text`, saying the answers are live
  and `noindex`, and that text comes one provision per call. The endpoints are named, never
  linked.

The guardrails hold with the flag and without it, and `tests/site_/test_search_flag.py` holds
them over two built trees. **A search URL is never linked from a static file**: the only way a
static page reaches one is a form a reader submits. **No sitemap lists one.** **`robots.txt` does
not disallow `/search`**, and that is deliberate: every answer under it carries `noindex`, which a
crawler only reads by fetching it, while a disallowed address that something elsewhere links can
still be listed by its address alone. **No page declares a `SearchAction`**: its one consumer was
Google's sitelinks search box, retired in 2024, so the markup would promise nothing and would
hand a crawler a search URL. The stylesheet styles a search field inside a `form.stack`, which
the not-found page's form and the service's search page share; the header's field keeps its own
`#search` rules.

The search page's own components live in the same sheet, in `style/search.py` and
`style/search_rows.py`, because a search service carries no CSS of its own and renders into the
account shell, which links this sheet and nothing else. `style/search.py` holds the box
(`form.searchbar`), the `.controls` row where the scope buttons (`.scope`) and the filters
(`details.refine`, a quiet "Filters" control at the row's end whose open panel takes the full
width below the tabs) share one rule, the removable `.chips`, the answer card (`.named` and its
variants) and the example searches (`.doors.ways`, each kind an `.examples` row of one-line
forms). `style/search_rows.py` holds the result rows (`ol.hits` of `li.hit`), with a serif
`.excerpt` and `<mark>` on the matched terms, set in the semibold so a match never rests on its
tint. A row's caption is `.caption--act`, the act's name in the act's colour and square, as the
home page's version cards draw it. A change row's excerpt is `.excerpt--redline`, whose `del` and
`ins` are struck through and underlined on their tints exactly as the site's diff draws them,
under forced colours too. A provision row's `.meta` line opens with a decorative `.strip`, one
`--type-version` disc per version that changed the unit on a `--rule` hairline, the newest
larger, dropped on paper and drawn as rings under forced colours, with the dates in words beside
it. Each row's `.meta` line holds its facts and links left-aligned, and the `.also` and `.twin`
lines sit under it. A page whose masthead is `.masthead--search` hides the header's box by
`:has()`, the only screen rule that hides `#search`, so a page never shows two search boxes;
every other page keeps it. The first heading after that masthead, a sibling of it, is set at a
row heading's size and sits close under the controls: the controls keep no bottom margin, the
masthead pads its foot by `--space-3` and the heading's top margin is `--space-3`, so the gap is
40px at every width, and no other page's spacing moves. The class names are listed in
`tests/site_/test_style.py`, so a rename fails there.

## `--comparison-cache`: the one flag that changes speed and not output

Almost all of a build's time is the before/after comparisons the change pages show: a word diff
of two provision texts. The texts of a committed changelog entry never change,
so neither does their comparison, and without this flag every build computes every one again.
`--comparison-cache <dir>` keeps them between builds.

**What is stored is the matcher's answer and nothing else.** One JSON file per comparison, at
`<dir>/<key[:2]>/<key>.json`, holding the two token counts and the opcodes
the comparison returned: no text, and no ratio, which is derived from the opcodes by `difflib`'s own
formula and so is the same float. The key is a SHA-256 over the algorithm's identity and both
texts in full, so an answer is only ever asked for by the texts it was computed from, under the
matcher that computed it. The algorithm's identity names the interpreter's version, since
`difflib` ships with it: a Python upgrade costs one slow build and never reuses another matcher's
answer. The matcher is `cydifflib`, `difflib` compiled rather than another algorithm, verified on
2026-10-07 to return `difflib`'s exact opcodes and ratio for every comparison the production site
makes, and a test holds the two equal; it is why a cold build takes about a minute rather than
eight.

**A stored answer is checked before it is used, every time.** It must name the two texts'
exact token counts, its opcodes must cover both
texts from start to end with no gap or overlap and alternate between unchanged and changed runs
the way `difflib` emits them, and every run it calls unchanged must be token-for-token identical
on both sides. An entry that fails any of it, or that is missing,
truncated, unreadable or of another schema, is computed again and written back. A build with no
cache, a cold one and a warm one therefore writes byte-identical trees, and a test builds all
three and compares them.

**There is no default directory.** The site never decides where a file lives outside the tree it
is given; only the HTTP response cache and the poller's state do that. Without the flag the build
runs exactly as it did before the flag existed. The directory is the tool's and is disposable:
deleting it costs one slow build and nothing else, and nothing should be put in it by hand. It
should be a directory of its own rather than the HTTP response cache's; the reference deployment
puts it at `comparisons/` beside that cache's `emendrix/` on the same volume.

Two builders may share one directory. Every entry is written to a temporary file of its own and
renamed into place, and two writers of one key write identical bytes, so a race costs a
comparison computed twice and never a torn file. A directory that cannot be written is said once
on stderr and the build finishes with the site it would have written anyway. With the flag the
summary gains a second line, `comparisons: N reused, N computed, N rejected`, where `rejected`
counts entries that were there and could not be used, unreadable or not fitting, each of which
was computed again and is counted among the computed too.

## `--prune`: deleting what a build did not write

`write_site` only ever writes, so a page the build stops producing is served for as long as the
directory lives. On 2026-10-19 the hosted volume held 28,934 files of which 202 the latest build
had not written: about 180 provision pages under an earlier numbering or unit scheme (`an-17`
where the build now writes `an-xvii`, and `tit-xi/` or `cha-va/` pages from before division codes
stopped being units), one amending act's page, and 21 earlier stylesheets and scripts.

`--prune` deletes, after the build has written, every regular file under `--out` it did not
write, then every directory that held one and is left empty; `--out` itself is never removed, and
an empty directory a person made is left alone. `--prune-dry-run` writes the site the same way
and lists on stderr, sorted, what `--prune` would delete, deleting nothing. The two are refused
together. Without either, nothing is deleted, which is the default because `--out` belongs to the
operator and a self-hoster's directory may hold files this tool never wrote. The summary goes to
stderr as `pruned: N files, N empty directories`, or `prune (dry run): N files would be deleted`
followed by the list.

**Kept whatever the build wrote:**

- anything whose name, or any of whose directories' names, starts with a dot (`.well-known/`,
  `.htaccess`);
- `google<token>.html` and `BingSiteAuth.xml` at the root, the two consoles' verification files;
- at the root, any file named as the stylesheet, the script or a font would be under another
  digest, or under its plain name from before names carried one (`style.css`,
  `style.<8 hex>.css`, `search.<8 hex>.js`, `sans-400.<8 hex>.woff2`). A page the edge still holds
  for up to its 600-second lifetime links the previous build's asset by its old digest, and a
  stylesheet held for its day names the previous fonts, so deleting them would break a page
  between a deploy and the edge's next fetch. These are a few kilobytes each and accumulate one
  per build that changes them;
- symbolic links, and anything that is not a regular file. Links are never followed, so a link to
  a directory outside `--out` is neither listed nor entered, and every path is checked to resolve
  inside `--out` before it is deleted.

The decision is `site_.prune.stale`, a function of the paths present and the paths written that
touches no disk, and the tests drive it on paths alone as well as through the command.

## The honesty rule, made structural

What all of this makes structural rather than aspirational is the honesty rule. Every page is a
*rendering of things already committed*, the changelog documents the loop wrote and the dated
evaluation report, so no page can obtain a figure with no provenance: there is nothing to fetch
and nothing to compute. The methodology table is built from the same `MetricRow` objects the
published table is
([`../src/emendrix/eval_/metric_rows.py`](../src/emendrix/eval_/metric_rows.py)), so the
two cannot disagree about a number *or* about the caveat attached to it, and a synthetic-cassette
qualification softened in one place softens in both. The committed golden tree
[`../tests/site_/golden/`](../tests/site_/golden/) is asserted file-by-file against what the command
writes, and it is wired to the *newest* committed report, so a new measurement breaks the test
until the site is regenerated, exactly as it does for the published table. Two builds of one set of
artifacts are byte-identical; a rebuild on a quiet day produces no diff.
