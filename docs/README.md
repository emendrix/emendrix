# Documentation

Reference material for emendrix, split by question. [`../README.md`](../README.md) is the
operator's entry point: install it, run it, configure it, deploy it. Everything here is the
methodology behind what it prints.

| File | Answers |
|---|---|
| [`architecture.md`](./architecture.md) | How the code is layered, what the `CorpusAdapter` seam is, how the structural diff works, and why a graph framework assembles a near-linear pipeline |
| [`pipeline.md`](./pipeline.md) | Each stage of `WATCH → FETCH → DELTA → CORROBORATE → EXPLAIN → GATE → EMIT` in loop order, the model's narrow mandate, the citation gate, and how to run the whole thing |
| [`evaluation.md`](./evaluation.md) | Three-way corroboration, the labelled corpus, what each published number means and what it does not, the judge, and the hand reviews behind the sign-offs |
| [`output-format.md`](./output-format.md) | The output git repository, the Markdown shape, the versioned JSON schema, the twin map, and every cap that can truncate a quote |
| [`api.md`](./api.md) | The JSON API: where each file lives, what its dates, signals and dispute reasons mean, how corrections show, how to poll, how the reference deployment serves it, and how to watch one provision from CI |
| [`text-store.md`](./text-store.md) | The text store: the verbatim text of every stored version, kept beside the changelogs for computation and never published whole; its layout, byte rules, states, location settings and the `texts build` and `texts show` commands |
| [`mcp-discovery.md`](./mcp-discovery.md) | How a machine finds the MCP server and the record: the server card, the two well-known catalogs, the registry entry and how to publish it, every surface to amend when the server changes, and the dated conventions they follow |
| [`site.md`](./site.md) | What `emendrix site build` writes: the pages, the substance pages, the twin pages, the Atom feeds, the search indexes and the discovery files |
| [`search.md`](./search.md) | Search beside the pipeline: what it searches, how a query is ranked and what `exact`, `keyword` and `similar` mean, what it stores and for how long, the guardrails that keep it off search engines, the proxies that measure it and what each does not mean, and running it yourself |
| [`accounts.md`](./accounts.md) | The optional account service: email alerts for watched provisions, what it holds and for how long, what an operator owes its readers, the security checklist, backups and self-hosting; [`privacy-notice.template.html`](./privacy-notice.template.html) is the notice an operator fills in |
| [`limitations.md`](./limitations.md) | The failure modes, the counted gaps of the substance tables, what a textual twin does and does not say, what the text store does not do, what a search result does not say, and where the release's own limitations are enumerated |
| [`roadmap.md`](./roadmap.md) | What did not fit inside the v0.1 caps |
| [`explainers/`](./explainers/) | Hand-written HTML walkthroughs of the shipped code, each one stating the revision it describes |

The published metrics table lives in [`../README.md`](../README.md), generated from the newest
committed report by `uv run emendrix eval publish-readme`. There is one of it, in one place, and
nothing here retypes a number from it.

**Not legal advice.** emendrix produces engineering assistance: a machine-computed description of
textual differences between published versions of legal acts. Nothing in this directory, and
nothing the tool emits, is a substitute for reading the official consolidated text on
[EUR-Lex](https://eur-lex.europa.eu/) or for professional legal counsel.
