# How a machine finds the MCP server and the record

Not legal advice: this output is machine-computed from published texts, carries no lawyer's review, and is engineering assistance only.

The MCP server and the JSON API are described to programs in several places at once: the server
itself, the files a site build writes, the reference web server's routes and a registry entry.
Each states a few of the same facts (the endpoint, the card's address, the version, the server's
name, the tool list), and nothing makes them agree except the tests named below. This document
lists every such surface, says who writes it and which test holds it, and says what to amend when
the server changes. **Read it before adding or renaming a tool**, and add the next surface here
when one is created.

## What an agent finds, and in what order

The route as it stands, for a site built with `--site-url https://emendrix.eu` and served by the
reference web server in [`../deploy/default.conf`](../deploy/default.conf):

1. **The home page.** Under the ways to take the record away, one sentence names `/llms.txt` and
   the MCP endpoint, and the head carries
   `<link rel="api-catalog" href=".well-known/api-catalog" type="application/linkset+json">`.
   Served as `text/html`.
2. **The `Link` header on the home response**, `</.well-known/api-catalog>; rel="api-catalog"`, on
   `/` and `/index.html` only.
3. **`/llms.txt`**, Markdown for a model: the JSON API's files, the `/api/` page's MCP section
   whole, and links to the server card and both catalogs. Served as `text/plain`, ASCII.
4. **`/.well-known/api-catalog`**, an RFC 9727 linkset naming the MCP endpoint (its
   `service-desc` is the server card) and the JSON API at `/api/v1/`. Served as
   `application/linkset+json; charset=utf-8`, with `Access-Control-Allow-Origin: *`.
5. **`/.well-known/ai-catalog.json`**, an AI Catalog whose one entry is the server card. Served as
   `application/ai-catalog+json`, with `Access-Control-Allow-Origin: *`.
6. **`/mcp/server-card`**, the server card: name, version, description and the one
   streamable-HTTP remote. Served by the MCP server itself as `application/mcp-server-card+json`,
   with a strong `ETag`, `Cache-Control: public, max-age=3600`, `Vary: Host` and CORS `*`.
7. **`/mcp`**, the endpoint: MCP over streamable HTTP, `POST` only. A `GET` answers `405` with
   `Allow: POST` and a `text/plain` body naming the card and `/llms.txt`. A client address past
   120 requests in a minute is answered `429` with `Retry-After` and a JSON-RPC error body
   echoing the request's `id`, code `-32029` (`RATE_LIMITED` in `limits.py`), whose `data` holds
   `retry_after` and `limit_per_minute`; the budget sentence in `INSTRUCTIONS`, on `/api/` and in
   `/llms.txt` states the same numbers.
8. **The MCP Registry entry** `eu.emendrix/emendrix`, published from
   [`../packages/emendrix-mcp/server.json`](../packages/emendrix-mcp/server.json) by a person, not
   by any build. It names the same endpoint and version as the card.

`/api/v1/` answers with the root index rather than a directory listing, so an agent that follows
the catalog's `item` link gets data in one request.

