# Search

Search finds a provision, or a recorded change, in a reader's own words, and leads to the page
that tells its history and to EUR-Lex for the authoritative text. It is a finder and nothing
more: ranking says how relevant a result is to a query, never whether, which or how anything
changed, and a result that rests on similarity alone says so. It lives in the account service's
workspace member ([`../packages/emendrix-service/`](../packages/emendrix-service/)), beside the
pipeline, and the pipeline does not know it exists. This page describes the code as it stood on
2026-11-30.

It reaches readers three ways, all answered by one process, `emendrix-service search serve`:

- **A JSON API** under `/search/v1/`: `provisions`, `changes` and `text`. The routes, parameters
  and fields are in [`./api.md`](./api.md) §"Search".
- **Four MCP tools**: `search_provisions`, `search_changes` and `provision_text` ask the search
  process; `provision_twins` reads the committed twin map and does not
  ([`./api.md`](./api.md) §"MCP server").
- **A page at `/search`**, server-rendered into the site's shell, with no script. It answers the
  site's not-found page until the operator opens it (`EMENDRIX_SERVICE_SEARCH_PAGE_OPEN=true`).
  A site built with `--search` turns its header box into a form that submits to it
  ([`./site.md`](./site.md) §"`--search`").

**Not legal advice.** Every answer, JSON and MCP included, carries the disclaimer. A search
result is a pointer to a published page, and consolidated text is documentation: only the
Official Journal is authentic, which every text answer says.

## The rules search is held to

Two rules bind every member that searches, and both are checked by the member's own tests.

- **A model may rank and match; it decides nothing.** Beside the pipeline, an embedding model
  may order results by relevance to a query. It never decides whether something changed, which
  provisions a change touched or how a change is classified, and it never states what a
  provision means: no search answer carries a sentence a model wrote. A result that rests on
  similarity alone is labelled a similarity match. The record's own facts (a change, its
  `disputed` flag, its dates) are shown as stored.
- **Members read the text store; the embedder has one home.** A member reads the pipeline's
  output only through published artifacts (the changelogs repository, its index, the static JSON
  API) and the text store, which the pipeline writes beside the changelogs and which is
  published to members and not to the public web. Embedding calls live in one client module per
  member (`search/embedder.py` in the service; the MCP server embeds nothing and asks the search
  process through `search_client.py`). Without an embedder search is keyword-only, and CI uses a
  deterministic fake embedder (`search/fake.py`) and never reaches the network.

## What is searched

- **Provisions**: every node of every version in the text store, for every act the store holds,
  read through `emendrix_record.texts` ([`./text-store.md`](./text-store.md)). A provision
  search reads one version per act: the current one (the stored version with the greatest date),
  or with `in_force_on` the one with the greatest date on or before it.
- **Changes**: every change the published record states, as `load` put it in `content`, read
  with its payload through `emendrix_record`. `since` keeps changes in force on or after a date.

Both can be narrowed to one act (`act=eu/32017R0745`, or the bare key), and to one sector
(`sector=`, matched exactly against the domain the watchlist gives each act, the `domain` that
`list_acts` and the catalogue name). The sector filter narrows both ranking halves and what the
query names outright alike; a sector no act carries finds nothing, which the answer's notes say,
and is not refused.

**Documents.** What the semantic half embeds and ranks is a document, one text short enough for
the embedder to read whole:

- A top-level unit (an article or an annex) is a document when its comparison text is at most
  **7,200 characters**, about 1,800 tokens at four characters a token, which leaves room for the
  prompt inside a 2,048-token window. Otherwise each child is tried under the same rule, and so
  on down. A node over the budget with no child is a document anyway: the embedder reads its
  opening and drops the rest, and the index run counts it as `truncated`.
- A provision document is embedded **without its heading**. The heading enters only the keyword
  half, which is what lets the heading proxy below ask the semantic half by title without handing
  it the answer.
- A change document is the change's heading, its stored sentences and the text the change left
  (the text before, for a deletion), cut at the same 7,200 characters.
- Text is stored and embedded once per digest: a unit unchanged between versions shares its tree,
  a node whose comparison text did not change shares its text and its vector, and a new
  consolidated version costs only its changed nodes. A vector is filed under the embedder's model
  and revision as configured, and the semantic half reads only the vectors of the configured pair.

## How a query is answered

