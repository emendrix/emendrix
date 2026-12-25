# The JSON API

Not legal advice: this output is machine-computed from published texts, carries no lawyer's review, and is engineering assistance only.

The record emendrix publishes, as files a program can fetch: what the API is, where each file
lives, what every date, signal and dispute reason means, how a correction shows, how often to
poll, what the API is not, how to watch one provision from CI, the search service beside it, and
the MCP server that hands the same record to a model. A model can start at `/llms.txt`, which names these files and the MCP
server in plain Markdown. The documents themselves are
described in [`./output-format.md`](./output-format.md); this page is about reading them over
HTTP. Every address below is the hosted instance's, `https://emendrix.eu/api/v1/`; a
self-hosted site serves the same layout under its own address.

## What it is

A static tree of JSON files and nothing else. There is no query endpoint, no account and no key:
every answer is a file, and the same files are in a clone of the changelogs repository
(`https://github.com/emendrix/changelogs`) at the same relative paths. A program can therefore be
written against either and moved between them by changing one base address. Searching the
provisions' text and the change records is a separate, live service under `/search/v1/`,
described in [§"Search"](#search); nothing in the static tree depends on it.

Reading starts at the root index, which names every act with at least one event and the path of
its act index. An act index lists every event of that act and, per provision, every change it
went through, without any text. A change's verbatim text, its explanation and its citations are
in the event's payload, which the act index names by `path`.

## Layout

| Path | What it is | Where it comes from |
|---|---|---|
| `/api/` | this page as part of the site, with the CI snippet at `#watch-in-ci` | the site build |
| `/api/v1/index.json` | the root index: one row per act | the record, served as committed |
| `/api/v1/<act_dir>/index.json` | one act's index: its events, and every change per provision | the record, served as committed |
| `/api/v1/<act_dir>/changes/<version>.json` | one event's payload, with the verbatim texts and the explanations | the record, served as committed |
| `/api/v1/<act_dir>/register.json` | for an act whose tables are read as entries, every entry of the newest version the record holds, cells verbatim | the record, as committed, where the deployment routes it |
| `/api/v1/catalogue.json` | what the record cannot know: watchlist labels, aliases, sectors, page and feed addresses, and what the poller is waiting for | the site build |
| `/api/v1/amending.json` | every amending act a committed change names, with its official number, title, watchlist label, EUR-Lex link, page and the watched acts it changed | the site build |
| `/api/v1/schema/<name>.schema.json` | the JSON Schema of each document: `index`, `act-index`, `entry`, `change`, `catalogue`, `amending`, `substance` | the site build |
| `/api/v1/substances.json` | every CAS and EC number an entry in the record prints, with its page and its file, and every Index No that lands on one | the site build |
| `/api/v1/substances/<scheme>-<value>.json` | one CAS or EC number's page as data: the entries that print it now and every recorded change to them | the site build |
| `/api/v1/twins/<pair>.json` | one committed twin map: which provisions of two watched acts are textually similar, with the differing passages | the record's `twins/<pair>.json`, copied unaltered by the site build |

`<act_dir>` is the act's corpus and key, `eu/32017R0745` for the Medical Devices Regulation, and
`<version>` is the version the event produced, `02017R0745-20260101` for one of its events. Every
`path` and `index` field in an index is relative to the root, so it resolves against
`https://emendrix.eu/api/v1/` and against a clone alike. The four files the record holds are the
committed bytes, unaltered, which is why an index's `sha256` of a payload can be checked against
the file a consumer downloads. The register is in every clone of the record; the hosted instance
answers it only once [`deploy/default.conf`](../deploy/default.conf) names it among the files its
`/api/v1/` location serves. Nothing else is served under `/api/v1/`: there is no file per
change, and a path not in this table is not part of the API. The search routes are not under
`/api/v1/` and are described in [§"Search"](#search).

The schemas are generated from the models that write the documents, and the ones for the record
are committed in this repository under [`./schema/`](./schema/) and served under
`/api/v1/schema/`, the register's (`register.schema.json`) and the twin map's
(`twins.schema.json`) among them. Each declares JSON Schema 2020-12 and carries its own file name as a relative `$id`, so the same bytes resolve correctly
wherever they are served. A schema describes a document as the current model writes it. A
payload committed earlier can lack a field added since with a default, which a schema treats as
optional, and one field the schemas mark as always present, the read-only `dispute_reason` (see
below); a validator run over an older payload's raw bytes refuses it on that field alone.

## The three dates

- **`detected_on`** is the date the watcher saw the consolidated version, which is the date of
  the run that wrote the event. It says when this record learnt of the change, not when the law
  moved, and a repair never changes it.
- **`in_force`** is the start of validity CELLAR publishes for the consolidated version. On an
  event it is the tuple of the dates the changes report, usually exactly one; on a change it is
  one date or null.
- **`applies_from`** is a date only when one is deterministically readable from a date change in
  the act's own application provision. Otherwise it is `unknown`, which is the common and honest
  answer, or `unchanged`, when the change does not move the date. It is never a deadline and it
  never says whether a provision applies to you. In a payload the two non-dates are objects with
  a `kind` (`{"kind": "unknown", ...}`); in an index row they are flattened to the strings.

`updated_on` on an event is the latest of `detected_on` and every repair's date, so it is the
field to sort by when the question is "what moved since I last looked".

## Disputed changes, signals and reasons

Three signals look at every transition: the structural diff of the two consolidated texts
(`structural_diff`), CELLAR's modification metadata (`corpus_metadata`) and the parse of the
amending act's instructions (`instruction_parse`). Each reports one status per change:

- `observed`: the signal names this unit, or names a division it sits in, such as a chapter; the
  signal's `detail` in the payload then reads `via` and the division's name;
- `absent`: the signal could speak about this window and names neither;
- `unavailable`: the signal could not speak about this window at all, for example no metadata was
  published for it or no instruction was parsed. It is not dissent and never makes a dispute.

A change is `disputed` when one signal observed it and another is absent, or when the signals
that observed it name kinds of change that share nothing. Every disputed change
carries a `dispute_reason` saying which signal disagreed and how, and every undisputed change
carries `null`. The codes are evaluated in this order and the first that applies wins:

| Code | When |
|---|---|
| `kind_mismatch` | no applicable signal is absent, and the kinds the observing signals name share nothing |
| `textless_both_others` | the structural diff is absent; the metadata and the instruction parse both observed the unit |
| `textless_metadata_only` | the structural diff is absent; the metadata observed it; the instruction parse is absent or unavailable |
| `textless_instruction_only` | the structural diff is absent; only the instruction parse observed it |
| `both_others_silent` | the structural diff observed it; the metadata and the instruction parse are both absent |
| `metadata_silent` | the metadata is absent; the instruction parse observed it or is unavailable |
| `instruction_silent` | the instruction parse is absent; the metadata observed it or is unavailable |

The three `textless_` codes are changes with no text on either side, since the structural diff is
the only signal that carries any. `textless_instruction_only` is not produced by a current run and
is kept so an older document read again still gets a code. A reason is a reading of stored
verdicts and says nothing about the law. The site's
[methodology page](https://emendrix.eu/methodology/) explains each signal and what the disputed
rate does and does not measure.

**`dispute_reason` is present on every row of an act index and on every change read through the
`change` schema, whether or not an older payload stored the key.** It is computed from the
change's own `signals` and was not written into payloads before 2026-10-08, so a reader of an
older payload's raw bytes finds no key; the index is built by reading every payload through the
model and always carries it. The disputed flag alone mixes very different situations, a change
with no text at all and a change the diff saw that the metadata did not annotate, so **filter on
the reason or on the signal triple, never on `disputed` alone**.

## What kind of edit it was

Two fields on every row of an act index, and on every change, say something about the edit
itself. Neither moves `disputed`, and neither says the edit has no effect:

- `same_letters`: both texts hold the same letters and digits, so only capitals, spacing,
  punctuation or symbols differ. A sign or a decimal point can still matter;
- `corrected_by`: the corrigenda that alone account for the new edits, as the consolidated text
  marks them, such as `32019R0876R(11)`. An empty list means none was found or the marks were not
  read, never that an amendment made the change.

A third field, `row_note`, is on every row of an act index and not on the change in the payload,
which holds the rows themselves in `table_entries`. It is a finished English text that names which
rows of a substance table are new, which read differently and which are gone, up to ten by name
and the rest counted. It is computed from the rows, written by no model, and moves no verdict. **It is `""` when there is no
such sentence, which is not evidence that no row moved**: the sentence is left out where naming the rows could mislead, and `table_entries` still lists them.
An index written before the field existed has no such key. It never says that nothing else changed,
and **neither the sentence nor its absence is evidence of that**. Repeat it whole, with its last
sentence, which says where it comes from. What it cannot see is in
[`./limitations.md`](./limitations.md) §"Substance tables".

## Units no change carries

An event row carries three lists, all canonical location strings and all empty when the event has
none:

- `metadata_only_units`: units the corpus metadata names that no change of the event carries;
- `instruction_only_units`: units only the instruction parse names;
- `group_only_units`: units a signal names only through a division they sit in, where the
  structural diff found no change. A division confirms a change in a unit it holds and never adds
  one. An act index written before this list existed has no such key.

They are published by name so that no signal's claim is silently dropped, and they are never
appended as changes: a unit with no text and one signal behind it is a claim to look at, not a
change to act on. All three are copied from the payload's `corroboration` report, never recomputed.

## The catalogue

`catalogue.json` is written by the site build, not by the record, and says what the record
cannot know: each watched act's labels, aliases and sector, and the address of every page and
feed the build wrote for it. Watched acts nothing has happened to are listed too, with no events
and no provisions. Since `catalogue_schema` `1.1` it also carries the poller's own record as it
stood when the site was built, when the deployment handed the build that record:

- `checked_through`, at the root: the end of the last window the poller read, as a date. Changes
  published up to that day were looked for. It is a cursor, not the moment the poller ran, and
  it is `null` when the build was handed no record or the poller has never closed a window.
- `waiting`, on each act: the consolidations announced for that act whose text cannot be read
  yet, oldest first. Each has a `version` (`null` when the announcement named none yet), a
  `state` (`consolidation_pending` while the text is not published, `english_unavailable` when
  no English text is offered) and a `first_seen` date. It is empty when nothing waits.

Together they tell a quiet act from one that is waiting: an act with no new event and an empty
`waiting` was read through `checked_through` and nothing was announced for it. `1.1` is additive:
a reader of `1.0` that ignores unknown keys reads it unchanged, and a `1.0` file has neither
field.

## Amending acts

`amending.json` is written by the site build, not by the record, and names the instruments the
record stores only as keys: a change's `amending_acts` holds `32026R1744`, and this file says it is
`Regulation (EU) 2026/1744`, labelled `Digital Omnibus on AI`. It carries `amending_schema` (`1.0`,
schema `amending.schema.json`), the disclaimer, a provenance sentence, and `acts`, one row per
amending act any committed change names, sorted by key. Each row has `key`, `number` (the
official number rendered from the key), `title` (the official title a committed document
recorded, verbatim), `label` (the watchlist's short name), `eurlex_url`, `url` (the instrument's
page on the site) and `amends` (`corpus/key` of every watched act a committed change attributes
to it, sorted). Every name is `''` where it is unknown, and an act with none is shown as its key.
An act named only by a corroboration claim, or only by an event of an act nobody watches, has no
page: its `url` is `''` and its `amends` is empty. The file carries names, numbers, titles of
instruments and addresses, never provision text, and `amends` lists only watched acts, so it says
nothing about what an instrument did outside them.

## Substances

`substances.json` and the files under `substances/` are written by the site build, like the
catalogue, from the registers and the payloads; they are not part of the record. Every CAS and
EC number that an entry of a register prints, or that either side of a recorded entry change
carries, has a row, a page and a file, so an entry that was removed keeps its history. Only
those two schemes are addressed. An Index No is a row key, and it gets a row of its own in the
list pointing at the page and the file of the first CAS number, else EC number, its entry
carries, the same page the site's search lands on; an Index No whose entry carries neither has
no row.

Each list row has `scheme`, `value`, `page`, `file` and `canonical`. `canonical` is the row's own
page except for an EC number whose entries and changes are exactly those of one CAS number its
rows also print: that EC page repeats the CAS page, and `canonical` names the CAS page. Every
address is absolute when the site was built with a site URL and root-relative otherwise.

A number's file (`substance_schema` `1.0`, schema `substance.schema.json`) carries `entries`, one
per register entry that prints it, in the acts' order and then the act's own: the act, the
version the register was read from, the table's `key_label` and `header` rows, the entry with
its rows verbatim, the act page, the provision page where a recorded change touched the unit,
and `last_changed`, the permalink of the newest recorded change to that entry or `null`. Its
`history` lists every recorded change to an entry printing the number, newest first: the act,
the version, `dated` with `in_force` saying which clock dated it, the `kind`, `typography_only`,
the entry `before` and `after`, `amending_acts` (the acts the change names, which can be fewer
than the consolidation lists), `event` (the change block's permalink on its version page) and
`file` (the payload it was read from).

These files say where a number **appears**, never what the law makes of a substance. A number
the list does not hold is printed by no entry in the acts the record holds, which says nothing
about the law: many entries name a group of substances and print no number at all.

## Twins

`twins/<pair>.json` is a twin map, one per pair of acts the deployment compares, named by both
acts' corpus and key with the lower key first: `twins/eu-32017R0745--eu-32017R0746.json` for the
MDR and the IVDR. It is committed in the record at `twins/<pair>.json` and the site build copies
those bytes unaltered, so the file under `/api/v1/` and the one in a clone are the same document
at the same relative path. Its schema is `twins.schema.json` (`twins_schema` `1.0`), committed
under [`./schema/`](./schema/) and served under `/api/v1/schema/`, as the register's is; the fields are described in [`./output-format.md`](./output-format.md). The
catalogue does not list the file; this page does.

**A pair** is two units, an article with an article or an annex with an annex, each the other's
best match by word ratio over their comparison texts and at or above the map's `method.floor`,
read off the corpus on `method.verified_on`. It carries the ratio, whether the texts are
identical, whether they differ in numbering alone (`numbering_only`: their own numbers and the
numbers of the provisions they refer to), the descendants aligned below it the same way, and the
passages where the two differ.
The map is computed on each act's newest stored version, named in `a.version` and `b.version`,
which need not be the versions any one event names.

**The passages are capped**, because the map is published and the full texts are the acts'
publishers' to serve: each is one differing span with up to 6 words of context either side, each
side cut at 400 characters and marked `[…]`, at most 12 to a pair with `passages_omitted`
counting the rest. A pair whose kept passages would exceed 30% of either text carries none and
`passages_withheld: true`; a reader goes to EUR-Lex for both. Over MDR and IVDR 20250110 the map
holds 85 pairs, 1 identical, 19 numbering-only and 32 withheld.

Twin means **textually similar** by this measure, and nothing more: a pair says nothing about
what either provision requires, or whether one should change because the other did. The file
carries the disclaimer, like every other.

## Corrections

The record is corrected forward and its history is never rewritten. What a consumer sees, and the
rule for caching rows, is stated once in [`./output-format.md`](./output-format.md) §"The index".
In short: a repaired event gets a new `sha256`, a later `updated_on` and one more `repairs` row,
whose `kind` is free text (for example `corroboration`, `signals` or `evidence`); a change a
repair withdraws disappears from `provisions`, and the git history of the changelogs repository
is the record of what was there. A consumer that caches rows keys them on
`(act, version, location, occurrence)` and re-reads an event whenever its `sha256` moves.

## Versioning

`v1` stays frozen as long as the index and the payloads stay compatible, by the rule the payloads
already follow: a field added with a default is not a bump; a field removed, renamed or re-meant
is. A breaking change ships beside `v1`, not over it, and `v1` keeps being written for an
announced period stated here with its end date.

Every file carries its own version, so a reader can refuse what it does not know. Both index
levels carry `index_schema`, `1.0` today, and the catalogue carries `catalogue_schema`, `1.1`
since 2026-10-09, when the two poller fields above were added beside every `1.0` field. Each payload carries `schema_version`, and each event
row repeats it: the hosted record holds payloads at `1.0` and at `1.2`, and a reader meets both.
What each version means is in [`./output-format.md`](./output-format.md) §"The JSON".

## Caching and polling

Every file is served with a ten-minute lifetime, at the origin and at the edge. Poll the root
index at most every ten minutes; the record moves at most about once an hour. Decide what to
re-fetch from the hashes rather than by downloading everything:

- an act's `index_sha256` in the root index moves exactly when its act index's bytes move;
- an event's `sha256` in the act index moves exactly when its payload's bytes move.

A payload's bytes do not change unless the event is repaired, so a consumer holding one whose
`sha256` still matches has nothing to fetch.

## CORS, keys and limits

Any origin may `GET` any file. There are no credentials, no keys and no cookies, and there is no
rate promise: a client that polls more often than above gets the same bytes and gains
nothing.

The two live surfaces each keep a budget, in memory and per client address: the MCP server answers up to 120 requests a minute over a sliding window, after which a
request is answered HTTP `429` with `Retry-After` and a JSON-RPC error carrying `retry_after`
(see [§"MCP server"](#mcp-server)), and the search service 60 a minute (see
[§"Search"](#search)).

## Licence

On the hosted instance the licence is the changelogs repository's: its `LICENSE` puts the
computed data under CC BY 4.0, and the legislative text it quotes is reused under the EU reuse
decision its `LICENCE-NOTICE.md` states. A self-hosted installation publishes its own record and
sets its own licence.

## What it is not

It is not legal advice and not a legal database: the record covers only the acts its watchlist
names. It is not a search service or a source of law: the authoritative text is the one EUR-Lex
publishes, and every citation in a payload links there. The search service described below
finds provisions and changes; it does not say what a provision means or whether it applies. It decides nothing about whether a change
applies to you. It sends nothing either: the optional email service built on this API, which
alerts a reader when a watched provision changes, is described in [`accounts.md`](./accounts.md)
and reads the same files any consumer reads.

## Serving it yourself

The reference deployment in [`../deploy/`](../deploy/) serves the API from two places and copies
neither. `emendrix site build` writes `/api/`, `catalogue.json`, `amending.json`,
`substances.json`, the files under `substances/` and the schemas into the site tree.
The root index, the act indexes and the payloads are served by nginx straight from the changelogs
volume, mounted read-only into the web container, through one `location` in
[`../deploy/default.conf`](../deploy/default.conf) whose pattern admits those three kinds of file
and nothing else in the repository: no `.git`, no `CHANGELOG.md`, no directory listing. The hourly
site build therefore rewrites nothing of the record, and a payload is served as soon as the poller
has committed it. A site served without that location still has its catalogue and schemas and
answers the record's paths with a 404, never with a stale copy, because the build writes none of
the record into the site.

Both API locations set `Access-Control-Allow-Origin: *` and `X-Content-Type-Options: nosniff`.
An `add_header` in an nginx `location` replaces every header inherited from the `server` and
`http` blocks rather than adding to them, so a deployment that sets security or caching headers at
those levels must repeat them inside both locations, or the API answers without them. A plain
`GET` is a CORS simple request, so there is no preflight to handle. The file is the pinned image's
own `default.conf` with those locations added; when the image digest moves, read the new image's
file and carry the additions onto it.

## Examples

`curl` and `jq` are all three need.

Every act, with its newest version, its counts and its title:

```bash
curl -fsSL https://emendrix.eu/api/v1/index.json \
  | jq -r '.acts[] | [.key, .newest_version, .changes, .disputed, .title] | @tsv'
```

The newest change to Annex I of the Medical Devices Regulation:

```bash
curl -fsSL https://emendrix.eu/api/v1/eu/32017R0745/index.json \
  | jq '.provisions["AN I"][0]'
```

Every disputed change of one act, grouped by its reason:

```bash
curl -fsSL https://emendrix.eu/api/v1/eu/32017R0745/index.json \
  | jq '[.provisions | to_entries[] | .key as $loc | .value[] | select(.disputed)
         | {location: $loc, version, dispute_reason, signals}]
        | group_by(.dispute_reason)
        | map({dispute_reason: .[0].dispute_reason, count: length, changes: .})'
```

## Watch a provision from CI

A GitHub Actions workflow that opens an issue when a provision you pin has a newer change. It is
an example to adapt rather than a maintained action: set `PIN` to the act and the canonical
location, and `SEEN` to the version you have already reviewed. It needs no secret beyond the job's
own token, it dedupes by issue title so `SEEN` is only the starting point, and it uses `jq` and
`gh`, which GitHub-hosted runners have preinstalled.

```yaml
# .github/workflows/regulations.yml: opens an issue when a provision you pin changes.
on:
  schedule: [{ cron: "17 6 * * 1" }]
  workflow_dispatch: {}
permissions: { issues: write }
jobs:
  check:
    runs-on: ubuntu-latest
    env:
      PIN: "32017R0745 AN I"
      SEEN: "02017R0745-20260101"
      GH_TOKEN: ${{ github.token }}
      GH_REPO: ${{ github.repository }}
    steps:
      - run: |
          act=${PIN%% *}; loc=${PIN#* }
          slug=$(printf '%s' "$loc" | tr 'A-Z ' 'a-z-' | tr -d '()')
          curl -fsSL -A "emendrix-snippet/1" "https://emendrix.eu/api/v1/eu/$act/index.json" -o idx.json
          new=$(jq -r --arg l "$loc" '.provisions[$l][0].version // empty' idx.json)
          if [ -z "$new" ] || [ "$new" = "$SEEN" ]; then exit 0; fi
          title="$act $loc changed: $new"
          gh issue list --state all --search "\"$title\" in:title" --json title -q '.[].title' \
            | grep -qxF "$title" && exit 0
          row=$(jq -c --arg l "$loc" '.provisions[$l][0]' idx.json)
          gh issue create --title "$title" --body "$(printf '%s\n\n%s\n\n%s' \
            "Newest index row: $row" \
            "History, verbatim text and citations: https://emendrix.eu/acts/$act/$slug/" \
            "Not legal advice: computed by emendrix from published texts, with no lawyer's review.")"
```

The `-A "emendrix-snippet/1"` user agent is there so the snippet's use can be counted from the
server's own request lines, without cookies or any tracking; change it if you would rather not be
counted.

## Search

A live service beside the static tree, under `/search/v1/`, for finding a provision or a change
by its words or its meaning. It answers JSON to a `GET` and nothing else, and it is a finder: a
result is a coordinate, an excerpt, why it matched and links to the page that tells its history
and to EUR-Lex, never a judgement. Ranking says how relevant a result is to the query, never
whether, which or how anything changed.

| Route | Parameters | Answers |
|---|---|---|
| `/search/v1/provisions` | `q` (1 to 200 characters, required), `act`, `in_force_on` (`YYYY-MM-DD`), `sector` (at most 64 characters), `limit` (1 to 25, default 10), `cursor` | one page of provisions, best first, from the version in force on `in_force_on`, else the current one |
| `/search/v1/changes` | `q` (required), `act`, `since` (`YYYY-MM-DD`, in force on or after), `sector`, `limit`, `cursor`, `order` (`best`, the default, or `newest`) | one page of recorded changes, best first, or newest in force first with `order=newest` |
| `/search/v1/text` | `act` and `location` (required), `version`, `at` (`YYYY-MM-DD`), `offset`, `max_chars` (1 to 50,000, default 8,000) | one provision's verbatim text, one page of it |

**A search answer** carries `query` (as searched: whitespace collapsed), `kind` (`provisions` or
`changes`), `mode` (`hybrid`, or `keyword-only` when the embedding service did not answer, with a
sentence in `notes` saying so), `resolved` (the act, provision or CAS or EC number the query named
outright, answered first, else `null`; a provision reference deeper than its paragraph,
`MDR 10(9)(a)`, is answered at `Art. 10(9)` with one sentence in `notes` naming what was not
read), `results`, `next_cursor` (pass it as `cursor` for the next page; `null` at the end),
`notes`, the disclaimer and `matches`: how many results the search kept
for the query, every page together, bounded by the 50 documents each ranking half returns, so it is
the best N and never a total of everything that mentions the words, and `nothing_matched`: true
when the query's words matched no document and it named nothing outright, so every result listed
is a similarity match, nearest by meaning, that may be unrelated to the query. It is decided
deterministically, by the keyword half finding no document and the query naming nothing, never
by a distance threshold. `order=newest` on `/search/v1/changes` lists what the query named
first, as `best` does, then the rest of the same kept results by in-force date, newest first and
the undated last; it reorders that pool rather than searching by date, so `matches` counts the
same results under either order. For every change since a date, use `changes_since` or the feeds.
Any other `order` is refused with a `422`. `sector` keeps only the acts
whose watchlist domain (the `domain` the catalogue and `list_acts` with `detail` give) is exactly that string; one
no act carries finds nothing and is not refused. A provision result carries the act, its `location`
and `unit`, a `label` written the way the site's pages write that location (`Art. 6(1)`,
`Annex IV`), the heading, an `excerpt` of at most 300 characters marked `[…]` where
cut, `match` (`exact`, `keyword`, `similar` or `keyword+similar`), the version read and its date,
`page_url` (the provision's page, else the act's), `authority_url` (EUR-Lex), how many recorded
`changes` the unit has and the newest, `text_args`, the exact arguments that fetch its text, `marks`
(where the query's words sit in the excerpt: sorted, disjoint, half-open `[start, end)` pairs of
offsets counted in Unicode code points, so a reader in a language that counts UTF-16 units converts
them; empty for an `exact` result or when no query word appears in the excerpt), `disputed` (whether any stored change to
the unit is marked disputed, as stored) and `change_dates` (the dates of the stored versions a
recorded change to the unit produced, oldest first and distinct; a version with no recorded date
is left out, so it may hold fewer dates than `changes` counts). A change result carries the act,
location, version, `in_force`, `disputed` as stored, an `excerpt` of the changed provision's own words (its first
changed sub-provision, else the unit's first body sentence; its words before, for a deletion;
never the explanation, which a model wrote), `match`, the event's page,
`text_args`, the unit's `heading` and the record's `change_type` (`INSERTED`, `MODIFIED`, `DELETED`,
`RENUMBERED` or `DEFERRED`) as stored, `marks` as a provision's, `unit`, the
top-level unit (article or annex) the change belongs to, `redline`, `redline_marks` and
`heading_marks`. `redline` is a list of `{kind, text}` parts (`kind` is `same`, `deleted` or
`inserted`) whose joined text is the first difference between the change's two versions of its
first changed paragraph, at most 300 characters with `[…]` where cut; it is empty unless the
change is `MODIFIED` and a difference could be cut. The search service computes it over words
at query time, so it is an excerpt that may segment the change differently from the change's
page, which carries the record's full redline, and it carries no count. `redline_marks` are the
query's words as offsets into the parts' joined text and `heading_marks` the query's words in
`heading`, both counted as `marks` are and both empty for a change the query named.
A `similar` match rests on related wording alone and carries `similarity_note` saying so: it is
not a statement that the provision is about the query.

**A text answer** is one provision per call and never more: the version asked for, else the one
in force on `at`, else the current one, with `heading`, a `page` (`text`, `offset`,
`returned_chars`, `total_chars`, `next_offset`) cut at `max_chars` behind the same visible
markers as the MCP server's `get_change`, `parts` (the locations directly below, so a large annex
is read a part per call), `pending` (an amendment announced and not yet consolidated), the
EUR-Lex and page links, the sentence that only the Official Journal is authentic, and
`unavailable` with the reasons when there is no text. There is no bulk text endpoint.

**A deleted provision** has no text at the version that deleted it or after. When the stored
version lists its article or annex as deleted, `page` is `null`, `unavailable` carries one sentence
and `deleted` its parts:

```json
{
  "location": "AR 4",
  "version": "v3",
  "page": null,
  "unavailable": [
    "AR 4 was deleted by act-9 and is not in version v3; its last text is in version v2"
  ],
  "deleted": {
    "location": "AR 4",
    "deleted_by": "act-9",
    "absent_from": "v3",
    "last_version": "v2"
  }
}
```

(Other fields left out.) `deleted.location` is the whole article or annex, also when a point below
it was asked for. `deleted_by` is `null` when the source names no act that can be read, and
`last_version` is `null` when no earlier dated version holding it is stored; otherwise pass it as
`version` to read the last text. `deleted` is `null` in every other answer, and that is not a
statement that nothing was deleted: a version stored before the lists existed does not say.

Every response carries `X-Robots-Tag: noindex`, and a JSON answer `Cache-Control: public,
max-age=300`. Each client address may make 60 requests a minute; past that the answer is `429`
with `Retry-After`. A parameter that cannot be read is `422`. Either refusal is
`{"error": "<one sentence>", "disclaimer": "..."}`. Each answered search, not a text lookup, is
logged anonymously, with the query normalised and cut at 200 characters, the day, the surface
(the site, the API or the MCP server) and the count of results: no address, no account and no
other header. The log is deleted after 90 days.

```bash
curl -s 'https://emendrix.eu/search/v1/provisions?q=deepfake%20labelling&limit=3' | jq '.results[] | {act, label, match, page_url}'
curl -s 'https://emendrix.eu/search/v1/text?act=eu/32024R1689&location=AR%2050&max_chars=2000' | jq -r '.page.text'
```

## MCP server

The same record, for a model: a read-only [Model Context Protocol](https://modelcontextprotocol.io)
server at `https://emendrix.eu/mcp`. It answers MCP over streamable HTTP, stateless, with one
JSON response per request: no session, no stream held open, no `initialize` it needs first. There
is no key and no account. Each client address may send up to 120 requests a minute (see
"Budget and counting" below). Its
source is the workspace member [`../packages/emendrix-mcp/`](../packages/emendrix-mcp/). It reads
the record through [`../packages/emendrix-record/`](../packages/emendrix-record/), the same reader
any Python consumer can use: the models of the files above and a reader that reads them fresh on
every call.

In Claude Code:

```bash
claude mcp add --transport http emendrix https://emendrix.eu/mcp
```

A client configured by a JSON file takes the same address, in the shape most of them read:

```json
{
  "mcpServers": {
    "emendrix": {
      "type": "http",
      "url": "https://emendrix.eu/mcp"
    }
  }
}
```

A connector form that asks only for a URL, with no key and no header, needs nothing else: give it
`https://emendrix.eu/mcp`.

A client that configures itself can read the server card at `https://emendrix.eu/mcp/server-card`
(`application/mcp-server-card+json`), which names the endpoint, the version and the transport and
no tools; the API catalog at `https://emendrix.eu/.well-known/api-catalog` (RFC 9727) names the
endpoint and the JSON API, and `/.well-known/ai-catalog.json` lists the card. A `GET` on the
endpoint itself answers `405` with a body pointing at the card and `/llms.txt`. Every place the
server is described to a program, and what must change with a tool, is in
[`./mcp-discovery.md`](./mcp-discovery.md).

Sixteen tools, every one read-only. Each carries a short human `title` and the hints
`readOnlyHint: true`, `destructiveHint: false`, `idempotentHint: true` and
`openWorldHint: false`; its description, its parameters and its result schema state what it takes
and returns, and none tells the calling model what to do. What every answer's fields mean (the
watch window, `disputed`, `applies_from: unknown`, a row's `certainty`, what `dates_added` and
`dates_removed` are, the units only one signal names, the `events` and `amending` maps, paging,
freshness), how a caller relays them (each act's `url` when listing acts, a row's
`certainty_say`, its `row_note` whole, a read citation's `sentence`, a search result's `text_args`
handed to `provision_text`, a `watermark` passed back as `since_watermark`), the request budget and the
disclaimer are said once, in the server's `instructions`, which a client reads on `initialize`.
The published input and result schemas carry no `title` keywords; arguments and results are
validated against the server's own models, so the schemas say the same with fewer bytes:

| Tool | Answers |
|---|---|
| `list_acts` | every watched act, one short row each: label, page `url`, whether a change is recorded yet and, if not, why (`unrecorded_reason`), newest version, `updated_on` and counts; beside them `checked_through`, `waiting` and `freshness`; `detail` adds the sector, title, aliases, feed, newest in-force date, why a page address is missing and the stored index row |
| `find_provisions` | the touched provisions of one act whose location or stored heading contains a string |
| `changes_since` | recorded changes on or after a date, by `version_date` (the default with a date), `updated_on`, `detected_on` or `in_force`, or newer than a `since_watermark` an earlier answer returned, paged, with `checked_through`, `waiting`, `freshness` and a `watermark` for the next call |
| `provision_history` | every recorded change to one provision, newest first; with none, whether the provision is in the newest stored version or was deleted (`state`), and the units numbered like it (`related`) |
| `get_change` | one change in full: the verbatim texts, paged behind a visible marker, its citations, signals and dates; a sub-provision is read as its top-level unit |
| `get_event` | one event of one act: its counts, repairs, stored corroboration and its rows, paged (15 by default, at most 500), with the corroboration on the first page only |
| `list_disputed` | disputed changes grouped by `dispute_reason`, with the sentence the site prints for each, paged |
| `find_substance` | where a CAS or EC number, with or without hyphens, appears: the entries that print it in the newest version of each act the record holds, and every recorded change to them, with the amending acts each change names |
| `search_provisions` | the search service's answer for provisions (see [§"Search"](#search)): coordinates, excerpts, why each matched, and links, never the text itself |
| `search_changes` | the search service's answer for recorded changes, with `disputed` as stored |
| `provision_text` | one provision's verbatim text, one provision per call, paged behind the same marker as `get_change` |
| `provision_twins` | the unit of a sister act that the published twin map pairs with one provision as textually similar, with the ratio, the method and its floor, and the differing passages already published |
| `changes_to` | up to 500 provisions or acts at once, given as written or as `{act, location}`, each answered with one `status` and its newest matching rows, paged by item, with a `watermark` for the next call |
| `resolve_citation` | up to 50 citations as written, read by a fixed grammar into the act key and location the other tools take, with what was left unread, whether the provision exists and the tool and arguments that take the key |
| `amending_act` | every stored change attributed to one amending act, named by its key, number or label, grouped by the watched act it amended, as a summary or as rows, paged |
| `text_dates` | the dates the amended texts name, added to or removed from a provision's text, and the application dates read from an act's own provision, by date range and act, paged |

`find_substance` reads a typed value by the same check-digit rules the pipeline recognises numbers
by: a CAS number, an EC number (a remainder of 10 is written `1`) or a CLP Index No, and without
hyphens 5 to 10 digits as a CAS number and exactly 7 also as an EC number, every reading whose
check passes answered. A value that passes none is answered with the reason (its shape, or which
check digit failed and what the digits give), never a guess. An Index No is answered with the CAS
or EC number whose page its entry lands on, as `api/v1/substances.json` states it, or with the
reason it lands on none. Each answer comes from the number's
`api/v1/substances/<scheme>-<value>.json`, read beside the catalogue, with that file's path and
`sha256`, and each recorded change names its payload in the changelogs repository and the hash
the act index states for it. A number no entry prints is answered with one sentence: "No entry in
the record prints this number. Many entries name a group of substances and print no number, so
absence here is not absence from the law." It says where a number appears and decides nothing
about legal status. One call, as an MCP client sends it:

```json
{"jsonrpc": "2.0", "id": 1, "method": "tools/call",
 "params": {"name": "find_substance", "arguments": {"identifier": "50-00-0"}}}
```

Four resources, each the JSON of the tool result that answers the same question:
`emendrix://acts` (`list_acts` with `detail` on), `emendrix://acts/{act}`,
`emendrix://changes/{act}/{version}/{location}` and `emendrix://methodology`.

**Prompts.** Three prompts are listed by `prompts/list`, and clients that show prompts offer
them as slash commands. `prompts/get` returns one user message, a short numbered script with the
arguments filled in, naming the tools to call in order and how to relay what they return; the
server makes no model call, and the client's model does the calling and the phrasing.
`what_changed` takes `citation` (required) and `since` (an optional date) and calls
`resolve_citation`, `provision_history`, then `get_change` for each row. `dependency_check` takes
`items` (required, one provision or act per line) and `since` (a required date), calls
`changes_to` once and keeps the `watermark`. `omnibus_overview` takes `amending_act` (required:
its key, number or label) and calls `amending_act`, grouped by amended act, with every disputed
row. Each script tells the model to relay stored facts with their page URLs, to repeat a row's
`certainty_say` when it is not `agreed`, to say `no_change_recorded` as no recorded change in the
record's window, and never to say what a change means for anyone; each ends with the disclaimer
and "Say the provenance you relied on." An unknown prompt, a missing argument, a value a prompt
cannot take or a `since` that is not a date as YYYY-MM-DD (an empty one is read as none by
`what_changed` only) is answered with a JSON-RPC invalid-params error (`-32602`) whose message
names what was wrong: the prompts there are, the arguments missing, or the argument that is not
a date, with the prompt's arguments, which `data` also lists.

**The Claude Code plugin.** The repository is also a Claude Code plugin marketplace:
`/plugin marketplace add emendrix/emendrix`, then `/plugin install emendrix@emendrix`, adds this
server and one skill, `emendrix-regulatory-changes`, which gives the same call order for clients
without prompts, how to relay certainty and dates, and how to cite the record. It lives in
[`../plugins/emendrix/`](../plugins/emendrix/README.md).

The first three search tools ask the search service and hand its answer over as it came. On a
server not configured with one, or when it does not answer, each returns `unavailable` with the
reason and the disclaimer, never an error. `provision_twins` reads the twin maps of the
changelogs repository (see [§"Twins"](#twins)) and nothing else: a twin is textually similar by
the map's word ratio, not equivalent, and the answer says so.

`changes_to` answers each item with one `status`: `changed` (a row of the item's act matches it
and is newer than `since` or the watermark; the newest five such rows are listed,
`rows_omitted` counts the older ones, and the `sentence` ends with the newest listed version and
the date its id carries), `pending` (no such row, and the act has a consolidation
announced and not yet readable, which may or may not touch the item), `no_change_recorded` (no
such row and nothing waiting, with `exists` saying whether the provision is in the newest stored
version: `yes`, `no` with `candidates`, `no` with none when the `sentence` says it was deleted, or
`unchecked`, which is what every check past the first 100 of a call reads), `not_watched`
(the act is not one the record or catalogue names) or `unread`
(the item could not be read as an act and provision, with the reason). `no_change_recorded` says
the record holds no change inside its window, not that the law did not change. It pages over
items, 100 by default and at most 500, and every answer carries `watermark`: pass it back
unchanged as `since_watermark`, to `changes_to` or to `changes_since`, to see only what is newer.
It is the same on every page; a value this server did not give is answered in `unavailable`, never
as an error. Give exactly one of `since` and `since_watermark`; a watermark compares `updated_on`
only, so a repaired event is reported again, and with a watermark any `basis` but `updated_on` is
refused.

**Which date "since" compares.** `changes_since` and `changes_to` take the same `basis`. Omitted,
a `since` date is compared with `version_date`: the consolidation date a version id ends in
(`02024R1689-20260727` is 2026-07-27), else, for a version id without one, the row's `in_force`,
else its event's `updated_on`, so no row drops out for want of a date. That date is when the
consolidated text was dated, not when a provision applies. `updated_on` (when the record stored the
event or last repaired it) is what a watermark compares, and it is the basis to ask for when the
question is what the record learned since a date: a version of 2017 stored by a backfill in 2026
is a change since 2026 by `updated_on` and not by `version_date`. `detected_on` is when the run saw
the event, and `in_force` leaves out rows without an in-force date. Every answer says in `basis`
which one it compared. Up to `0.5.0` an omitted `basis` meant `updated_on`, so an answer to the same
call before and after `0.6.0` is not comparable.

`resolve_citation` gives each text one `status`: `exact` (an act and the whole provision were
read), `prefix` (an act and a provision were read, with trailing groups left in `unread` and the
reason), `act_only` (an act and nothing else), `location_only` (a provision and no act),
`unknown_act` (an act name the record does not hold, with the nearest names) or
`not_a_reference` (no provision reads). It never guesses a point below a paragraph: `candidates`
lists the coordinates the record's change rows name under the read location that end with the
unread groups, and `candidates_note` says that they are those and not every node of the text.
`exists` is asked of the search service; a deleted provision reads `no`, and the `sentence` says it
was deleted. Without a service, or with `check_exists` off, it reads `unchecked`.

`amending_act` reads one instrument by its key (`32026R1744`), number
(`Regulation (EU) 2026/1744`), label or title, the last three from the site's
`api/v1/amending.json`. Every answer carries `named_by`: a change is listed because a source
attributed it to this act, and the amending act's own text is the complete list, which may amend
acts or provisions the record does not watch. Consolidations announced and not yet readable name
no amending act, so none are listed. `view` `summary` gives the groups alone; `rows` (the default)
pages the rows, 100 by default and at most 500.

`text_dates` lists, by date range, act and `kind`, the changes whose `applies_from` was read from
the act's own application provision, and each date a provision's text names after a change and did
not before (`added_to_text`), or named before and does not after (`removed_from_text`), as the
source's date markup reads it. Every answer carries `meaning`, which says that a named date is
not, by itself, a date anything applies from, and that an added and a removed date on one
provision are listed side by side, never as one replacing the other. It pages, 100 by default and
at most 1000.

**Rows, events and pages.** A result that lists change rows (`find_provisions`,
`changes_since`, `provision_history`, `get_event`, `list_disputed`, `changes_to`,
`amending_act`, `text_dates`) states each event once, in
an `events` map keyed `corpus/key@to_version`, and each row names its event by that key rather
than repeating the event's versions, dates, payload path, `sha256` and page. Within an event,
rows are in document order: articles before annexes, `AR 2` before `AR 10` before `AR 10a`,
annexes by their Roman numerals; `find_provisions` lists provisions in the same order.
`changes_since` (50 rows by default, at most 500), `get_event` (15, at most 500) and
`list_disputed` (200, at most 2000) take `limit` and `cursor` and answer `next_cursor`, an opaque
value to pass back unchanged as `cursor` for the next page, null on the last, and `omitted`, the
rows after this page. Pages are cut from the sorted rows, so they are stable for as long as the
record is; a cursor this server did not give is answered in `unavailable`, never as an error.
One row of `changes_since` over the record package's toy test fixture, with its stored row
abridged:

```json
{"rows": [{"certainty": "agreed", "certainty_say": null,
           "in_force_note": "no in-force date is stored for this change",
           "corpus": "toy", "key": "house-rules", "location": "AR 2",
           "row": {"version": "v3", "change_type": "MODIFIED", "disputed": false, "occurrence": 1},
           "reason_sentence": null, "event": "toy/house-rules@v3",
           "provision_url": "https://example.org/acts/house-rules/ar-2/",
           "provision_url_unavailable": null}],
 "events": {"toy/house-rules@v3": {
   "to_version": "v3", "from_version": "v1", "detected_on": "2026-08-09",
   "updated_on": "2026-08-10", "path": "toy/house-rules/changes/v3.json",
   "sha256": "4d061c9bada0cea4d3981b2900ff1e8b9ab5cea33d914bdf0de8bef9ff2ddb1e",
   "url": "https://example.org/acts/house-rules/v3/", "url_unavailable": null}},
 "amending": {},
 "next_cursor": "bzox", "omitted": 4}
```

**Certainty, and what to repeat.** Every row opens with three fields, placed first so that the
sentence a summary must keep comes before the facts it qualifies. `certainty` is a label over
the three signals' stored statuses, never a probability and never a score: it is read off the
stored row by the first rule that holds, and it never overrides what was stored, so a row stored
undisputed is never called disputed by it.

| Stored on the row | `certainty` | `certainty_say` |
|---|---|---|
| no text on either side (`text: none`) and a `dispute_reason` starting `textless_` | `textless` | "A source names a change here but no text was compared; do not describe what changed." |
| `disputed: true` | `disputed` | "The sources disagree about this change; report it as disputed, with its reason." |
| exactly one signal `observed` and none `absent` | `single_source` | "Only one source could read this change; no other source confirms or contradicts it." |
| anything else | `agreed` | null |

`certainty_say` is the sentence to repeat wherever the row is relayed. `in_force_note` says "no
in-force date is stored for this change" when the stored `in_force` is null, and is null when a
date is given; `in_force` itself stays null, and is never filled from the event. The
`dates_added` and `dates_removed` a row stores are dates the provision's text names after or
before the change only; they are not, by themselves, dates it applies from.

**Amending acts, named once.** A row stores each amending act as its key (`32026R1744`). Every
result that lists rows, and `get_change`, carries an `amending` map built from exactly the rows
it returns (for `get_change`, the change's own amending acts): each key once, in the order the
rows first name it, with `number`, `label`, `title`, `url` (its page on the site) and
`eurlex_url`, read from the site build's `api/v1/amending.json` and null wherever that file has
no value. A key the file does not list is answered with its key and nothing else. When the file
cannot be read, every key is answered with its key alone and `unavailable` says once why; a
result whose rows name no amending act has an empty map and says nothing about the file.

**Names and provisions.** Every tool that takes an act (`act`, or `acts` for `changes_since`)
reads it by its key, `corpus/key`, its label, long name or alias as `list_acts` gives them, or the
title the record states, with case and runs of whitespace ignored, and only exactly: `house`
names no act, and a name two acts share is answered in `unavailable` with both, never one of
them. An act no name matches is answered with up to five watched acts, those whose names share
the most leading characters with it, then alphabetically: a string rule, not a match. A provision
is read as `AR 50`, `AR 50 PA 7`, `Article 50(7)`, `Art. 50`, a bare `50(7)`, `AN IV` or
`Annex 4`; a point below a paragraph (`(a)` in `50(7)(a)`) is spelled two ways in the record, so
it is left unread and said, never mapped to a code, and `Article 6 bis` or `Recital 12` is
answered in `unavailable` with the forms that are read. Every result of such a tool carries
`resolved`, one note for each name that was not given as the record stores it (such as
`'Art. 10(2)' read as AR 10 PA 2`), and empty when both were. The search tools pass the act on
as `corpus/key`; an act written `corpus/key` that the record does not hold is passed on as asked,
for the service or the twin map to answer for itself.

**What an empty history means.** History is filed by top-level unit, so `provision_history` of
`AR 50 PA 7` reads the rows filed under `AR 50` whose `changed_within` lies under `AR 50 PA 7`,
with those that name no part (a whole insertion or deletion, or a change with no text), and its
`sentence` names both. The act index lists only touched provisions, so when there is no row to
give, one text lookup with `max_chars=1` asks the search service whether the act's newest stored
version has the provision, and `state` says which of five answers it is: `changed` (rows are
given), `unchanged` (the provision is in the newest stored version and no recorded change in the
window touches it), `deleted` (that version's source marks the article or annex as deleted; the
`sentence` is the search service's own, naming the act that deleted it where known and the version
holding its last text where one is stored, and `candidates` is empty), `not_a_provision` (that
version has no such provision; `candidates` lists up to five stored locations nearest it in
document order, and `unavailable` says why) or
`unchecked` (no search service, or it did not answer, or it holds no version of the act;
`unavailable` says which, and the sentence says this is not a statement that the provision
exists unchanged). It never answers a bare "no recorded change" for a provision named
differently or one the act does not have. `related` lists, beside the rows and never merged into
them, the touched units numbered like the one asked (`AR 10a` and `AR 10b` beside `AR 10`), each
with its newest change: related by numbering only, and the sentence says so. `get_change` reads a
sub-provision as its top-level unit and says so in `resolved`; asked for a version the act has no
event for, it answers with the act's five newest versions.

**Freshness.** `list_acts` and `changes_since` carry `checked_through`, the end of the last
window of EU notices the poller had read when the catalogue was built (a position in the
notices, not the time of the answer), `waiting`, by `corpus/key`, the versions announced for the
acts concerned that could not be read yet (`consolidation_pending`, or `english_unavailable`
when no English text is offered), each with `first_seen`, and `freshness`, the same in one
sentence, such as "The poller had read the EU's notices through 2026-12-03; 1 announced
amendment to the acts asked about awaits consolidation." A watched act with no recorded change
says why in `unrecorded_reason`: English text is not offered for its newest version, an
amendment awaits consolidation, or it is watched and nothing is recorded through
`checked_through`. An empty `changes_since` says in `sentence` that nothing matched and how far
the poller had read. Without a catalogue these fields are null or empty and the sentence says
the freshness could not be read.

**Budget and counting.** The server's `instructions` say: "Budget: up to 120 requests a minute
from one address; a refusal is a JSON-RPC error with `retry_after`. Prefer one call with a larger
`limit` over many small ones." The window slides and is held in memory, keyed by the client's
address (the first value of the header the proxy in front sets, where one is configured, else the
connection's peer); the address is never logged, counted or written. The 121st request in a minute
is answered HTTP `429` with `Retry-After`, the seconds until the oldest request in the window ages
out (at least 1), and a JSON-RPC error that echoes the request's `id`:

```json
{"jsonrpc":"2.0","id":7,"error":{"code":-32029,"message":"rate limited: at most 120 requests a minute from one address; retry after 12 s","data":{"retry_after":12,"limit_per_minute":120}}}
```

A refused request does not use up the window. Per UTC day the server counts each tool call by
tool name and outcome (`answered`, `empty`, `error` or `limited`), each `initialize` by the
client's `clientInfo.name`, and each request the budget refused that was not a tool call as a
`request` by its method name, `/` written `.` (`initialize`, `ping`, `tools.list`,
`resources.list`, `resources.read`, `prompts.list`, `prompts.get`, else `other`), always
`limited`; and nothing else: no address, argument, search text, act or provision
named, user agent, session id or time finer than the day. It posts the counts to the search
service every minute by a timer and once at a clean shutdown, and the service keeps them for
400 days and shows them as stored at `/usage/`; a crash loses at most the last minute's counts,
and a server with no search service counts nothing. The site's `/privacy/` page says the same
for a reader, and `/terms/` states the budget and that provision text comes one provision per
call, by design.

**Answer size.** A tool's answer carries the result twice, as MCP asks: as `structuredContent`,
a JSON object the tool's `outputSchema` describes, and as one text block for a client that reads
only text. The text is the same object as compact JSON, with no indentation and no space after a
separator, so it costs no more than the structured copy; nothing is left out of it, so every page
address is in both. A client such as Claude Code sizes a result by the structured copy written
compactly, which is how the figures here are measured.

`list_acts` keeps its default row to what a roster needs: the label, the page `url`, whether a
change is recorded, the newest version, `updated_on` and the counts. The sector, the newest
in-force date and the reason a page address is missing moved to `detail` on 2026-12-04, with the
title, aliases, feed and stored index row; `domain` still filters without `detail`. A missing
page address is said in `unavailable`: once for the whole roster without a catalogue, else once
for each act the catalogue omits. Over a roster built at the hosted record's
size (86 watched acts, 72 with a recorded change), the default answer measured 31,561 characters
with the earlier row and 25,481 with this one on 2026-12-04, and a test holds it to 27,000.

`get_event` returns 15 rows by default since 2026-12-05, where it returned 20 from 2026-12-04
and 100 before that, and only its first page carries the event's corroboration: a page reached
by `cursor` answers `corroboration` null, because it is the same on every page. On the largest
hosted event (the Capital Requirements Regulation's, 281 rows) the default page of 20 rows
measured 30,966 characters on 2026-12-05, the rows 17,371 of them and the corroboration 11,371.
Over an event built at that shape (281 rows, every field filled and every row disputed, the
corroboration naming every unit under two signals, with 47 disagreements and the units only one
signal names, two amending acts named with their long official titles), the old default page
measured 33,166 characters on 2026-12-05 and the new one 28,296. A test holds the default page
to 30,000. Pass `limit` up to 500 for more.

Every result carries the disclaimer and the file each fact was read from, with that file's
`sha256`, so an answer can be checked against the files above. Every fact is returned as stored.
A page address is one the site's `catalogue.json` states, or the result says it is unavailable.

**What it will not do.** It gives no legal advice and decides nothing: it never works out whether,
where or how something changed, never infers a date, and has no model, no diff and no classifier.
It does not interpret law. It searches the stored texts and the change records, but a ranking
says only what is relevant to a query, and it resolves no free reference beyond an act's names
and the provision forms above, which `search_provisions` also answers first when a query is an
act's name followed by a provision. Every reading is a string rule over stored names and keys,
and `resolved` says what it was. It covers only the acts the record holds, and an
empty answer means nothing was recorded in the window the record covers, not that nothing happened.

### Running it yourself

The server reads two things, both read-only: the directory of a changelogs repository and,
optionally, the `api/v1/catalogue.json` a site build wrote. It asks one service, optionally: the
search service, for the three search tools. It is configured only through its
environment, and each variable has a flag of the same name that wins over it:

| Variable | Flag | Required | Meaning |
|---|---|---|---|
| `EMENDRIX_MCP_CHANGELOGS` | `--changelogs` | yes | the directory of a changelogs repository |
| `EMENDRIX_MCP_CATALOGUE` | `--catalogue` | no | a site build's `api/v1/catalogue.json`; `find_substance` reads the substance files beside it; without it every permalink and every substance answer is reported unavailable |
| `EMENDRIX_MCP_ALLOWED_HOSTS` | `--allowed-hosts` | yes | comma-separated `Host` values to answer, such as `mcp.example.org,localhost:8080`; there is no default |
| `EMENDRIX_MCP_SEARCH_URL` | `--search-url` | no | the base address of the search service, scheme, host and port; without it `search_provisions`, `search_changes` and `provision_text` answer `unavailable` |
| `EMENDRIX_MCP_CLIENT_IP_HEADER` | `--client-ip-header` | no | the request header the proxy in front sets to the client's address, whose first value keys the request budget; without it the budget is kept per connection peer |
| `EMENDRIX_MCP_COUNT_USAGE` | `--count-usage`, `--no-count-usage` | no | count answered requests and post the counts to the search service, default on; `0` or `false` turns it off, and without a search service nothing is counted |
| `EMENDRIX_MCP_BIND` | `--bind` | no | the address to listen on, default `0.0.0.0` |
| `EMENDRIX_MCP_PORT` | `--port` | no | the port to listen on, default `8000` |

A request whose `Host` is not one of the allowed hosts is refused, and so is one whose `Origin` is
anything but absent or `https`: the endpoint has nothing a cross-origin page could act on, and the
check refuses the shapes DNS rebinding takes. `GET /healthz` answers `ok` when the root index can
be read, for a container's probes.

The reference deployment runs it as the `mcp` service of
[`../deploy/compose.yaml`](../deploy/compose.yaml), behind the `location = /mcp` block of
[`../deploy/default.conf`](../deploy/default.conf), with the changelogs and site volumes mounted
read-only and no port of its own. Copy
`deploy/.env.example` to `deploy/.env` and set `EMENDRIX_PUBLIC_HOST`, the one variable that names
the deployment's host for the site's links and for the hosts the server answers, then
`docker compose up -d web mcp`. The endpoint is then `<your site URL>/mcp`. Its image is built
from [`../packages/emendrix-mcp/Dockerfile`](../packages/emendrix-mcp/Dockerfile) and carries the
server and its dependencies only, not the pipeline.

Not legal advice: this output is machine-computed from published texts, carries no lawyer's review, and is engineering assistance only.
