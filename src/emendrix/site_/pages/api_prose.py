"""The words of the `/api/` page, kept apart from the code that lays them out.

The page is mostly prose: what the fields mean, how corrections show and how to poll, the CI
example and the MCP section are sentences a reviewer reads as text, while `api_page.py` turns
them into markup, links the files a build writes and fills in the deployment's own address.
Splitting along that line keeps a change of wording out of the layout code and a change of
layout out of the wording. Prose is written in the small format `api_page._prose` reads:
`## <id> <heading>`, `- ` items, a block indented four spaces, or a paragraph.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "AGENT",
    "CI",
    "CLIENTS",
    "FIELDS",
    "LEDE",
    "MCP",
    "NO_ENDPOINT",
    "RECORD",
    "SEARCH",
    "SNIPPET_TEMPLATE",
    "UNCONFIGURED",
]

SNIPPET_TEMPLATE: Final = """\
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
          curl -fsSL -A "emendrix-snippet/1" "{base}/api/v1/eu/$act/index.json" -o idx.json
          new=$(jq -r --arg l "$loc" '.provisions[$l][0].version // empty' idx.json)
          if [ -z "$new" ] || [ "$new" = "$SEEN" ]; then exit 0; fi
          title="$act $loc changed: $new"
          gh issue list --state all --search "\\"$title\\" in:title" --json title -q '.[].title' \\
            | grep -qxF "$title" && exit 0
          row=$(jq -c --arg l "$loc" '.provisions[$l][0]' idx.json)
          gh issue create --title "$title" --body "$(printf '%s\\n\\n%s\\n\\n%s' \\
            "Newest index row: $row" \\
            "History, verbatim text and citations: {base}/acts/$act/$slug/" \\
            "Not legal advice: computed by emendrix from published texts, \
with no lawyer's review.")"
"""
"""`{base}` is filled by `.replace`: the YAML's own braces would trip `str.format`."""

LEDE: Final = (
    "The record this site renders, as files a program can fetch. There is no query endpoint, "
    "no account and no key: every answer is a file, and the record's files are the committed "
    "bytes of the changelogs repository, at the same relative paths as in a clone of it."
)

UNCONFIGURED: Final = (
    "The API's absolute addresses are not known for this build, because no site URL was "
    "configured. The paths below are relative to wherever the site is served, and the examples "
    "use the hosted instance's address as an example."
)

FIELDS: Final = """
## dates The three dates

- `detected_on` is the date the watcher saw the consolidated version: when this record learnt
of the change, not when the law moved. A repair never changes it.
- `in_force` is the start of validity the publisher states for the consolidated version: on a
version's row the dates its changes report, on a change one date or null.
- `applies_from` is a date only when one is deterministically readable from a date change in the
act's own application provision; otherwise `unknown`, the common and honest answer, or
`unchanged`. It is never a deadline and never says whether a provision applies to you.

`updated_on` on a version's row is the latest of `detected_on` and every repair's date, the
field to sort by to see what moved since you last looked.

## disputed Where the sources differ: signals and reasons

Three signals look at every transition: `structural_diff`, `corpus_metadata` and
`instruction_parse`. Each reports one status per change:

- `observed`: the signal names this unit, or names a division it sits in.
- `absent`: the signal could speak about this window and names neither.
- `unavailable`: the signal could not speak about this window at all. It is not dissent and
never makes a dispute.

A change is `disputed` when one signal observed it and another is absent, or when the signals
that observed it name kinds of change that share nothing. Each such change carries a
`dispute_reason`, every other change carries null, and every row of an act index carries the
field whether or not an older payload stored it. Filter on the reason or on the signal triple,
never on `disputed` alone. Two more fields say what kind of edit it was and move no verdict:
`same_letters`, only capitals, spacing, punctuation or symbols differ, and `corrected_by`, the
corrigenda that alone account for the new edits, empty when none was found or none was read.

`row_note`, on every row of an act index, names in one computed text the table rows a change moved.
It is empty when no row moved and also where naming the rows could mislead, so an empty one is not
evidence that no row moved. It never says that nothing else changed. Repeat it whole, with its
last sentence.

The seven reasons, in the order they are tried:
"""

RECORD: Final = """
## units Units no change carries

- `metadata_only_units`, on each row of `events`: units the corpus metadata names that no
change of that version carries.
- `instruction_only_units`, on each row of `events`: units only the instruction parse names.
- `group_only_units`, on each row of `events`: units a signal names only through a division they
sit in, where the text comparison found no change. A division confirms a change in a unit it
holds and never adds one.

## corrections Corrections

The record is corrected forward and its history is never rewritten. A repaired version gets a new
`sha256`, a later `updated_on` and one more `repairs` row; a change a repair withdraws disappears
from `provisions`. Key cached rows on `(act, version, location, occurrence)` and re-read a version
whenever its `sha256` moves.

## polling Polling, CORS and keys

Poll the root index, never the whole tree. An act's `index_sha256` moves exactly when its act
index's bytes move, and a version's `sha256` exactly when its payload's do, so a consumer holding
a file whose hash still matches has nothing to fetch.

Any origin may `GET` any file. There are no credentials, no keys and no cookies, and no rate
promise: a client that polls more often than the record is written gets the same bytes and gains
nothing.
"""