1. **What the query names outright is answered first**, with `match` `exact`
   (`search/resolve.py`). Three forms are read and nothing else is guessed: an act named by its
   label, an alias or its key, followed or preceded by a reference the record's location parser
   accepts (`MDR 10(9)`, `MDR Article 10(9)`, `Annex IV 32017R0745`; a reference starting with a
   digit is read as an article), which resolves to that node of the version searched; an act
   named alone; and a CAS or EC number, bare or after `CAS` or `EC`, that some loaded table row
   carries, which resolves to the provisions and changes listing it. A reference deeper than the
   parser reads, `MDR 10(9)(a)`, is read to the deepest prefix it does read, `Art. 10(9)`, by
   dropping parenthesised groups from its end and nothing else, and one note names what was not
   read: the record spells a point below a paragraph two ways (`AR n PA m ALN k PTA (x)` and
   `AR n PA m PTA (x)`), so mapping it to one location would be a guess. `MDR 10 bis` still
   resolves to nothing. The keyword half cannot see a coordinate (`AR 10` is not a word to the
   text-search configuration), which is why this runs first.
2. **The keyword half**: `websearch_to_tsquery('english', q)` over the documents' text and, for
   provisions, their headings at twice the weight, ranked by `ts_rank_cd`, the best 50.
3. **The semantic half**: the query embedded as a search query, the 50 documents nearest by
   cosine distance among vectors of the configured model and revision.
4. **Fusion** by reciprocal rank, `k = 60`: a document scores the sum, over the halves that found
   it, of `1 / (60 + rank)`, ties broken by key, so one query over one index always lists the same
   order. Provisions are then collapsed to one result per act and unit, the unit's best document
   being the one shown.

**The order of changes.** A change search takes `order`: `best`, the default, lists what the
query named first and then the fused ranking; `newest` lists what the query named first, in its
own order (newest in force first), and then the rest of the same kept pool by in-force date,
newest first, the undated last, ties broken by key. `newest` reorders the pool the ranking kept;
it does not search by date, so `matches` and the cursor are the same either way, and a change
outside the pool is not listed under either order. Every change since a date is what
`changes_since` and the feeds answer. A provision search takes no order.

**Why both halves.** The keyword half finds the law's own words, sees headings, and is what a
reader who knows the term expects; it finds nothing when the reader's words are not the law's.
The semantic half finds related wording in other words, and it also finds wording that is only
near. Fused, each covers the other's miss, and each is a separate function so it can be measured
alone.