Three pages say, for a person or a directory's reviewer, what the server keeps and on what terms
it is offered: **`/privacy/`** (what it counts per day, with no address, and that the address is
held only as the key of its one-minute window), **`/terms/`** (free, as is, read-only, the
budget, and one provision's text per call) and **`/usage/`**, the counts as stored, which the
search service serves on a deployment that runs one. Every page's footer links the first two.

Beside that route stands one page written for people rather than agents: **`/connect/`**, which
the home page's sentence, the `/api/` page's MCP section and `/llms.txt` all link. It shows the
endpoint with the steps to add it to ChatGPT, Claude, Claude Code, Cursor, VS Code or any other
client, and every value on it is built from the same endpoint the other surfaces name.

## The surfaces

Generated surfaces are written by code and change only when that code does. Surfaces kept by hand
are marked; they are the ones that rot.

| Surface | Written by | Held by |
|---|---|---|
| the tool and resource registrations, and `TOOLS`, with the published schemas slimmed of `title` keywords | `packages/emendrix-mcp/src/emendrix_mcp/server.py`, `packages/emendrix-mcp/src/emendrix_mcp/schemas.py`, `packages/emendrix-mcp/src/emendrix_mcp/tools_search.py`, `packages/emendrix-mcp/src/emendrix_mcp/digest_tool.py`, `packages/emendrix-mcp/src/emendrix_mcp/tools_resolve.py`, `packages/emendrix-mcp/src/emendrix_mcp/tools_amending.py`, `packages/emendrix-mcp/src/emendrix_mcp/tools_dates.py`, `packages/emendrix-mcp/src/emendrix_mcp/resources.py` | `packages/emendrix-mcp/tests/test_mcp_server.py`, `packages/emendrix-mcp/tests/test_mcp_schemas.py`, `packages/emendrix-mcp/tests/test_mcp_http.py`, `packages/emendrix-mcp/tests/test_mcp_search.py`, `packages/emendrix-mcp/tests/test_mcp_digest.py`, `packages/emendrix-mcp/tests/test_mcp_resolve.py`, `packages/emendrix-mcp/tests/test_mcp_amending.py`, `packages/emendrix-mcp/tests/test_mcp_dates.py` |
| the search tools' call to the search service, and the mirrors of its answers | `packages/emendrix-mcp/src/emendrix_mcp/search_client.py` (the one module that connects out, to the address in `EMENDRIX_MCP_SEARCH_URL`), `packages/emendrix-mcp/src/emendrix_mcp/search_models.py` | `packages/emendrix-mcp/tests/test_mcp_architecture.py`, `packages/emendrix-mcp/tests/test_mcp_search.py`, `tests/output/test_record_contract.py` |
| the three prompts, `what_changed`, `dependency_check` and `omnibus_overview`, and the tools their scripts name | `packages/emendrix-mcp/src/emendrix_mcp/prompts.py` (by hand) | `packages/emendrix-mcp/tests/test_mcp_prompts.py` |
| the Claude Code plugin: its manifest, the endpoint it adds, the skill and the tools the skill names, and the marketplace that lists it | `plugins/emendrix/.claude-plugin/plugin.json`, `plugins/emendrix/.mcp.json`, `plugins/emendrix/skills/emendrix-regulatory-changes/SKILL.md`, `plugins/emendrix/README.md`, `.claude-plugin/marketplace.json` (all by hand) | `tests/output/test_discovery_surfaces.py` |
| the server's `INSTRUCTIONS`, read by a calling model on `initialize` | `packages/emendrix-mcp/src/emendrix_mcp/server.py` (by hand) | `packages/emendrix-mcp/tests/test_mcp_server.py` |
| the server card at `/mcp/server-card` | `packages/emendrix-mcp/src/emendrix_mcp/card.py` (generated per request) | `packages/emendrix-mcp/tests/test_mcp_card.py`, `tests/output/test_discovery_surfaces.py` |
| the `405` pointer on `GET /mcp` | `packages/emendrix-mcp/src/emendrix_mcp/app.py` | `packages/emendrix-mcp/tests/test_mcp_http.py` |
| the version | `packages/emendrix-mcp/src/emendrix_mcp/__init__.py`, `packages/emendrix-mcp/pyproject.toml` (both by hand) | `tests/output/test_discovery_surfaces.py` |
| the MCP Registry descriptor | `packages/emendrix-mcp/server.json` (by hand) | `packages/emendrix-mcp/tests/test_mcp_registry.py`, `tests/output/test_discovery_surfaces.py` |
| the MCP section of `/api/` and of `/llms.txt` | `src/emendrix/site_/pages/api_prose.py` (`MCP`, `CLIENTS`, by hand), `src/emendrix/site_/llms.py` | `tests/site_/test_llms.py`, `tests/output/test_record_contract.py`, `tests/output/test_discovery_surfaces.py` |
| the budget and the counting, stated for people on `/privacy/` and `/terms/` | `src/emendrix/site_/pages/legal.py`, `src/emendrix/site_/pages/legal_prose.py` (by hand) | `tests/site_/test_legal_pages.py` |
| the request budget, its `429` and the usage counts posted to the search service | `packages/emendrix-mcp/src/emendrix_mcp/limits.py`, `packages/emendrix-mcp/src/emendrix_mcp/usage.py`, `packages/emendrix-mcp/src/emendrix_mcp/metered.py` | `packages/emendrix-mcp/tests/test_mcp_limits.py`, `packages/emendrix-mcp/tests/test_mcp_usage.py`, `packages/emendrix-mcp/tests/test_mcp_flush.py`, `tests/output/test_discovery_surfaces.py` |
| `/usage/`, the counts as stored | `packages/emendrix-service/src/emendrix_service/usage/page.py` | `packages/emendrix-service/tests/test_svc_usage_page.py` |
| the home page's sentence and `api-catalog` link | `src/emendrix/site_/pages/home.py` | `tests/site_/test_wellknown.py` |
| `/connect/`, the endpoint and the install values for each client, for people | `src/emendrix/site_/pages/connect.py`, `src/emendrix/site_/pages/connect_prose.py` (the vendor steps, by hand, dated in `CHECKED_ON`) | `tests/site_/test_connect_page.py`, `tests/output/test_discovery_surfaces.py` |
| `/.well-known/api-catalog` and `/.well-known/ai-catalog.json` | `src/emendrix/site_/wellknown.py` | `tests/site_/test_wellknown.py`, `tests/output/test_discovery_surfaces.py` |
| the web server's routes and headers | `deploy/default.conf` (by hand; the hosted instance serves its own copy, kept in the deployment's repository) | `tests/site_/test_api_deploy.py`, `tests/output/test_discovery_surfaces.py` |
| the "MCP server" section of the API reference and its tool table | `docs/api.md` (by hand) | `tests/output/test_record_contract.py` |
| the member's README | `packages/emendrix-mcp/README.md` (by hand) | nothing |
| this document | `docs/mcp-discovery.md` (by hand) | `tests/output/test_discovery_surfaces.py`, which checks every path in this table's middle and right columns exists |