CI: Final = """
A GitHub Actions workflow that opens an issue when a provision you pin has a newer change. It is
an example to adapt rather than a maintained action: set `PIN` to the act and the canonical
location, and `SEEN` to the version you have already reviewed. It needs no secret beyond the
job's own token and dedupes by issue title. It uses `jq` and `gh`, which GitHub-hosted runners
have preinstalled.
"""

MCP: Final = """
## mcp The MCP server

A verified change record for EU law, for people and their AI.

The same record, for a model: a read-only MCP server at `/mcp`, answering streamable HTTP with one
JSON response per request, with no session, no key and no account. Its sixteen tools are
`list_acts`, `find_provisions`, `changes_since`, `provision_history`, `get_change`, `get_event`,
`list_disputed`, `find_substance`, `search_provisions`, `search_changes`, `provision_text`,
`provision_twins`, `changes_to`, `resolve_citation`, `amending_act` and `text_dates`, and its
four resources `emendrix://acts`, `emendrix://acts/{act}`,
`emendrix://changes/{act}/{version}/{location}` and `emendrix://methodology`. Every result carries
the disclaimer and the file each fact was read from, with that file's `sha256`.

Three prompts, `what_changed`, `dependency_check` and `omnibus_overview`, package the common
jobs; the Claude Code plugin adds the same server and a skill:
`/plugin marketplace add emendrix/emendrix`, then `/plugin install emendrix@emendrix`. Cite as:
Emendrix record, <act> <provision>, version <version>, <page address>.

Use it for questions about what changed in a provision of an EU act it watches, when it changed,
and where the sources differ about it; `list_acts` names every act it watches. It covers only
those acts, read in English: not national law, and not a Member State's transposition of a
directive.

It searches the stored provision texts and the change records by meaning and by words, returning
coordinates, excerpts and links; `provision_twins` names the provision of a sister act that is
textually similar, which is not to say equivalent. A `similar` match is a similarity match, not a
statement that a provision is about the query. No bulk text: `provision_text` returns one
provision per call, by design. It decides nothing: it does not interpret law, and it resolves no
free reference beyond an act's names and the provision forms below. Name an act by its key,
label, long name or alias, as `list_acts` gives them, and a provision as `AR 50`, `Article 50(7)`,
`Art. 50`, a bare `50(7)`, `AN IV` or `Annex 4`; every answer says how it read them, in
`resolved`, and a point below a paragraph is left unread and said, never guessed.

Four tools answer a whole question in one call. `changes_to` checks up to 500 provisions or acts
at once, answers each with one status (`changed`, `pending`, `no_change_recorded`, `not_watched`
or `unread`) and returns a `watermark`, an opaque value to pass back unchanged next time to see
only what is newer; `changes_since` takes and returns the same value. `resolve_citation` reads
citations as written into act keys and locations by a fixed grammar, and says what it left
unread. `amending_act` lists every stored change attributed to one amending act, grouped by the
watched act it amended. `text_dates` lists the dates the amended texts name, as stored; a date a
text names is not, by itself, a date it applies from.

Budget: up to 120 requests a minute from one address; a refusal is a JSON-RPC error with
`retry_after`. Prefer one call with a larger `limit` over many small ones.

The server describes itself at `/mcp/server-card`, and the site's `/.well-known/api-catalog`
names this endpoint and the JSON API. What it counts, per day and with no address, is on
`/privacy/`; the terms it is offered on, on `/terms/`.
"""

SEARCH: Final = """
## search-api Search

A search service answers on this host, live, under `/search/v1/`. `/search/v1/provisions` and
`/search/v1/changes` take a query `q` and return coordinates, excerpts and links to the pages that
tell each provision's history and to EUR-Lex; `/search/v1/text` returns one provision's verbatim
text per call, paged, and never more than one. A `similar` match is a similarity match, not a
statement that a provision is about the query. Every answer is computed when it is asked for,
carries `noindex` and is rate limited; none of it is a file of the record.
"""
"""Only on a build with `--search`; the MCP server's search tools answer from the same service."""

CLIENTS: Final = """
A client that takes a URL needs only `{endpoint}`. In Claude Code:

    claude mcp add --transport http emendrix {endpoint}

In a client configured by a JSON file:

{config}
"""

NO_ENDPOINT: Final = (
    "The MCP endpoint's address is not known for this build, because no site URL was "
    "configured. Where a deployment runs the server, it answers at /mcp under wherever the "
    "site is served."
)

AGENT: Final = """
The `emendrix-snippet/1` user agent lets the example's use be counted from the server's own
request lines, with no cookies and no tracking; change it if you would rather not be counted.
"""
