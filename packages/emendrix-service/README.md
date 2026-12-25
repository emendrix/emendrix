# emendrix-service

The account service beside emendrix: email alerts for watched acts, provisions and CAS or EC
numbers, over the published change record. A reader follows a "Watch this" link on the site, or
"Watch this substance" on a substance page, confirms an address, and receives an email listing
exactly the watched provisions the record says changed, and the table entries printing a watched
number that a change added, removed or amended, instant, daily or weekly, or follows them in a
personal Atom feed. One click stops the email; one button
exports the reader's data and one deletes it. The account is three tabs: Watching (`/account/`,
what is watched and its newest change), Delivery (`/account/delivery`, how the reader hears) and
Account (`/account/settings`, the sign-in, the data and deleting it).

It also serves search, from a second process: provisions and recorded changes found by keyword
and by wording similarity, as a JSON API under `/search/v1/`, the answers the MCP server's search
tools relay, and a `/search` page that stays closed until the operator opens it. Ranking decides
what is relevant to a query and nothing else; a result resting on similarity alone says so.
[`docs/search.md`](../../docs/search.md) is what it searches, how it ranks, what it stores and how
it is measured.

It filters what the record already states and never re-derives it. It reads the record only through
`emendrix-record` and the text store through the same member, makes no generative model call (search
may ask an embedding server to order results), and the pipeline imports nothing of it and does not
know it exists. [`docs/accounts.md`](../../docs/accounts.md) is what it does, the data it holds, the
operator's duties, the security checklist and the backups; this file is how to run it.

> Not legal advice: this output is machine-computed from published texts, carries no lawyer's
> review, and is engineering assistance only.

## Install

From the repository root, as a workspace member:

```bash
uv sync --all-extras --dev          # installs emendrix-service with the root's dev group
uv run emendrix-service --help
```

or as an image, built from the repository root against the workspace lockfile:

```bash
docker build -f packages/emendrix-service/Dockerfile -t ghcr.io/emendrix/emendrix-service:0.1.0 .
docker run --rm ghcr.io/emendrix/emendrix-service:0.1.0 --help
```

It needs PostgreSQL 17 (the version its tests and the reference deployment run), a changelogs
repository and a site built from it with `emendrix site build --accounts --site-url ...`, and an
SMTP relay to send through.

## Configuration

Every setting is an environment variable, read in `src/emendrix_service/settings.py` and nowhere
else; no file is read. A command that needs an unset setting stops with
`emendrix-service: EMENDRIX_SERVICE_<NAME> is not set` and exit code 2. Passwords and keys are
secret types and never print.