The card states no tool list, and nothing else that is generated restates one: the tool list
lives in `server.py` and is repeated only in the two hand-kept places the contract tests read,
the table in `docs/api.md` and the tool sentence in `api_prose.py`.

## When you change the MCP server, amend these

**Adding, renaming or removing a tool or resource.**

- the registration in `server.py`, in `tools_search.py` for a search tool, or in the tool's own
  module's `register_*` function, which `build_server` calls, and its entry in `TOOLS`
  (resources in `resources.py`);
- the tool table under "MCP server" in [`./api.md`](./api.md), in registration order;
- `MCP` in `src/emendrix/site_/pages/api_prose.py`: the sentence running from "sixteen tools are"
  to "four resources" is split on by tests (`tests/output/test_record_contract.py`,
  `tests/site_/test_llms.py`), so keep both phrases and fix the counts in words in all three;
- `INSTRUCTIONS` in `server.py`, if it names the tool;
- the scripts in `prompts.py` and the skill in
  `plugins/emendrix/skills/emendrix-regulatory-changes/SKILL.md`, if they name the tool; both are
  held by tests to name only registered tools;
- the member's README, if it names the tool;
- for a tool that asks the search service: its route in `search_client.py`, which is the only
  module the architecture test lets import an HTTP client, a mirror in `search_models.py` of the
  answer it returns, held to the service's model by `tests/output/test_record_contract.py`, and
  what it answers without `EMENDRIX_MCP_SEARCH_URL` (`unavailable`, never an error), in the
  settings tables of [`./api.md`](./api.md) and the member's README;
- not the card: it lists no tools, on purpose;
- the version (below).

**Changing the budget or what is counted.** `CALLS_PER_MINUTE` in
`packages/emendrix-mcp/src/emendrix_mcp/limits.py` and `BUDGET_SENTENCE` in `server.py`; the
budget sentence in `MCP` in `src/emendrix/site_/pages/api_prose.py`, which
`tests/output/test_discovery_surfaces.py` holds to `BUDGET_SENTENCE`; `BUDGET` and `WINDOW` in
`src/emendrix/site_/pages/legal_prose.py`, and `COUNTS` there for what is counted; §"MCP server"
and §"CORS, keys and limits" of [`./api.md`](./api.md); the member's README; and the privacy
notice template, [`./privacy-notice.template.html`](./privacy-notice.template.html), whose
filled copy each deployment keeps.

