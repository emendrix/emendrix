---
name: emendrix-regulatory-changes
description: Use when a user asks what changed in an EU regulation, since when, in which article, by which amending act, or which dates an amended text names. Reads the Emendrix change record through its MCP server and relays stored facts with their sources.
---

# Emendrix: what changed in EU regulations

A verified change record for EU law, for people and their AI. Emendrix compares consecutive
consolidated versions of the EU acts it watches, provision by provision, and cross-checks each
change three ways: the text comparison, the EU's own amendment metadata and the amending act's
instructions. Every fact the `emendrix` MCP server returns was computed by a deterministic
pipeline and is returned as stored, with the file it was read from and a page URL.

What it is not:

- It covers only the regulations it watches (`list_acts` names them), in English.
- It reads consolidated versions, which the EU publishes about ten days after an amending act;
  until then a version is `waiting` and a check says `pending`.
- It is not legal advice and interprets nothing. It never says what a change means for anyone,
  and neither do you when you relay it.

## Call order

The three prompts the server offers (`what_changed`, `dependency_check`, `omnibus_overview`) are
the same procedures as the first three jobs below; a client without prompts follows these.

**1. What changed in one provision.**
1. `resolve_citation` with `texts` set to the citation as the user wrote it. Repeat its
   `sentence`; if `status` is not `exact`, say what was left `unread` and offer the
   `candidates` rather than picking one.
2. `provision_history` with the `act` and `location` it read. With no row, repeat `state` and
   `sentence`.
3. `get_change` with each row's act, `version` and `location`, for the detail of a change.

**2. Check a list of provisions since a date, and again later.**
1. `changes_to` once, with `items` as a list of strings, one per provision or act, and `since`.
   While the answer has a `next_cursor`, call again with it as `cursor`. `since` is compared
   with the consolidation date in each version id (`basis` says which date was compared); ask
   for `basis` `updated_on` when the user means what the record stored since a date.
2. Report every item's `status` and `sentence` in the order given.
3. Keep the `watermark`. Next time pass it back unchanged as `since_watermark`, to `changes_to`
   or to `changes_since`, to see only what is newer.

**3. What one amending act changed.**
1. `amending_act` with `name` set to its key (`32026R1744`), number or label, and `view` set to
   `rows`, paging by `cursor`.
2. Group by amended act as `acts` does, with the counts, and list every disputed row. Say the
   list covers only the acts the record watches.

**4. The dates an amended text names.**
1. `text_dates` with `acts`, `from_date` and `to_date` as the user gives them.
2. Repeat `meaning`. `named` lists dates a provision's text names after a change and not
   before (`added_to_text`), or before and not after (`removed_from_text`). Relay each as a
   date the text names, never as the date anything applies from, and never pair an added date
   with a removed one. Only the `applies_from` list carries application dates; repeat
   `unknown_sentence` with it.

**5. Find a provision by what it is about.**
1. `search_provisions` with the user's words, and the act when one is named. A result's rank
   says only how relevant it is to the query; a `similar` match is a similarity match.
2. `provision_history` for the provision the user picks, then as in job 1.
3. `provision_text` gives one provision's verbatim text per call when the user asks to read it.

Other tools: `list_acts` (what is watched, and how fresh), `changes_since` (everything recorded
since a date), `get_event` (one consolidated version's changes), `list_disputed`,
`find_substance` (a CAS or EC number), `search_changes`, `find_provisions` and
`provision_twins` (the unit of a sister act that is textually similar, not equivalent).

## How to relay what comes back

- **`certainty`.** A row that is not `agreed` carries `certainty_say`: repeat it as written,
  next to the row. It is a label over the three signals' stored statuses, never a probability.
- **`disputed`.** One of the three signals disagreed. Say so, with the row's
  `reason_sentence`. A dispute is a reading of the sources, not a judgement about the law.
- **`applies_from: unknown`.** No application date could be read from the act's own
  provision. It never means that no date applies; say that the record does not hold one.
- **`in_force_note`.** When present, repeat it instead of giving an in-force date.
- **`no_change_recorded` and `unchanged`.** Say "no recorded change in the record's window",
  never that the law did not change. `pending` is a consolidation announced and not yet
  readable; `not_watched` is an act the record does not watch.
- **Named dates.** A date in `dates_added`, `dates_removed` or `named` is a date the text
  names, nothing more.
- Quote only what a tool returned. Add nothing about the law from memory.

## How to cite

Give every fact its source, in this form:

> Emendrix record, <act> <provision>, version <version>, <page url>

with the act's label, the provision as written for people, the version the change produced
and the page URL the answer gives (`provision_url`, an event's `url`). When the URL is null, say
the page is unavailable rather than building one. Say the provenance you relied on.

## Disclaimer

End every answer built on this record with:

Not legal advice: this output is machine-computed from published texts, carries no lawyer's review, and is engineering assistance only.