**Why a result is listed.** `match` is `exact` (the query named it), `keyword` (its words
matched), `similar` (its wording is near the query's) or `keyword+similar` (both); the page
tags only the third, "≈ similar". A `similar` result carries the note "similarity match:
related wording, not a statement that the provision is about the query". With no embedder, or one
that does not answer, `mode` is `keyword-only` and `notes` says so; on the page the sentence is
"Similar-wording search is unavailable right now, so these results match your words only."

**What a result shows.** A coordinate and its label, written the way every page of the site
writes that location, by the same alinea rule (`Art. 10(9)`, `Art. 3(1)(41)`, `Annex VI part C`; account pages and mails
keep their own `Article 10(9)`), the heading, an excerpt of at most 300 characters of comparison
text (one sentence where one can be cut, `[…]` where cut), why it matched, the history the
record holds (`changes` and `last_changed`, and `change_dates`, the dates of the stored versions
a recorded change to the unit produced, oldest first, a version with no date left out), the
version read and its date, and two links:
the provision's page on the site, or the act's page for a provision no change has touched, and
EUR-Lex at the unit. A point's label leaves out an alinea the act does not print: when the
result's own version, read from its unit's indexed tree, shows that no other alinea of the same
parent holds a point, `AR 3 PA 1 ALN 1 PO 41` is `Art. 3(1)(41)`, while the AI Act's
`AR 43 PA 1 ALN 2 PTA (a)`, under a paragraph whose two alineas both hold points, keeps
`Art. 43(1)(2)(a)`. A unit whose tree is not indexed for that version prints every level. The
trees are read in one query for the whole page of results. `text_args` are the exact arguments
that fetch the provision's text. Every address is absolute and none is a search address. `disputed` is true when any stored change to
the provision's unit is marked disputed, as the record stores it; the search decides nothing
about it. `marks` says where the query's words sit in the excerpt, as half-open offsets
counted in Unicode code points, so the page can mark the words without parsing the excerpt. A
keyword excerpt's marks are read from a second `ts_headline` of the same fragment with control
characters as its selectors; any other excerpt but an `exact` one (a `similar` result, or the
opening of a text) is marked after it is cut, by one `ts_headline` per page with `HighlightAll`
over the excerpts themselves, so every word the keyword half's parser matches is marked with
its own stemming. An `exact` result was named, not found by its words, and has none; neither
has an excerpt holding no query word.

An answer's `matches` is how many results the search kept for the query, every page together:
the fused list, collapsed, before paging. Each half returns at most 50 documents, so it is
bounded by those pools and is the best N, never a total of everything that mentions the words.

An answer's `nothing_matched` is true when the keyword half found no document, nothing was found
`exact`, and the query named nothing outright (an act counts as named, so a query that names one
is never `nothing_matched`). Every result listed is then a similarity match: in hybrid mode the
semantic half still returns its nearest neighbours, and they stay in `results`, every one
`similar`, so the field is what tells a reader or a client that they may be unrelated to the
query. In keyword-only mode such an answer has no results. There is no distance threshold: a
similarity distance has no fixed meaning across embedding models, and a keyword miss does, so the
rule is deterministic and the query log can count it exactly.

A change result shows the changed provision's own words, read at the version the change
produced, or, for a deletion, at the version it was deleted from. The first place the store
holds, in this order, is read: the first changed leaf the record names in `changed_within` (the
first coordinate no later one lies within, the record listing a node before its children), the
change's own location, then its unit. A node below the unit shows its opening sentence, cut the
same way, starting with its own number as the change's page prints it. The whole unit shows its
first body sentence: from the front of its comparison text, its label (`Article 44`,
`ANNEX VII`) is skipped, then, only when the label was there, the record's heading where the text
continues with it, or else a run of words in capitals (an annex's title), then one paragraph
number (`1.`, `2.1.`, `(a)`). The rule is mechanical over the string and reads no law; a unit
whose text is nothing but those shows it whole. A coordinate only the old version has is not
stored at the new one, so the next place is read, never the old wording. Where the store holds
none of them the excerpt is empty. It is never the change's explanation. The explanation, which a model wrote, is part of the indexed change
document and so is ranked on, and it is shown on the change's page, never in a search answer. A
change result also carries the unit's `heading` and the record's `change_type` as stored,
`marks`, where the query's words sit in its excerpt, marked as a `similar` provision's are, and
`unit`, the top-level unit (article or annex) the change belongs to.

A `MODIFIED` change also carries `redline`, a fragment of the difference: the search service
reads the first place above that the store holds at both the version the change produced and the
one its event started from, splits both comparison texts into words at whitespace, and compares
them with Python's `difflib` (`autojunk` off, so a frequent word is never treated as noise). The
fragment is the first run that differs, with up to 8 unchanged words before it, then the runs
after it while no more than 8 unchanged words follow the last one shown and the whole stays
within 300 visible characters, each cut end marked by a `same` part `[…] ` or ` […]`. Its parts
are `same`, `deleted` and `inserted`, in reading order, and joined they read as prose with single
spaces. It is an excerpt made at query time, not the record's redline: the service's word
segmentation may draw a change differently from the change's page, which carries the full
redline, and it never carries a count of characters or words. A text read only to its first 2,000
characters gives no fragment when its first difference falls in the last 50 words of either
side, because the difference may be the cut's own. Equal openings, an inserted, deleted,
renumbered or deferred change, and a change neither side of which is stored give none. It is
never a model's sentence. `redline_marks` are the query's words in the fragment's joined text,
and `heading_marks` are the query's words in `heading`, given only when the heading holds no run
of whitespace to collapse, so the offsets always count into the heading as stored; a change the
query named carries neither.

**Provision text** (`/search/v1/text`, the MCP tool `provision_text`) returns one provision per
call and never more: the version asked for, else the one in force on `at`, else the current one,
paged behind the visible markers the MCP server's `get_change` uses, with the child locations in
`parts` so a large annex is read one part per call. `pending` is true when the record names an
amendment published on or before `at` that is not yet consolidated. There is no bulk text
endpoint.

**A deleted article or annex** is never a result, because the version that deleted it stores no
text for it. Asked for its text, or for the text of a point below it, the answer carries none:
`deleted` names the unit, the act that deleted it, the version read and the newest earlier stored
version that holds it, and `unavailable` says the same in a sentence. The caller may then ask for
that version by name. A search that names such a unit carries the sentence as a note,
shown on the page in the card for what was named. This rests on the list in the stored version's
header alone ([`text-store.md`](./text-store.md)): a version indexed from a file without the
list, or a unit not on it, is answered "has no provision at", and nothing is inferred from an
absence.

## The page

`/search` answers in the site's own words, and every navigation inside it is a GET form button,
never a link, so the page links no search address at all (a fragment to its own similarity
paragraph is the one in-page link). From the top:

- **The box.** One field and its button, under the trail, with no caption above it (the page's
  one `h1` is visually hidden); the field takes the focus only when nothing has been asked. The
  header's own box is hidden on this page.
- **The controls**, one `div.controls` row under the box holding the scope and the filters, so
  the page spends its height on results.
- **The scope**, "Provisions" or "Changes": two submit buttons that keep the query, the filters
  and the order; the date and the order are dropped when the scope becomes provisions. The
  buttons sit in a `role="group"` element labelled "Search in" inside their form, since a
  `<form>` may not carry that role itself.
- **Filters**, a `<details>` on the scope's row whose summary reads "Filters" and then the
  filters in force ("every act · any date", "· newest first" when chosen), open whenever a filter
  or the newest-first order is set or a filter could not be read: the act, the sector (an act's
  domain, as `/acts/` groups them) and, for changes only, "In force on or after" and "Order"
  ("Best match first" or "Newest in force first", the API's `order`). An act whose label is one
  word, an abbreviation such as `BPR`, is offered with its long name beside it, "BPR (Biocidal
  Products Regulation)"; chips and the summary keep the label. An unreadable date is said beside
  its field and not applied, and an order the page does not offer is the best match first.
  "Clear filters" sends `clear=1`, which drops all three filters and the order. Each filter
  applied, and the newest-first order, also shows as a chip under the results header, a button
  that removes it.
- **The named card**, on the first page only, when the query names something outright: the
  provision it named, lifted out of the list with its excerpt, its history in dates, "Open its
  history" and EUR-Lex; the act it named, to which the list is then limited; the CAS or EC number
  it named, with its substance page on the site; or the engine's sentence that the version
  searched holds no such provision, with "Search every act" when an act filter is set. The
  engine's sentence on what part of a deeper reference was not read follows as a line.
- **The rows**, each named as the page it opens names it: the act's name as the caption, in the
  act's colour and square as the home page's version cards draw it, with the row's tags at its
  end; the label and heading as the site writes them, the query's words marked in the heading
  too; then the law's own words, and one meta line of facts and links, nothing pushed to the far
  edge. Two marks with only whitespace between them are drawn as one.
  - A **change** row shows its redline fragment when the answer carries one (a MODIFIED change):
    the words removed in `<del>` and those added in `<ins>`, drawn as the change page's redline
    draws them, with the query's words marked inside; otherwise its excerpt. Its meta line reads
    "In force 5 May 2017" or "In-force date not recorded", then "Full redline", linking the
    change on its version page, then EUR-Lex.
  - A **provision** row's meta line opens with a small strip of dots, one per dated version a
    change to its unit produced (at most six, oldest first, the newest drawn larger; decorative,
    hidden from screen readers), then says the same in words: "Changed once, in force 11 March
    2023", "Changed 3 times, in force 1 May 2021, 11 March 2023 and 19 July 2026", "Changed 7
    times, first in force 1 May 2019, last 19 July 2026". The count is the record's count of
    changes, never the number of dates, because a version with no recorded date is left out of
    the dates. With no dated version the line is the record's count, "last in force" only when
    the version read is the one the newest change produced, or "Not changed since the first
    stored version". It never prints a version identifier.
  - **Why it matched.** A change listed for its words (`keyword` or `keyword+similar`) whose row
    shows no mark at all, in its heading or in the fragment or excerpt shown, carries one line:
    "Your words are in this change's explanation or further into its text." The change document
    is one unweighted text, so this names where the words are not, never which field matched;
    the explanation itself is never shown.
  - Tags: "≈ similar" on a similarity match only, "sources differ" on a disputed provision or
    change, and a change's kind (Inserted, Modified, Deleted, Renumbered, Deferred). A heading
    that only repeats the label, compared case-insensitively with spacing collapsed and "Art."
    read as "Article" ("Annex VII" over "ANNEX VII", "Art. 44" over "Article 44"), is not shown,
    and a heading that opens with the label's last number followed by "." or ")" is shown
    without it ("Clinical evaluation assessment" under "Annex VII section 4.5.5", not "4.5.5.
    Clinical evaluation assessment"); the API's `heading` is the record's and keeps it.
- **A unit's changes together.** When several change results on one page belong to one unit
  (`corpus`, act and top-level unit), the later ones are not listed as rows of their own but as
  lines under the highest-ranked one, "Also changed: Annex XI 1.1.3, in force 1 January 2020",
  each linking its own change. This is grouped before twins are, and a row that gathers such
  lines is never itself moved under a twin. Like twins, it is presentation only: the ranking,
  `matches` and the pager are untouched, and nothing is grouped across pages.
- **Textually similar units together.** When two results of one kind on one page stand for the
  two units of a published twin pair, the lower-ranked one is not listed as a row of its own but
  as a line under the higher-ranked one, "Textually similar: Art. 40, IVDR", linking its page.
  "Textually similar" means the two units share most of their words by the twin map's measure,
  and the similarity paragraph then says it says nothing about whether they mean the same.
  Results are paired by `(corpus, act, unit)`, never by label, since twins are often numbered
  apart: a provision result only when it is on its unit's own node (a hit below a unit stays a
  row of its own), a change result by the unit it changed, wherever in that unit the change
  sits. A change joins only a change and a provision only a provision, and a result joins only a
  row it is itself paired with. A change's line carries its in-force date ("Textually similar:
  Annex VII, IVDR · In force 26 May 2022"), the one fact of its row; the similarity paragraph
  then adds that under a change it pairs the two units, not the two changes, for the maps say
  nothing about the amendments. A change result from an answer that names no unit is never
  paired. This is presentation only: the ranking,
  `matches`, the header, the pager's "Results a–b" (which counts ranked positions, so a page
  with a grouped result shows fewer rows than its span), the API and the MCP server are
  unchanged, and nothing is grouped across pages. The maps are read from the `api/v1/twins/` of
  the built site whose `account-shell.html` the page fills (`EMENDRIX_SERVICE_SHELL`), once,
  and again whenever a file there changes; so grouping needs that site to include
  `api/v1/twins/`. Without a shell, or without maps, the rows are simply not grouped, and an
  unreadable map is skipped and named once in the log.
- **The header and the pager.** "Best 47 provisions for “q”" counts `matches`; the pager is a
  form of two buttons around "Results 1–10 of the best 47", and the last of several pages says it
  is every match the search keeps. With the newest-first order the header ends ", newest first".
  The sentence on what a similarity match means appears once, at the foot of the results, and
  only when a row is marked similar; the sentence on "Textually similar" only when a row has a
  twin under it. A page with neither has no such paragraph.
- **When the words matched nothing.** An answer that is `nothing_matched` but lists similarity
  rows shows the "Nothing matched" card first, its sentence, the filter chips and "Try instead",
  then the rows under "Nearest by meaning, may be unrelated", never "Best N". The pager's span
  reads "Results 1–10 of the nearest 17", and its last page says it is every result the search
  keeps. The example searches are not shown under rows. An answer with no rows at all is the plain
  "Nothing matched" state below.
- **Example searches**, when nothing is asked or nothing matched: two provisions, two sets of
  words and one substance number, each read off the record in a fixed order and never written by
  hand. The provisions are the first changed article numbered above 2 of each of the first two
  acts by label that have one; the words are the first heading of each of the first two acts in
  roster order that have one, units in canonical order, not an opening article's and not the
  words already offered, quote marks stripped; the substance number is the smallest `cas:`
  identifier the record's tables hold, in identifier order, offered without its scheme
  (`50-00-0`), and left out when the tables hold none. Then the sectors of the act index with
  their counts, then the API. A search that found nothing first offers up to three buttons that
  each change one thing: the other scope, every act, every sector, no date.

## What is stored, and where

The index is the `search` schema of the service's Postgres, created by migration `0003`, which
needs the `vector` extension (pgvector 0.7.0 or later; the reference image is
`pgvector/pgvector:pg17`). Twelve tables: `versions`, `units`, `trees`, `texts`, `verbatim`,
`anchors`, `pages`, `change_docs`, `embeddings` (halfvec of 768 dimensions with an HNSW cosine
index), `queries` (the query log), `usage` (the MCP server's usage counts, added by migration
`0004`, its third kind admitted by `0005`) and `runs` (one row per index run). Migration `0006` adds
`versions.deleted`, the units each version's source marks as deleted, null when its stored file
does not say. A version already indexed is not read again, so after a store rebuild the lists
reach the index with `search index --rebuild`.

**It is derived and never backed up.** Every row but the query log, the usage counts and the run
history is rebuilt
from the text store, the site's catalogue (the page addresses are copied from
`api/v1/catalogue.json` so no request reads the file) and `content`. The nightly dump takes `app`
and `notify` only ([`./accounts.md`](./accounts.md) §"Backups"). `verbatim` holds the stored
text of every unit indexed, once per distinct text, so that a text call answers from the database;
it is the text store's text in another place, under the same rule: served one provision per call
and never whole.