**Changing the endpoint path.** `MCP_PATH` in `packages/emendrix-mcp/src/emendrix_mcp/settings.py`
moves the card path with it. Then: `deploy/default.conf` (both exact locations) and the hosted
copy of it; `CARD_PATH` and the `mcp` address in `src/emendrix/site_/wellknown.py`; the endpoint
`_mcp` builds in `src/emendrix/site_/llms.py` and the one the `/api/` page fills `CLIENTS` with;
`/connect/` builds every install value from the same `canonical_url(site_url, "mcp")`, so it
moves with them, but its Cursor link and its JSON are worth reading again;
the `/mcp` and `/mcp/server-card` the `MCP` prose names; `server.json`'s remote URL; the `url` in
`plugins/emendrix/.mcp.json`; and every address in [`./api.md`](./api.md).

**Releasing a new version.** `__version__` in `packages/emendrix-mcp/src/emendrix_mcp/__init__.py`,
`version` in `packages/emendrix-mcp/pyproject.toml` and `version` in
`packages/emendrix-mcp/server.json`, together; `uv lock` then moves the member's one line in
`uv.lock`. The source version is `0.9.0`. Its tools, resources and prompts are those of `0.8.0`,
and what moved is one field and one relay rule: every change row gains `row_note`, the sentence the
act index stores to name the table rows a change moved, copied whole and `""` when there is none or
when the index was written before the field, and `INSTRUCTIONS` says to repeat it with its last
sentence and not to read an empty one as "no row moved". `tools/list` over the record's test
fixtures measures 149,966 bytes, and a test holds it to 150,000, so a longer description needs a
shorter one elsewhere. `same_letters` and `corrected_by` had joined the rows on 2026-12-25 under
`0.8.0`, where the list measured 149,919. In `0.8.0` the tools, resources and prompts were those of
`0.7.0`, and what moved is the answer for a provision whose newest stored version marks it as
deleted:
`provision_history` with no row gains the `state` `deleted`, `changes_to` and `resolve_citation`
keep `exists` at `no` and say in `sentence` that it was deleted, none of the three lists nearest
locations for it, and `provision_text` carries `deleted`, with the deleting act and the version
holding its last text where they are known. A search service that sends no `deleted` field is
answered as `0.7.0` answered it. `tools/list` measured 149,951 bytes on 2026-12-24, where it
measured 149,548 before `group_only_units` joined the event rows the same day. In `0.7.0` the
tools, resources and prompts were those of `0.6.0`, and what moved is what they say and how much: every tool description, parameter description and result-schema description
states what the tool takes and returns, and none tells the calling
model what to do, the relay rules they carried (give each act's `url` when listing acts, repeat a
read citation's `sentence`, hand a search result's `text_args` to `provision_text`, pass a
`watermark` back as `since_watermark`) being said once, in `INSTRUCTIONS`, and no description
ending with a pointer to them; the published input and result schemas carry no pydantic
`title` keywords and the longest descriptions repeated across tools are one clause each, so
`tools/list` over the record's test fixtures measured 148,767 bytes where it had measured 175,873,
with every answer unchanged because arguments and results are validated against the models;
`get_event` pages 15 rows by default where `0.6.0` paged 20, and returns the event's
`corroboration` on the first page only, null on a page reached by `cursor`; and the usage counts
are posted every minute by a timer and once at a clean shutdown, where `0.6.0` posted them only
on a request a minute after the last post, so a burst followed by silence stayed in memory and a
restart lost it. A crash still loses at most the last minute's counts. In `0.6.0` the tools and
prompts were those of `0.5.0`, and what moved
is a default, one sentence and the prompt errors: the `Basis` enum of `changes_since` and
`changes_to` gains `version_date`, the consolidation date a version id ends in, falling back to the
row's `in_force` and then the event's `updated_on`; `basis` may now be omitted, and omitted it means
`version_date` with a `since` date and `updated_on` with a watermark, where `0.5.0` read
`updated_on` for both, so the same call answers differently and the two are not comparable; each
answer's `basis` names the date it compared. A `changed` item of `changes_to` ends its `sentence`
with the newest listed version and its date. An unknown prompt, a missing argument, a value a prompt
cannot take or a `since` that is not a date as YYYY-MM-DD is a JSON-RPC `-32602` naming what was
wrong, where `0.5.0` answered the HTTP transport's `-32603` "Internal server error". `0.5.0`
registered sixteen tools (`changes_to`, `resolve_citation`, `amending_act` and `text_dates` were
new), offered three prompts, and counted the requests its budget refuses that are not tool calls.
Its result shapes were not those of `0.4.0`: rows lead with `certainty`, `certainty_say` and
`in_force_note`, results carry an `amending` map, the text copy beside `structuredContent` is
compact JSON, `get_event` pages 20 rows by default, the `list_acts` default row leaves the sector,
the newest in-force date and the reason a page address is missing to `detail`, and `changes_since`
takes and returns a `watermark`, its `since` null when only a watermark was given. `0.4.0` added
titles and read-only hints, one `events` map, cursor paging, every name of an act and a provision,
and the budget of 120 requests a minute. The registry has listed `0.9.0` since 2026-12-25. An entry
for a new version follows only once an image built from that source serves the card with that
version, and is published by the operator. The registry
description, `server.json`'s `description`, equals the card's `DESCRIPTION` in `card.py` and is at
most 100 characters. The plugin's `plugin.json` states no version on purpose, so an install follows
the repository and nothing there moves with a release. Then publish the registry entry again, which
is a person's step, described next. A published version number is never reused, so publish only
after the new image serves the card with the same version.