| `EMENDRIX_SERVICE_...` | Needed by | Meaning |
|---|---|---|
| `DATABASE_URL` | everything | `postgresql+psycopg://user:password@host:5432/name`; no other scheme is accepted |
| `SITE_URL` | everything | the public base, `https://...` with no trailing slash; every emailed link is built on it |
| `ALLOWED_HOSTS` | everything | comma-separated `Host` values the web process answers; a port is dropped (`localhost:8000` is `localhost`), because the check compares names only |
| `SECRET_KEY` | everything | base64 of at least 32 bytes; the root of every signed token. Changing it signs everyone out and voids every unsubscribe link |
| `CHANGELOGS` | `load`, `tick`, `search index`, `search measure` | the changelogs repository's directory, read-only |
| `CATALOGUE` | `load`, `tick`, `search index` | a built site's `api/v1/catalogue.json` |
| `SHELL` | `serve`, `search serve` | a built site's `account-shell.html`, which every page fills |
| `PRIVACY_NOTICE` | sign-up | the operator's privacy notice as an HTML fragment (`docs/privacy-notice.template.html`); without it sign-up refuses |
| `SIGNUP_OPEN` | | `false` refuses new addresses; sign-in keeps working. Default `true` |
| `SIGNUP_ALLOWLIST` | | comma-separated addresses that may sign up while sign-up is closed |
| `LIVE_SINCE` | `notify`, `tick` | an ISO date; events the record detected before it are never emailed |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_STARTTLS` | `mail drain`, `tick` | the relay; port 587 and STARTTLS by default. `false` talks to it in the clear |
| `MAIL_FROM` | `mail drain`, `tick` | the `From` of every email, as `Name <address>` |
| `OPERATOR_EMAIL` | `status --email` | where the status block goes |
| `WEBHOOK_SECRET` | the provider hook | the path secret of `/u/hooks/scaleway/<secret>`; unset, the route answers 404 |
| `CLIENT_IP_HEADER` | `serve`, `search serve` | a single-value request header the proxy sets, naming the client address; trusted as given, so only the proxy may reach the service. Unset, the peer address |
| `TIMEZONE`, `DIGEST_HOUR` | `digest`, `tick` | when daily and weekly digests fall due; default `Europe/Brussels` and `7` |
| `BACKUP_TARGET` | `backup ship` | `user@host:directory` or `user@host:port:directory`, reached over SFTP |
| `BACKUP_SSH_KEY` | `backup ship` | the private key file the upload logs in with |
| `BACKUP_KNOWN_HOSTS` | `backup ship` | a known-hosts file listing the storage host's key; for a port other than 22 the host is written `[host]:port` |
| `BACKUP_AGE_RECIPIENT` | `backup ship` | the `age` public key (`age1...`) every backup is encrypted to |
| `BIND`, `PORT` | `serve`, `search serve` | the listener; default `0.0.0.0` and `8000` |
| `TEXT_STORE` | `search index`, `search measure` | the text store's directory (the one `emendrix texts build` writes), read-only |
| `EMBEDDER_URL` | `search index`, `search serve`, `search measure` | the embedder's base address, `http` or `https` with no query and no trailing slash. Unset, search is keyword-only and nothing is embedded |
| `EMBEDDER_API` | `search index`, `search serve`, `search measure` | `c1` (default) posts to `<base>/embed` with a prompt name; `openai` posts to `<base>/v1/embeddings` with the prompt written into each text and normalises the vectors itself |
| `EMBEDDER_MODEL` | `search index`, `search serve`, `search measure` | the model every vector is filed under and, for `openai`, the `model` sent; default `embeddinggemma` |
| `EMBEDDER_REVISION` | `search index`, `search serve`, `search measure` | the model revision every vector is filed under; required when `EMBEDDER_URL` is set, because the embedder's answer does not name it |
| `EMBEDDER_KEY` | `search index`, `search serve`, `search measure` | sent as `Authorization: Bearer <key>` when set; unset, no header |
| `SEARCH_PAGE_OPEN` | `search serve` | `true` serves the `/search` page; default `false`, which answers 404 |

## Commands

Each command ends with one JSON line, `{"emendrix_service":"<command>","status":"complete",...}`
with its counts, or `"failed"` and exit code 1. Logs are JSON lines on stdout and never carry an
address, a token or a request body.

| Command | What it does | Marker counts |
|---|---|---|
| `serve` | the web process: `/account/`, `/u/`, `/healthz`, `/readyz` | |
| `search index [--rebuild] [--act corpus:key] [--embed-limit N]` | fills the search index from the text store, the record, the catalogue and the embedder, incrementally; `--rebuild` empties it first (the query log, the usage counts and the run history kept, the vectors not); purges logged queries older than 90 days and usage counts older than 400 days; leaves a row in `search.runs` | `versions_added`, `trees_added`, `texts_added`, `undated_acts`, `unreadable`, `pages`, `unread_catalogue`, `change_docs`, `skipped_changes`, `embedded`, `left`, `failed`, `truncated`, `purged_queries`, `purged_usage`, `embedder` |
| `search serve` | the search process: the JSON API under `/search/v1/`, the `/search` page when `SEARCH_PAGE_OPEN` is `true`, the MCP usage intake `POST /internal/v1/usage` and the `/usage/` page, `/healthz`, `/readyz`; no account route | |
| `search measure --out DIR [--on YYYY-MM-DD] [--sample N]` | runs the four proxies over the index as it stands and writes `search-measure.json` and `search-measure.md` into `DIR`; refuses, writing nothing, when a configured embedder does not answer | `embedder`, each proxy's hybrid recall@10 (`p1_heading`, `p2_explanation`, `p3_twin`) and `p4_coordinate`'s rate |
| `search queries [--days N] [--top N] [--json]` | prints what the anonymous query log holds over the last `N` days (1 to 90, default 30), today included: rows by surface and kind, the `--top` (1 to 200, default 20) most asked queries and those that found nothing, where a search whose words matched nothing counts as finding nothing even when similarity rows were shown (since 2026-11-30), by rows then text, and how many of the most asked name a provision, an act or a CAS or EC number, counted only when search's own resolver reads them that way. It needs no setting beyond those every command needs and runs as the job's login, like `search index`. Its output is reader input: it is printed for the operator and never logged, committed or published, so the marker carries counts only | `rows`, `distinct` |
| `migrate` | creates or upgrades the four schemas to the current revision (`0008`) | `head` |
| `load [--rebuild]` | reads the published record into `content`; `--rebuild` empties it first | `upserted`, `removed`, `skipped`, `unsettled` |
| `notify` | judges each new event once and writes what it owes each watchlist; queues instant email | `announced`, `eligible`, `deferred`, `matches`, `deliveries`, `failed` |
| `digest [--now ISO]` | queues the daily, weekly and monthly emails that are due | `daily`, `weekly`, `heartbeat`, `failed` |
| `mail drain [--limit N]` | sends due outbox rows, retrying transient refusals | `sent`, `retried`, `failed`, `suppressed` |
| `tick` | `load`, `notify`, `digest` and `mail drain` in turn; the job to run every five minutes | `loaded`, `announced`, `eligible`, `matches`, `deliveries`, `sent` |
| `retention` | applies the retention table | `login_tokens`, `sessions`, `bodies`, `deliveries`, `outbox`, `matches`, `mail_events`, `audit_log`, `reminded`, `deleted`, `failed` |
| `status [--email]` | prints one block of aggregate counts; `--email` also queues it to `OPERATOR_EMAIL` | `emailed` |
| `backup ship <dump>` | encrypts a `pg_dump -Fc` file with `age`, uploads it over SFTP, prunes to 7 daily and 4 weekly copies | `bytes`, `kept`, `pruned` |

**Migrations only move forward.** Revision `0002` adds the watch item kind `substance`, which
names a CAS or EC number in `app.watch_items.identifier` and no act (its `corpus` and `act_key`
are null, for that kind only, as a check constraint states), and `content.table_hits`, one row per
number a moved table row carries in a stored change, which a substance item is matched on. It
has no downgrade, because Postgres cannot drop a value from an enum type: going back means
restoring a backup taken before it. The loader skips an event whose payload digest has not
moved, so a change loaded before `0002` gains its table hits only when its payload is rewritten,
as `emendrix repair tables` rewrites every payload it gives table entries. A record repaired
before the service was upgraded needs one `load --rebuild` after `migrate`.

Revision `0003` adds the `search` schema, the index search ranks over: every row in it is derived
from the text store, the site's catalogue and `content`, so it is not backed up and can be
rebuilt at any time. It needs the `vector` extension, pgvector 0.7.0 or later, which the
`pgvector/pgvector:pg17` image carries and `postgres:17-alpine` does not. It also creates the
group role `emendrix_search_reader` (no login), which may read `content` and `search` and append
to `search.queries`, and nothing in `app` or `notify`; a login role that is a member of it is
the deployment's to create. A change's search document goes with the change: deleting an event
or `load --rebuild` removes it.

Revision `0004` adds `search.usage`, the MCP server's usage counts: a day, a surface, a kind, a
name, an outcome and a count, and no address, query, argument or time finer than a day. It grants
`emendrix_search_reader` `INSERT` and `UPDATE` on that table alone, because the search process
adds counts with an upsert. It creates one table and rewrites nothing, so it is safe on a live
database; take a dump first all the same, because it has no downgrade.

Revision `0005` admits a third usage kind, `request`: a message the MCP server refused under its
request budget that was not a tool call, kept as a day, a method name from a fixed list (else
`other`) and a count, with the outcome `limited` and no address, argument or request id. It
replaces one check constraint with a wider one and rewrites nothing, so it is safe on a live
database; take a dump first all the same.

Revision `0006` adds `search.versions.deleted`, the units a version's source marks as deleted. It
adds one nullable column and rewrites nothing. Every version already indexed keeps null, "not
known", until `search index --rebuild` reads a text store written with the lists.

Revision `0007` adds `content.changes.same_letters` and `corrected_by`, what kind of edit a change
is, and revision `0008` adds `row_note`, the sentence naming the table rows a change moved, empty
when the record states none. All three are copied from the act index's row, and the sentence is
printed as stored, in the email and the feed. Each revision adds columns with constant defaults and
rewrites nothing. The loader skips an event whose payload digest has not moved, and these fields
move the act index alone, so a database loaded before the index carried them needs one
`load --rebuild`, which refills `content` and announces nothing. An image older than the database's
newest revision reports not ready, so undoing a deploy that ran one takes more than going back to
the older image: take a dump first.

`tick` needs `CHANGELOGS`, `CATALOGUE`, `LIVE_SINCE` and complete SMTP settings. `/healthz` says
the process is up; `/readyz` says the database answers, the schema is current and the shell
reads. Neither is meant to be proxied.

`search serve` is a second web process from the same image, with no account route, session,
form or mail. It answers `GET /search/v1/provisions?q=&act=&in_force_on=&limit=&cursor=`,
`GET /search/v1/changes?q=&act=&since=&limit=&cursor=` and
`GET /search/v1/text?act=&location=&version=&at=&offset=&max_chars=` (one provision's text,
paged; never more than one). `q` is 1 to 200 characters, `limit` 1 to 25 (default 10),
`max_chars` 1 to 50,000 (default 8,000), dates `YYYY-MM-DD`; anything else is a `422` whose
JSON body is one sentence and the disclaimer. Every answer carries `X-Robots-Tag: noindex`; a
successful API answer carries `Cache-Control: public, max-age=300`, because no answer depends on
who asked, and every other answer `private, no-store`. Each client address (`CLIENT_IP_HEADER`)
may ask 60 times a minute; beyond that the answer is `429` with `Retry-After`. Each answered
search, not a text lookup, appends one row to `search.queries`: the day, the surface
(`site` for the page, `mcp` when the request carries `X-Emendrix-Surface: mcp`, else `api`), the
kind, the query
normalised (NFKC, case-folded, whitespace collapsed, cut at 200) and the number of results on
the page served. No address, account or other header is kept, and a log that fails never fails
the search.

The search process also answers `POST /internal/v1/usage`, where the MCP server adds its usage
counts (`{"rows": [...]}`, at most 500 rows, each a `day`, `surface` `mcp`, `kind` `tool` or
`client`, a `name` of 1 to 40 of `a-z0-9._-`, an `outcome` of `answered`, `empty`, `error` or
`limited`, and a `count` of 1 to 100,000), answered `204`, a bad batch `422`. It is for the MCP
server alone: no proxy may route it, a request carrying `CLIENT_IP_HEADER` is refused with `403`,
and it is not counted against the per-address window. `GET /usage/` shows the counts, per week
for 26 weeks and per tool for 28 days, `noindex` and with no script, and counts against the
window. [`docs/search.md`](../../docs/search.md) §"MCP usage counts" is what is counted and what
never is. It may connect as a login role in `emendrix_search_reader`; that role cannot read
the migration ledger in `notify`, so its `/readyz` says the database answers and every `content`
and `search` table is there and usable (and the shell reads), rather than naming the revision.

## Three ways to deploy it

- **The compose profile.** `deploy/compose.yaml` runs a Postgres, the web process, the search
  process and a job container under the profile `accounts`, with nginx routing `/account/` and `/u/`
  to the first and `/search` and `/search/v1/` to the second, and the cron lines in its header and
  above the `search` service. Without the profile, the deployment runs exactly as it does without
  the service. [`docs/accounts.md`](../../docs/accounts.md) §"Self-hosting with compose" walks it.
- **Any container platform.** One long-running `serve` behind a proxy that routes only
  `/account/` and `/u/` to it and sets the client-address header; `tick` every five minutes,
  `retention` and the backup nightly, and `status --email` daily as scheduled jobs; for search,
  a long-running `search serve` behind the same proxy for `/search` and `/search/v1/`, and
  `search index` hourly as a job that mounts the text store read-only; a PostgreSQL 17 with
  pgvector 0.7.0 or later, which the service owns four schemas in. The image
  holds no state, host or key.
- **None.** The site, the feeds, the JSON API and the MCP server need nothing from it; without it
  the MCP server's search tools and `provision_text` answer `unavailable`. Build the site without
  `--accounts` and `--search` and nothing links to it.

## Quick start against a local Postgres

```bash
docker run -d --name svc-db -p 5432:5432 -e POSTGRES_PASSWORD=local pgvector/pgvector:pg17
uv run emendrix site build --out /tmp/site --changelogs <changelogs> --site-url https://example.org --accounts