**`emendrix-service search index`** fills it, incrementally:

```bash
emendrix-service search index                       # what is new since the last run
emendrix-service search index --act eu:32017R0745   # one act, named corpus:key
emendrix-service search index --embed-limit 500     # send at most 500 texts to the embedder
emendrix-service search index --rebuild             # empty the index and fill it afresh
```

The keyword half of a run (versions, trees, texts, anchors, pages, change documents) commits in
one transaction under the index's own advisory lock, so two runs never interleave and a reader
sees either the previous run or this one. Embedding follows, a transaction per batch of 64, so a
run that stops keeps every vector it was given and the next run sends only what is missing.
With no embedder, or one that fails, the keyword half is complete and the texts without a vector
are counted as `left`. The marker line counts `versions_added`, `trees_added`, `texts_added`,
`change_docs`, `embedded`, `left`, `failed`, `truncated`, `purged_queries` and `purged_usage`,
among others. It
needs `EMENDRIX_SERVICE_TEXT_STORE`, `_CHANGELOGS` and `_CATALOGUE`.

`--rebuild` empties every table but `queries`, `usage` and `runs`, the vectors included, so it re-embeds
everything. `load --rebuild` empties `search.change_docs` too, because a change document goes with
its change; the next index run builds them again.

## Guardrails

