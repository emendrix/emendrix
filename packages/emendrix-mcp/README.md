# emendrix-mcp

A read-only [Model Context Protocol](https://modelcontextprotocol.io) server over a published
emendrix changelogs repository. It hands a calling model the verified record of what changed in
which provision, with the source of every fact, searches the provisions' text and the change
records through the emendrix search service, and it decides nothing.

> Not legal advice: this output is machine-computed from published texts, carries no lawyer's
> review, and is engineering assistance only.

## What it is, and what it is not

It is a reader. Every fact it returns was computed by the deterministic emendrix loop and is
returned as stored: change type, location, `disputed` and its reason, the three signals'
statuses, dates and citation URLs are copied off the committed files, never paraphrased, and
every result carries the file it came from and that file's `sha256`. `find_substance` says where
a CAS or EC number appears in the record's table entries, never what the law makes of a
substance.

It is not a second pipeline. It has no model, no diff and no classifier, and it never works out
a date, a kind of change or a permalink. A page address is one the site catalogue states, or it
is reported unavailable. Law text reaches it only as the verbatim sides a payload already
stores, and as the search service's answers: `search_provisions` and `search_changes` hand over
coordinates, excerpts of at most 300 characters and links, ranked by relevance to a query and
nothing more, with a `similar` match labelled as a similarity match and a change's excerpt
taken from the changed provision's own words, never from a sentence a model wrote, and an
answer's `nothing_matched` true when the query's words matched nothing, so that every result is
a similarity match that may be unrelated to the query;
`provision_text` hands over one provision's verbatim text per call, paged. `provision_twins`
reads the twin maps the changelogs repository publishes under `twins/`: a twin is textually
similar by a word ratio, not equivalent.

Four tools answer a whole question in one call, each a string rule, a set intersection or a
grouping over stored fields. `changes_to` checks up to 500 provisions or acts at once and answers
each with one status (`changed`, `pending`, `no_change_recorded`, `not_watched` or `unread`),
listing an item's five newest matching rows and counting the rest in `rows_omitted`, and naming
the newest listed version in its sentence; it returns a `watermark`, which `changes_since` also
returns and takes back as `since_watermark`: pass it back unchanged to see only what is newer.
Both compare a `since` date, unless `basis` says otherwise, with `version_date`: the consolidation
date a version id ends in, else the row's `in_force`, else its event's `updated_on`. A watermark
always compares `updated_on`, when the record stored the event. `basis.py` holds that rule, and
the row selection it drives, once for both. `resolve_citation` reads up to 50 citations as
written into act keys and locations by a fixed grammar, says what it left unread and never
guesses a point.
`amending_act` groups the stored attributions of one amending act by the watched act it amended.
`text_dates` lists the dates the amended texts name, as stored, and never pairs one with another.

It is a separate distribution in the emendrix uv workspace and does not depend on `emendrix`,
so the server cannot import the pipeline's model stage. It reads the record through
[`../emendrix-record`](../emendrix-record/README.md), the workspace member that holds the models
of every published file and the reader of them, and declares no such model of its own; the
search service's answers are mirrored in `search_models.py` and held to the service's models by
`tests/output/test_record_contract.py`. Two
tests in the `emendrix` suite import both: `tests/output/test_record_contract.py` holds that
member's models, disclaimer and dispute-reason sentences to the originals, and the tools this
server registers to the ones `docs/api.md` lists, and `tests/output/test_record_fixture.py`
holds the committed fixture under `packages/emendrix-record/tests/fixtures/`, which this
server's tests read too, to what the emendrix writers produce.

## What it reads

Two locations it is given, both read-only, both read again on every call:

- the directory of a changelogs repository: `index.json` at the root, `<corpus>/<act>/index.json`
  per act, and the payloads under `<corpus>/<act>/changes/`, every path taken from the index and
  resolved under the root (one that leaves it is refused);
- optionally, the `api/v1/catalogue.json` a site build wrote, for labels, aliases, domains and
  page addresses, and the substance files the same build wrote beside it, which `find_substance`
  reads. Without the catalogue every permalink is reported unavailable, and so is every substance
  lookup.

`list_acts` lists every act the catalogue names, an act with no recorded change yet as
`recorded: false` with null versions; without the catalogue it lists the acts the root index
holds and says so in `unavailable`. Its default row is short, so that a client with an output
limit still receives every act's `url`; `detail=true` adds each act's title, aliases, feed and
stored index row.

A payload whose bytes differ from the `sha256` its index row states is still returned, marked
as a mismatch: it means the repository is being rewritten while it is read.

It asks one service, optionally: the search service at `EMENDRIX_MCP_SEARCH_URL`, from
`search_client.py`, the one module with an HTTP client, one `GET` per call with a 20-second
timeout and no retry, sending `X-Emendrix-Surface: mcp`. Without that setting, or when the
service does not answer, `search_provisions`, `search_changes` and `provision_text` answer
`unavailable` with the reason and the disclaimer, and `provision_history`, `changes_to` and
`resolve_citation` say whether a provision exists as `unchecked`. There is no cache. A clock is read in one
module, `clock.py`, for the request budget and the day a request is counted on, never for an
answer.

## Describing the server to clients

The server serves its own card at `/mcp/server-card` (`application/mcp-server-card+json`): its
name, version, description and endpoint, built per request from the `Host` it was reached by, and
no tool list, because a client asks the endpoint for that. `server.json` beside this README is the
MCP Registry descriptor for the hosted instance, held to the card by `tests/test_mcp_registry.py`.
Those two, the site's `/llms.txt` and `/.well-known/` catalogs, the `/api/` page and the reference
web server all state some of the same facts, and
[`../../docs/mcp-discovery.md`](../../docs/mcp-discovery.md) lists every one of them, who writes
it, which test holds it and what to amend for each kind of change. Read it before adding or
renaming a tool.

## Prompts and the plugin

`prompts.py` registers three prompts, `what_changed` (`citation`, optional `since`),
`dependency_check` (`items`, one per line, and `since`) and `omnibus_overview`
(`amending_act`). Each answers `prompts/get` with one user message: a numbered script naming the
tools to call in order, telling the client's model to relay stored facts with their page URLs,
to repeat `certainty_say`, never to read `no_change_recorded` as unchanged in law and never to
say what a change means for anyone, and ending with the disclaimer. They are static text; the
server calls no model for them, and `usage.py` does not count them as tool calls. An unknown
prompt, a missing argument, a value a prompt cannot take or a `since` that is not a date as
YYYY-MM-DD is a JSON-RPC `-32602` whose message names the prompts or the arguments, on every
transport, rather than the SDK's internal error.
`tests/test_mcp_prompts.py` holds every script to name only registered tools and none of the
words that would make a stored date a claim about what is owed.

The same procedures ship as a skill in the Claude Code plugin under
[`../../plugins/emendrix/`](../../plugins/emendrix/README.md), which also adds the hosted endpoint;
`tests/output/test_discovery_surfaces.py` holds its endpoint and tool names to this package's.

## Where it answers

At `<site URL>/mcp`: MCP over streamable HTTP, stateless, one JSON response per request, with no
session and no stream held open, so any replica can answer any request. There is no other mode.
The path `/mcp` is fixed in the code and nothing else of the address is: the host is the
deployment's, and every page address the server returns is read from the catalogue the site
build wrote under its own `--site-url`. The hosted instance's address, the line that adds it to a
client and what each tool answers are in [`../../docs/api.md`](../../docs/api.md) §"MCP server".

A request is answered only when its `Host` is one of the configured hosts and its `Origin` is
absent or `https`; anything else is refused before the SDK sees it, and so is any method but
`POST` on `/mcp`. `GET /healthz` answers `ok` when the root index can be read, whatever the
`Host`, for a container's probes.

## Budget and counting

**The budget.** Each client address may send up to 120 requests a minute, over a sliding
window held in memory. The 121st is answered HTTP `429` with `Retry-After`, the seconds until
the oldest request in the window ages out (at least 1), and a JSON-RPC error body an MCP client
reads in its own protocol, echoing the request's `id` (`null` for a batch or an unreadable body):

```json
{"jsonrpc":"2.0","id":7,"error":{"code":-32029,"message":"rate limited: at most 120 requests a minute from one address; retry after 12 s","data":{"retry_after":12,"limit_per_minute":120}}}
```

A refused request does not use up the window, so a client that waits is let in as soon as its
earlier requests age out. The address is the first value of the header named by
`EMENDRIX_MCP_CLIENT_IP_HEADER`, which the proxy in front sets, when that is configured and sent,
and the connection's peer otherwise; behind a proxy with no header configured every request
shares the proxy's window. Addresses are held only as window keys in memory: never logged,
counted or written, and forgotten on a restart.

**The counts.** Per UTC day the server counts, in memory, each tool call by tool name and
outcome, each `initialize` by the client's `clientInfo.name`, and each refused request that was
not a tool call by its method name. The outcome is `answered`,
`empty` (a result naming what it could not read in `unavailable`, or whose every list and object
is empty), `error` (a JSON-RPC error or a result marked `isError`) or `limited` (refused by the
budget). A request the budget refused that was not a tool call counts as a `request`, always
`limited`, by its method name with `/` written `.` (`initialize`, `ping`, `tools.list`,
`resources.list`, `resources.read`, `prompts.list`, `prompts.get`, else `other`); a refused
`initialize` opened no session and is a `request`, not a client. A tool the server does not
register counts as `other`; a client name is casefolded and
keeps only `a-z`, `0-9`, `.`, `_` and `-`, and one left empty or longer than 40 characters counts
as `other`. Nothing else is read into a count: no address, argument, search text, act or
provision named, user agent, session id or time finer than the day.

The counts are posted to the search service's internal intake, `POST /internal/v1/usage`, at
most 500 rows a request, every minute by a timer started with the ASGI lifespan and once at a
clean shutdown; one task makes every post, so two never overlap, and a server run without the
lifespan posts nothing. A post that fails keeps the counts for the next one, at most 10 000
distinct keys, past which a new name counts as `other`; a crash loses at most the last minute's
counts. The search service keeps the counts for 400 days and shows them as stored at its
`/usage/` page; the site's `/privacy/` page says what is counted for a reader, and `/terms/`
states the budget. Counting never fails a request. Without `EMENDRIX_MCP_SEARCH_URL` nothing is counted,
and `EMENDRIX_MCP_COUNT_USAGE=false` turns counting off; the budget holds either way.

## Settings

Each comes from its environment variable, and a flag of the same name wins over it. A required
one that is missing stops the process with one line naming the variable and the flag, before
anything is read or bound. `--help` lists them all.

| Variable | Flag | Required | Meaning |
|---|---|---|---|
| `EMENDRIX_MCP_CHANGELOGS` | `--changelogs` | yes | the directory of a changelogs repository, read-only |
| `EMENDRIX_MCP_CATALOGUE` | `--catalogue` | no | a site build's `api/v1/catalogue.json`; `find_substance` reads the substance files beside it; without it every permalink and every substance answer is reported unavailable |
| `EMENDRIX_MCP_ALLOWED_HOSTS` | `--allowed-hosts` | yes | comma-separated `Host` values to answer, spaces trimmed; there is no default |
| `EMENDRIX_MCP_SEARCH_URL` | `--search-url` | no | the base address of the search service, scheme, host and port; without it the three search tools answer `unavailable` |
| `EMENDRIX_MCP_CLIENT_IP_HEADER` | `--client-ip-header` | no | the request header the proxy in front sets to the client's address, whose first value keys the request budget; without it the budget is kept per connection peer |
| `EMENDRIX_MCP_COUNT_USAGE` | `--count-usage`, `--no-count-usage` | no | count answered requests and post the counts to the search service, default on; `0` or `false` turns it off, and without a search service nothing is counted |
| `EMENDRIX_MCP_BIND` | `--bind` | no | the address to listen on, default `0.0.0.0` |
| `EMENDRIX_MCP_PORT` | `--port` | no | the port to listen on, default `8000` |

From a clone, over a changelogs repository and a site build of your own:

```bash
uv run python -m emendrix_mcp --changelogs <repo> --catalogue <site>/api/v1/catalogue.json \
  --allowed-hosts localhost:8000
```

The image is built from the repository root with
`docker build -f packages/emendrix-mcp/Dockerfile .`; it installs this member and its
dependencies only, runs as a non-root user and is entered as `python -m emendrix_mcp`. The
reference deployment's `mcp` service in [`../../deploy/compose.yaml`](../../deploy/compose.yaml)
runs it behind the site's nginx, with both volumes read-only.

## Layout

| Module | Holds |
|---|---|
| `emendrix_mcp/__init__.py` | `DISCLAIMER`, re-exported from `emendrix_record` |
| `emendrix_mcp/tools.py` | what every tool result shares: the sentences a caller is told, the row view, the titles, the read-only hints and `tool(server, name, purpose)`, which registers a tool with them |
| `emendrix_mcp/resolving.py` | reading an act by any of its names and a provision as written, and the `resolved` note saying how |
| `emendrix_mcp/paging.py` | pages over sorted rows, the opaque cursor, and the `events` map a page carries |
| `emendrix_mcp/freshness.py` | `checked_through`, `waiting` and the `freshness` sentence, from the catalogue |
| `emendrix_mcp/tools_acts.py` | `list_acts`: every watched act the catalogue names, a short row each, and the rest only with `detail` |
| `emendrix_mcp/rows.py` | the row a tool lists, the event it names and the window an act's record covers |
| `emendrix_mcp/naming.py` | the amending acts a result's rows name, each once |
| `emendrix_mcp/compact.py` | every answer's compact JSON text beside the same object as structured content |
| `emendrix_mcp/history_checks.py` | a provision with no row checked for existence and neighbours, through the search service |
| `emendrix_mcp/watermark.py` | the opaque `watermark` and the position it encodes |
| `emendrix_mcp/basis.py` | which stored date a "since" question compares, its default, the test a row passes and the rows of one act it admits, for `changes_since` and `changes_to` |
| `emendrix_mcp/tools_read.py` | `find_provisions`, `changes_since` |
| `emendrix_mcp/tools_event.py` | `get_event`, 15 rows a page with the event's corroboration on the first page only, and `list_disputed` |
| `emendrix_mcp/tools_history.py` | `provision_history`, with its four states and `related`, and `provision_text` |
| `emendrix_mcp/tools_text.py` | `get_change`, with each verbatim side paged behind a visible marker |
| `emendrix_mcp/tools_substance.py` | `find_substance`, where a CAS or EC number appears and every change to those entries |
| `emendrix_mcp/tools_search.py` | `search_provisions`, `search_changes`, `provision_twins`, and `register_search`, which registers those three and `provision_text` |
| `emendrix_mcp/tools_digest.py`, `emendrix_mcp/digest_items.py` | `changes_to`, its items read as acts and provisions, and their statuses |
| `emendrix_mcp/digest_tool.py` | `changes_to` as a client sees it: its description, parameters and registration |
| `emendrix_mcp/tools_resolve.py` | `resolve_citation` |
| `emendrix_mcp/tools_amending.py` | `amending_act` |
| `emendrix_mcp/tools_dates.py` | `text_dates` |
| `emendrix_mcp/search_client.py` | `SearchClient`, the one outbound connection, to the search service |
| `emendrix_mcp/search_models.py` | the search service's answers, mirrored field for field |
| `emendrix_mcp/resources.py` | the four resources |
| `emendrix_mcp/prompts.py` | the three prompts, `register_prompts`, which registers them, and `PromptServer`, the server `build_server` makes, which lists the tools with slimmed schemas and answers a prompt it cannot render with an invalid-params error naming what was wrong |
| `emendrix_mcp/schemas.py` | `slim_schema` and `slim_tool`, which strip pydantic's `title` keywords from the input and result schemas `tools/list` publishes; arguments and results are still validated against the models |
| `emendrix_mcp/server.py` | `build_server(record, search=..., twins=...)`: the sixteen tools, four resources and three prompts, no transport |
| `emendrix_mcp/settings.py` | `Settings`, and the fixed path `/mcp` |
| `emendrix_mcp/app.py` | `create_app` and `serve`: the HTTP app, its Host and Origin check, `/healthz`, the budget and the counting wired in front of the SDK |
| `emendrix_mcp/card.py` | the server card at `/mcp/server-card`, built per request from the validated `Host`, the version and the endpoint path, with its `ETag` and caching headers; `DESCRIPTION` is the one-line description the registry listing repeats |
| `emendrix_mcp/metered.py` | `Metered`: the budget and the counting in front of the SDK, and the one task that posts the counts every minute by a timer and once at a clean shutdown, started and stopped by the ASGI lifespan |
| `emendrix_mcp/limits.py` | the request budget: `SlidingWindow`, the client address, the `429` refusal |
| `emendrix_mcp/usage.py` | the usage counts: what a request and its answer add, and `flush` to the search service |
| `emendrix_mcp/clock.py` | `Clock`, `SystemClock` and `FixedClock`: the one place a clock is read |
| `emendrix_mcp/cli.py` | the settings from the environment and the command line |
| `emendrix_mcp/__main__.py` | `python -m emendrix_mcp`, the image's entry point |

The models, `Record` and the dispute-reason sentences are in `emendrix_record`.

`tests/test_mcp_architecture.py` checks over the source that no module imports `emendrix` or a
model SDK, declares a model of a published file, writes a file or mentions stdio; that only
`search_client.py` may import an HTTP client, only `app.py` may listen, only `cli.py` may read
the environment and only `clock.py` may read a clock; that no string in the source is an
address; and that every module stays under the line cap.

## The SDK it is built on

Resolved by `uv` on 2026-10-08 and read from the installed sources, not from documentation:

- `mcp` 2.2.0 (with `mcp-types` 2.2.0), capped below 2.3 because 2.3.0 requires `httpx2>=2.10`
  and would move a package the pipeline's model stage resolves; `pydantic` 2.13.4;
  `starlette` 1.7.0; `uvicorn` 0.54.0.
- Server: `mcp.server.MCPServer(name, instructions=..., version=...)`, tools registered with
  `server.tool(name=..., title=..., description=..., annotations=...)`, which this server calls
  only through `tools.tool(server, name, purpose)` so that every tool gets its title and the
  read-only hints (a function returning a pydantic model publishes its schema as the tool's
  output schema), resources with `@server.resource("emendrix://...")`.
- In-process testing: `async with mcp.Client(server) as client:` then `client.list_tools()`,
  `client.call_tool(name, arguments)`, `client.list_resources()`. Result types use snake_case
  attributes (`tool.output_schema`, `result.structured_content`).
- HTTP: `server.streamable_http_app(streamable_http_path="/mcp", json_response=True,
  stateless_http=True, transport_security=TransportSecuritySettings(...))` returns a Starlette
  app for uvicorn. `mcp.server.transport_security.TransportSecuritySettings` takes
  `allowed_hosts` and `allowed_origins`, each matched exactly or by a `host:*` port wildcard; a
  missing `Origin` is accepted. It cannot express "any `https` origin", so `app.py` switches it
  off and puts a check of its own in front of the app.
- Stateless JSON mode answers a JSON-RPC POST with no `initialize` before it and no session
  header. A `GET` on the path would open an event stream, which this server never uses, so
  `app.py` answers it `405` before it reaches the SDK.