export EMENDRIX_SERVICE_DATABASE_URL=postgresql+psycopg://postgres:local@localhost:5432/postgres
export EMENDRIX_SERVICE_SITE_URL=https://example.org
export EMENDRIX_SERVICE_ALLOWED_HOSTS=localhost:8000
export EMENDRIX_SERVICE_SECRET_KEY="$(openssl rand -base64 32)"
export EMENDRIX_SERVICE_CHANGELOGS=<changelogs>
export EMENDRIX_SERVICE_CATALOGUE=/tmp/site/api/v1/catalogue.json
export EMENDRIX_SERVICE_SHELL=/tmp/site/account-shell.html
export EMENDRIX_SERVICE_PRIVACY_NOTICE=docs/privacy-notice.template.html

uv run emendrix-service migrate
uv run emendrix-service load
uv run emendrix-service status
uv run emendrix-service serve          # then open http://localhost:8000/account/signin
```

Without SMTP settings nothing is sent: every email waits in `app.outbox`, a sign-in link among
them, and its links are built on `SITE_URL`. The session cookie is `__Host-` and `Secure`, which
a browser accepts on `localhost` but on no other plain-http host. The template stands in for a
notice here only; a real deployment fills it in.

## Tests

The member's tests run in the root suite (`uv run pytest`) and start one `pgvector/pgvector:pg17`
container per session through Docker; `EMENDRIX_SERVICE_TEST_DATABASE_URL` points them at a server
instead. Without either they fail, naming both. They never send mail or reach the internet: mail
goes to a recording double, the backup upload is tested against an SFTP server inside the test
process on `127.0.0.1`, and search runs against a deterministic fake embedder
(`search/fake.py`) or an `httpx.MockTransport`. A figure a test computes over the fake embedder
measures nothing and is never published.