Search is for readers who already arrived and for assistants, and it must never cost the static
pages their place:

- **Every answer is `noindex`.** The process sets `X-Robots-Tag: noindex` on every response, and
  `noindex, follow` on the page, so a crawler follows a result to its canonical page.
- **No static page links a search address.** The only way a static page reaches one is a form a
  reader submits; no sitemap lists one; the page links no search address.
- **`robots.txt` does not disallow `/search`**, on purpose: a crawler reads `noindex` only by
  fetching the answer, while a disallowed address something else links can still be listed by its
  address alone.
- **Excerpts, never whole provisions**, on the page and in every search answer; text comes one
  provision per call from `text`.
- **Limits.** 60 requests a minute per client address, the page and the API together, then `429`
  with `Retry-After`. A JSON answer carries `Cache-Control: public, max-age=300`, because no answer
  depends on who asked; the page and every refusal `private, no-store`.

## The query log

Each answered `provisions` or `changes` search, and each query the page answers, appends one row
to `search.queries`: the day, the surface (`site` for the page, `mcp` when the request carries
`X-Emendrix-Surface: mcp`, else `api`), the kind, the number of results on the page served, or
0 when the answer is `nothing_matched`, and the query normalised (compatibility forms folded, case folded, whitespace collapsed, cut at 200
characters). Nothing else: no address, no account, no other header. A text lookup is not a query
and is not logged. A log that refuses a row is logged and passed over, so a search never fails
because of it. `search index` deletes rows older than **90 days**. The page's footer says this and
links the privacy notice, which an operator running the service fills in from
[`./privacy-notice.template.html`](./privacy-notice.template.html). The log exists to show which
questions readers ask, so that the static pages built next answer them. A search whose words
matched nothing has logged 0 since 2026-11-30, even when similarity results were shown, so the
queries the log lists as finding nothing are exactly those with no keyword hit; a row logged
before that day counts the page's results, and a reading over a window that starts earlier reads
rows of both meanings.