**Publishing to the MCP Registry.** The namespace `eu.emendrix` is proved by a DNS TXT record on
the `emendrix.eu` apex, `v=MCPv1; k=ed25519; p=<base64 public key>`, set on 2026-10-19. The
matching Ed25519 private key, as 64 hex characters, is the operator's and is never committed: it
goes in the gitignored `.envrc.local` as `EMENDRIX_MCP_KEY` (see `.envrc.example`), and every later
publish needs the same key, because a new key means a new TXT record. The publisher is
`mcp-publisher` (`brew install mcp-publisher`, or the `mcp-publisher_<os>_<arch>.tar.gz` asset of
the latest release at https://github.com/modelcontextprotocol/registry/releases); 1.8.1 published
version `0.1.0`. From the repository root:

```bash
cd packages/emendrix-mcp
mcp-publisher validate                                   # checks server.json, publishes nothing
mcp-publisher login dns --domain emendrix.eu --private-key "$EMENDRIX_MCP_KEY"
mcp-publisher publish                                    # public and permanent
```

Then read the entry back from the registry's public API, `/v0/servers?search=eu.emendrix` on the
host `mcp-publisher publish` names in its first line; its `name`, `version` and remote URL must
equal the live card's. `login` and `publish` act on a third party's public registry, so a person runs them, never
a build or an unattended agent. A lost key is replaced by generating a new one
(`openssl genpkey -algorithm Ed25519`, which needs OpenSSL 3, not LibreSSL), replacing the TXT
record and storing the new key in its place; the registry's `authentication.mdx` gives the
commands that derive the record and the hex key from the PEM file.

**Changing the host or the namespace.** The card derives its `name` from the `Host` the request
named (`emendrix.eu` gives `eu.emendrix/emendrix`), so a new host changes the card by itself.
`server.json`'s `name` and remote URL do not change by themselves, and the registry verifies the
namespace against the domain, so a new domain needs a new verification (a DNS TXT record on the
apex, or a file at `/.well-known/mcp-registry-auth`) before it can be published under.

**Removing a `.well-known` document.** The build stops writing it, but `site build --prune` never
deletes a dot-directory, so the old file stays served until it is deleted on the host by hand.
Remove its route from `deploy/default.conf` and the hosted copy in the same change.

**Changing a route's headers.** Each of the five exact locations in `deploy/default.conf` that
declares `add_header` inherits none from the `server` or `http` level, so a header added there must
be added to each of them too. The hosted copy repeats an `http`-level set, and is mounted so that
an edit does not restart the web server: read the headers back from the edge after every change.

## Conventions relied on, with dates

Each was read on the date given; none is vendored, and no test fetches any of them.

| Convention | Status | What is relied on | Verified |
|---|---|---|---|
| MCP Server Cards, SEP-2127, https://modelcontextprotocol.io/seps/2127-mcp-server-cards | Final as a SEP; the schema lives in an experimental extension repository, not in the core specification | a card may live at any unreserved URI and `<endpoint>/server-card` is the recommended one; media type `application/mcp-server-card+json`; CORS `*` for `GET`; `Cache-Control: public, max-age=3600` and an `ETag` | 2026-10-19 |
| the server-card schema, `schema.json` and `docs/discovery.md` at https://github.com/modelcontextprotocol/experimental-ext-server-card (branch `main`) | experimental | required `$schema` (`https://static.modelcontextprotocol.io/schemas/v1/server-card.schema.json`), `description` (1 to 100 characters), `name` (`^[a-zA-Z0-9.-]+/[a-zA-Z0-9._-]+$`) and `version`; each remote requires `type` and `url`; tools, resources, prompts and capabilities left out on purpose | 2026-10-19 |
| RFC 9727, `api-catalog`, https://www.rfc-editor.org/rfc/rfc9727 | IETF standard (Proposed Standard) | `/.well-known/api-catalog` as an RFC 9264 linkset, `application/linkset+json`; the `api-catalog` link relation; `item`, `service-desc` and `service-doc`; the profile URI `https://www.rfc-editor.org/info/rfc9727` | 2026-10-19 |
| AI Catalog 1.0, `specification/ai-catalog.md` at https://github.com/Agent-Card/ai-catalog, commit `9316f00` | draft, from a community project | `/.well-known/ai-catalog.json`, `application/ai-catalog+json`; `specVersion` `"1.0"`, `entries` of `identifier`, `type` and `url`, optional `host` with `displayName`; entry name, description and version left out because the card carries its own | 2026-10-19 |
| llms.txt, https://llmstxt.org | informal proposal | one `#` heading, a blockquote summary, `##` sections of link lines, the last `## Optional` | undated: no reading of the proposal was recorded; the file has followed this shape since it shipped on 2026-10-08 |
| the MCP Registry's `server.json`, schema `https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json` | the registry's own format, versioned by date | the newest released schema version on that date; `name`, `version`, `remotes[]` of `type` and `url` | 2026-10-19 |
| the MCP Registry's namespace verification, `docs/modelcontextprotocol-io/authentication.mdx` and `remote-servers.mdx` at https://github.com/modelcontextprotocol/registry | the registry's own rule | a reverse-DNS name is proven by a DNS TXT record on the apex, `v=MCPv1; k=ed25519; p=<base64 public key>`, with `mcp-publisher login dns`, or by the same line at `/.well-known/mcp-registry-auth` with `login http`; an Ed25519 key needs OpenSSL 3; the remote URL is not checked against the domain, and each remote URL may belong to one server name | 2026-10-19 |

**Rejected, and why.**

- `/.well-known/mcp/server-card.json` was SEP-1649's proposal, closed on 2026-01-26 and replaced
  by SEP-2127, which moved the card next to the endpoint and domain-level discovery to the AI
  Catalog. `/.well-known/mcp.json` never got past a draft. Neither is served.
- Header-based discovery of the MCP server: SEP-2127 rejects it, because a client would have to
  send a request to the endpoint before it knew what the endpoint was. The `Link` header on the
  home page points at the RFC 9727 catalog, which is defined for APIs, and not at the MCP server.
- Tools in the card: the extension leaves out tools, resources, prompts and capabilities because
  they vary at run time and are listed over the protocol itself. A card that repeated the tool
  list would be one more place for it to drift.
- A `profile` media-type parameter on `/.well-known/api-catalog`: RFC 9727 §4.2 says the response
  SHOULD carry `profile="https://www.rfc-editor.org/info/rfc9727"`. The reference web server does
  not add it; the document carries the profile as a link in its body instead. That is a deviation
  from a SHOULD, recorded here rather than hidden.

## How to re-check them

Re-read the URLs in the table above. These conventions moved twice in the nine months before
2026-10-19 (the well-known card path was proposed and withdrawn, and the card's discovery moved to
the AI Catalog) and are expected to move again. When one does, the files to adjust are the card
(`card.py`), the two catalogs (`wellknown.py`) and the routes (`deploy/default.conf`), not the
server's tools; then re-date the row here.

The live state, read from outside:

```bash
curl -sI https://emendrix.eu/ | grep -i '^link'
curl -sI https://emendrix.eu/.well-known/api-catalog | grep -iE '^(HTTP|content-type|access-control)'
curl -s  https://emendrix.eu/.well-known/api-catalog | python3 -m json.tool | head -40
curl -sI https://emendrix.eu/.well-known/ai-catalog.json | grep -iE '^(HTTP|content-type)'
curl -si -H 'Accept: application/mcp-server-card+json' https://emendrix.eu/mcp/server-card
curl -si -H 'If-None-Match: <the ETag from the line above>' https://emendrix.eu/mcp/server-card | head -5
curl -si -X OPTIONS -H 'Origin: https://example.org' -H 'Access-Control-Request-Method: GET' https://emendrix.eu/mcp/server-card | head -12
curl -s  https://emendrix.eu/api/v1/ | head -c 300
curl -si https://emendrix.eu/mcp | head -12
curl -s  -H 'content-type: application/json' -H 'accept: application/json, text/event-stream' \
     -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' https://emendrix.eu/mcp \
     | python3 -c 'import json,sys; print(len(json.load(sys.stdin)["result"]["tools"]))'
```

The last line counts the registered tools; it should print the length of `TOOLS`, sixteen for
the source as it stands. Counting
`"name"` lines instead overcounts, because a tool's input schema may have a property of that name.

**Verified live on 2026-10-19**, after main image `103aed05` and MCP image `d6402121` (both built
from `b2f0976`), the web pod's configuration of that day and one site rebuild:

- All ten checks above passed. The home page carries `rel="api-catalog"`; both catalogs answer
  200 with their own media types and `access-control-allow-origin: *`; the card answers 200 as
  `application/mcp-server-card+json` with one CORS header, an `ETag`, `vary: Host`, HSTS and
  `nosniff`, a conditional request is 304 and a preflight 204; `/api/v1/` returns the root index;
  a bare `GET /mcp` is 405 with `allow: POST` and the pointer; `tools/list` returned the eight tools of that day; the source as it stands registers sixteen.
- `/llms.txt` links the card and both catalogs, and the home page has its `<link>` and sentence.
- **Cloudflare rewrites the card's lifetime.** The origin sends `public, max-age=3600` and the
  edge answers `max-age=14400`, the zone's browser cache setting overriding the origin. The same
  configuration run locally against the same MCP image passed 3600 through unchanged.
- The MCP Registry lists `eu.emendrix/emendrix` version `0.1.0`, status active, published
  2026-10-19, with the remote `https://emendrix.eu/mcp` and the card's description. The
  namespace is proved by a DNS TXT record on the `emendrix.eu` apex.
- A protocol-level client (`initialize`, then `tools/call` of `list_acts`) negotiated
  `2025-11-25` and listed the acts. A full client session through `claude mcp add` was not run.

## Not done on purpose

- **A machine surface on every page.** Every page's header carries a "Connect your AI" link, but
  it is for people: it points to `/connect/`, carries no `rel`, and no `Link` header goes with it.
  An agent is still pointed at the server only from the home page and `/api/`; a head link on
  every page would move every file of the site's golden tree for no route an agent does not
  already have from the home page.
- **A `Link` header on every response.** It would sit in `location /`, where nginx would then need
  the whole replicated header set repeated beside it, and it reaches no agent the home page's
  header does not.
- **A Markdown twin of each page.** The JSON API and `/llms.txt` already serve the record as data,
  so a second rendering of every page would only be a third copy to keep in step.

## Adding a surface

A new place that describes the server or the record to a machine belongs in the surfaces table
above, with the file that writes it and the test that holds it, and, if it repeats a fact another
surface states, an assertion in `tests/output/test_discovery_surfaces.py`.
