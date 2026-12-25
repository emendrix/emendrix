# Roadmap

Everything that did not fit inside the v0.1 caps, in rough priority order. Start at
[`../README.md`](../README.md) for what ships today, and [`../CHANGELOG.md`](../CHANGELOG.md) for
what the current release does and does not do.

1. **"What did this act require on date D?"**, the two-clock query. The system already knows what
   changed between any two points; this turns that into the question people actually ask.
2. **A second corpus adapter**, the proof that the core is generic. The seam is exercised today by
   a deliberately alien `ToyCorpusAdapter` that is not law at all, which keeps the protocol honest
   but proves nothing about a second real corpus.
3. **Notification integrations.** Email ships: the optional account service
   ([`./accounts.md`](./accounts.md)) sends instant, daily or weekly alerts for watched acts and
   provisions. Webhooks, a bot, presets of provisions and watching an amending act remain.
4. **An MCP server** ships with the reference deployment, at `/mcp` beside the site (see
   [`./api.md`](./api.md) §"MCP server"): read-only, keyless, handing a model the stored record
   with the file each fact came from. A survey of EU-law MCP servers on 2026-10-08 found one paid
   server with a change-tracking tool and none publishing its accuracy or a flag for when its
   sources disagree. A second survey, on 2026-12-04, found that several servers now offer diffs
   or point-in-time text over EU law, which corrects the first finding; none of them was found
   to publish a measured accuracy figure or to flag when its sources disagree. Since that date
   the server is `0.5.0`: each client address may send 120 requests a minute, and it counts its
   answers per day by tool and client name, and the other requests it refuses by method name,
   with no address, as `/privacy/` says. `0.5.0` adds `changes_to` (up to 500 provisions or acts
   checked in one call, with a watermark to resume from), `resolve_citation`, `amending_act` and
   `text_dates`, a certainty level on every row, three prompts and a Claude Code plugin; the
   version moves on the registry once an image built from it serves the card. Since 2026-12-05
   the source is `0.6.0`, whose "since a date" compares the consolidation date a version id
   carries rather than when the record stored it, and whose prompt errors say what was wrong.
   Later the same day it became `0.7.0`: tool descriptions state what a tool takes and returns
   and leave how to relay an answer to the instructions, `tools/list` is 15% smaller, `get_event`
   pages 15 rows with the corroboration on the first page only, and the usage counts are posted
   every minute and at a clean shutdown. Since 2026-12-24 the source is `0.8.0`, which answers a
   provision the newest stored version marks as deleted with the act that deleted it and the
   version holding its last text, where they are known. Since 2026-12-25 it is `0.9.0`, whose
   change rows carry `row_note`, the computed sentence naming the table rows a change moved; it is
   live, and in the MCP Registry, since the same day.
5. **Impact filtering**: "here is my situation, tell me what changed *for me*". It is a filter over
   a verified delta rather than a standalone claim about the world, which is the only order in
   which it is worth having: it goes on top of a measured foundation, never underneath one.
6. **Sector lenses.** The chemicals lens ships: the rows of the substance tables of eight acts are
   read as keyed table entries, every change to them is diffed row by row, and each CAS and EC
   number an entry prints has a page, an API file, an MCP answer and a watch item
   ([`./limitations.md`](./limitations.md) §"Substance tables" is its scope). What remains is
   entry-level corroboration as a signal that can mark a change disputed, which would read the
   consolidation's own list of amending acts rather than the acts a change names; lookup by a
   REACH Annex XVII entry number or a Cosmetics reference number; and lenses on other kinds of
   table, since the survey of 2026-10-16 looked only for tables printing CAS, EC or CLP Index
   numbers.