## MCP usage counts

The MCP server counts how it is used and keeps nothing else: per UTC day, each tool call under the
tool's name (a name the server does not offer is `other`) and how it ended, and each session a
client opened under the name the client gave in its `initialize` request, case-folded, cut to the
characters `a-z`, `0-9`, `.`, `_` and `-` and to 40 of them, else `other`. A call ends `answered`,
`empty` (it succeeded and its answer says something is unavailable, or every list or object in it
is empty), `error` (a JSON-RPC error or `isError`) or `limited` (refused by the server's rate
limit); a client row is always `answered`. A message the rate limit refuses that is not a tool
call (a client refused while connecting, pinging or listing tools) is counted as a `request` row,
kept as the day, the method name (`initialize`, `ping`, `tools.list`, `resources.list`,
`resources.read`, `prompts.list` or `prompts.get`, else `other`) and a count, always `limited`
(from migration `0005`); an answered one is not counted. **Never counted**: the address a request
came from, the arguments a tool was given, the words searched for, the acts or provisions asked
about, user agents, session identifiers, request ids, and any time finer than a day.

The server holds the counts in memory and posts them to the search process every minute by a
timer and once at a clean shutdown, at `POST /internal/v1/usage`, a body of `{"rows": [...]}`
of at most 500 rows, each with `day`, `surface` (`mcp`), `kind` (`tool`, `client` or
`request`), `name`, `outcome` and a `count` from 1 to 100,000; a `request` row whose outcome is not `limited` is refused. The process adds
each count to `search.usage` with an upsert and answers `204`; a body that is not such a batch
is a `422` with one sentence and the disclaimer, and a name is validated as sent, never
normalised again, so a client that sends a bad one is refused rather than merged.
A crash loses the counts held in memory, at most the last minute's; a clean shutdown posts them
first. **The route is internal.** nginx does not route it, and a request carrying the
configured client-address header (`CLIENT_IP_HEADER`, which only the public proxy sets) is refused with `403`; it is not
counted against the search window, because its one caller is the MCP server. The reader role
`emendrix_search_reader` may insert and update `search.usage`, and may not delete from it.

`search index` deletes counts older than **400 days**, in the same transaction as the query log's
90-day purge, and reports them as `purged_usage`. Like the query log, the counts are in `search`
and are not backed up.

`GET /usage/` on the search process shows them: a server-rendered page in the site's shell,
`noindex`, with no script, counting against the same 60-a-minute window as the search page. It
shows, per ISO week for the last 26 weeks, the answered tool calls, all tool calls, the share of
them that was empty and the share that was limited (each to one decimal place of a percentage),
the refused requests that were not tool calls and the number of distinct client names seen, and
per tool for the last 28 days the calls by outcome. A week with nothing counted says "no
requests". Every figure is a count as stored: it counts requests, not people, and a client that
sends no name is counted as `other`.

## Measuring it: the proxies

`emendrix-service search measure --out DIR [--on YYYY-MM-DD] [--sample N]` runs four proxies over
the index as it stands and writes `search-measure.json` and `search-measure.md` into `DIR`. It
needs `EMENDRIX_SERVICE_TEXT_STORE` and `_CHANGELOGS`. Every question and every expected answer
comes from labels the corpus already holds; none is written by hand. A set larger than the sample
(500 by default) keeps the items with the smallest sha256 of their key, so a rerun over the same
index asks the same questions, and every candidate that cannot be asked is counted under the
reason it was left out.

For P1 to P3 each question is asked of each half alone and of both fused, and each row reports
recall@1, recall@10 and MRR@10; the report adds the hybrid path's latency at p50 and p95. An
embedder that is configured and does not answer stops the measurement and writes nothing,
because a figure measured with no vectors must not be filed as this embedder's. With no embedder
configured the semantic rows say they were not measured and the hybrid row is the keyword half.

What each proxy means, as the report prints it:

| Proxy | Asks | Expects | What it does and does not mean |
|---|---|---|---|
| P1 heading | the unit's heading (three words or more, unique in its act) | that unit | Whether a provision's own body finds it when asked by its title; a proxy for asking in the provision's own vocabulary, not for a person's question. The semantic row is the honest one, because the body is embedded without its heading; the hybrid row is an upper bound, because its keyword half also matches the heading, which is the question. |
| P2 explanation | the change's first stored sentence, over every act | the unit the change touched | Whether the model's description of a change finds the provision it describes; the description was written from that provision, so this is easier than a stranger's question. |
| P3 twin | the first 1,000 characters of a unit's text, within the sister act | the unit the published twin map pairs it with | Whether a provision finds its textual twin in the sister act; twins share most words, so keyword recall is expected to be high. Textually similar is all a twin means. |
| P4 coordinate | an act's label with a unit's printed form | that unit, resolved | Whether the coordinate forms the site prints resolve; a check of the resolver, not of ranking. |

The P3 sentence's expectation was doubtful, and the measurement of 2026-11-29 answered it: the
keyword half requires every word of the question to appear in a document, and its recall@10 read
0.633 where the semantic half read 1.000, so the sentence the report prints overstates the
keyword half. P3's questions are also longer than the 200 characters a served query may have,
which its hybrid row notes. [`./limitations.md`](./limitations.md) §"Search" carries both.

### Measured on 2026-11-29

[`../reports/search/2026-11-29/search-measure.md`](../reports/search/2026-11-29/search-measure.md)
(and its `.json`) is the first reading on a real embedder: `embeddinggemma` at revision
`914f7f89142e33e77833254d9c9b90c3cef7303b`, in the hosted cluster, over an index of 86 acts, 593
versions, 14,476 provision documents and 3,705 stored changes, with no text lacking a vector. Each
figure means what the table above says and nothing more: the questions come from the corpus, not
from readers, and none was judged by hand.

| Proxy | n | Row | recall@1 | recall@10 | MRR@10 | Skipped |
|---|---|---|---|---|---|---|
| P1 heading | 500 | semantic | 0.780 | 0.994 | 0.868 | 353 shared headings, 1,814 under 3 words |
| | | keyword | 0.830 | 0.970 | 0.887 | |
| | | hybrid (upper bound) | 0.916 | 0.996 | 0.948 | |
| P2 explanation | 500 | semantic | 0.428 | 0.698 | 0.513 | 70 note-only changes, 20 units not current |
| | | keyword | 0.054 | 0.102 | 0.069 | |
| | | hybrid | 0.428 | 0.720 | 0.523 | |
| P3 twin | 458 | semantic | 1.000 | 1.000 | 1.000 | 178 identical twins, 40 numbering only |
| | | keyword | 0.517 | 0.633 | 0.547 | |
| | | hybrid | 0.943 | 1.000 | 0.965 | |
| P4 coordinate | 500 | resolved | | | 1.000 | none |

Latency over 1,458 hybrid questions, measured in the cluster on 2026-11-29: p50 79.1 ms, p95
234.3 ms, each including the embedder round trip.

What the reading says beyond each row: **the keyword half carries little on its own once a
question is a sentence** (P2 keyword recall@10 0.102), because it requires every word to appear,
so a reader who types a sentence is answered by the semantic half; a reader who types a few
words or a coordinate is answered by both. P2 is the proxy closest to a reader's question and
still easier than one, since each sentence was written from the provision it should find; 0.720
there is an upper bound on what a stranger's sentence would get, not an estimate of it.

**The quality bar.** The figures are measured on the real embedder and published, and the operator
reads them before the page opens and before the hosted MCP server offers the search tools. There
is no threshold in the code: opening the page is a decision a person makes on published figures.

## Running it yourself

Search runs wherever the account service does, from the same image, and adds three things:

- **The index.** `search index` reads the text store, so the store must be mounted, read-only,
  into the container that runs it and into no web-facing one. In
  [`../deploy/compose.yaml`](../deploy/compose.yaml) that is `account-job`, run from host cron
  hourly, after the poller:

  ```
  47 * * * * cd /srv/emendrix && docker compose --profile accounts run --rm account-job search index
  ```

  The first run over a whole store embeds every distinct text and takes far longer than an hourly
  run; run it once by hand, or in parts with `--embed-limit`.
- **The process.** The compose service `search` runs `search serve` under the profile
  `accounts`, mounts only the built site (for the shell the page fills), and is reached through
  nginx's `location ~ ^/search(?:/|$)`, which passes `GET` and `HEAD` and sets the client-address
  header. It may connect as the owner, or as a login role in the group role
  `emendrix_search_reader` that migration `0003` creates, which can read `content` and `search`
  and append to `search.queries` (and, from migration `0004`, add to `search.usage`), and nothing
  in `app` or `notify`: put that role's address in
  `EMENDRIX_SEARCH_DATABASE_URL`. Creating the login role is the deployment's step.
- **The embedder, optionally.** Without `EMENDRIX_SERVICE_EMBEDDER_URL` every answer is
  keyword-only and nothing is embedded. With it, `EMENDRIX_SERVICE_EMBEDDER_REVISION` is
  required, because the embedder's answer does not name the revision that made a vector.
  `EMBEDDER_API` picks one of two contracts:
  - `c1` (the default): `POST <base>/embed` with `{"inputs": [...], "prompt_name": "Document"` or
    `"SearchQuery", "normalize": true, "truncate": true}`, answered by one 768-float vector per
    input, in order, at most 64 inputs a request;
  - `openai`: `POST <base>/v1/embeddings` with `model` and `input`, answered by `data`; the client
    writes the prompts into the text itself (`title: none | text: ` before a document,
    `task: search result | query: ` before a query) and normalises each vector.

  `EMBEDDER_MODEL` (default `embeddinggemma`) and the revision name the vectors; after either
  changes, the semantic half sees only the texts embedded again since. `EMBEDDER_KEY`, when set, is
  sent as a bearer token. A 503, a refused connection or a timeout is retried, three times, after
  2, 4 and 8 seconds, each request allowed 60 seconds; anything else fails at once. A query is
  embedded under the same rule; [`./limitations.md`](./limitations.md) §"Search" says what that
  costs a reader.

The MCP server asks the search process at `EMENDRIX_MCP_SEARCH_URL` (in compose,
`http://search:8000`); unset, its search tools answer `unavailable`. The page stays closed until
`EMENDRIX_SERVICE_SEARCH_PAGE_OPEN=true` reaches the process, which the committed compose file does
not pass, so opening it there means adding that line to the `search` service's environment. The
site links the page only when built with `--search`.
The service's [README](../packages/emendrix-service/README.md) lists every setting.
