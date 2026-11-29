# Search measured on 2026-11-29

Embedder: `embeddinggemma` at revision `914f7f89142e33e77833254d9c9b90c3cef7303b`. At most 500 questions per proxy.

Index: 86 acts, 593 versions, 7378 units and 14476 provision documents in the current versions; 0 current versions unreadable; 3705 stored changes, 208 without a change document; texts without a vector under this embedder: 0.

Every question and every expected answer comes from the corpus: a heading, a stored sentence, a published twin pair, a printed coordinate. None is a person's question and none was judged by hand, so these figures say how the ranking treats the corpus's own vocabulary, not whether a reader finds what they meant. Recall@k counts a question as answered when the expected unit is among the first k units listed, one per unit; MRR@10 averages one over the rank of that unit, zero beyond the tenth. The hybrid rows fuse both halves by reciprocal rank as the service does, without the step that lists a named coordinate first, which the coordinate proxy measures alone.

## P1 heading to provision

Asked: the unit's heading. Answer: that unit. 500 asked of 5211 candidates.

| Row | Asks with | n | recall@1 | recall@10 | MRR@10 |
|---|---|---|---|---|---|
| semantic | body without its heading | 500 | 0.780 | 0.994 | 0.868 |
| keyword | body only, heading not ranked | 500 | 0.830 | 0.970 | 0.887 |
| hybrid | both halves fused, as served | 500 | 0.916 | 0.996 | 0.948 |

Whether a provision's own body finds it when asked by its title; a proxy for asking in the provision's own vocabulary, not for a person's question. The semantic row is the honest one, because the body is embedded without its heading; the hybrid row is an upper bound, because its keyword half also matches the heading, which is the question.

- hybrid: an upper bound: its keyword half matches the heading, which is the question; some questions are longer than the 200 characters a served query is cut to, so no reader can ask them whole

Skipped:

- another unit of the act has the same heading: 353
- the heading has fewer than 3 words: 1814

## P2 explanation to provision

Asked: the change's first stored sentence, over every act. Answer: the unit the change touched. 500 asked of 3407 candidates.

| Row | Asks with | n | recall@1 | recall@10 | MRR@10 |
|---|---|---|---|---|---|
| semantic | body without its heading | 500 | 0.428 | 0.698 | 0.513 |
| keyword | body and heading | 500 | 0.054 | 0.102 | 0.069 |
| hybrid | both halves fused, as served | 500 | 0.428 | 0.720 | 0.523 |

Whether the model's description of a change finds the provision it describes; the description was written from that provision, so this is easier than a stranger's question.

- hybrid: some questions are longer than the 200 characters a served query is cut to, so no reader can ask them whole

Skipped:

- the change has no stored sentence other than a note: 70
- the unit is not in the act's current version: 20

## P3 twin to twin

Asked: the first 1,000 characters of a unit's text, within the sister act. Answer: the unit the published twin map pairs it with. 458 asked of 458 candidates.

| Row | Asks with | n | recall@1 | recall@10 | MRR@10 |
|---|---|---|---|---|---|
| semantic | body without its heading | 458 | 1.000 | 1.000 | 1.000 |
| keyword | body and heading | 458 | 0.517 | 0.633 | 0.547 |
| hybrid | both halves fused, as served | 458 | 0.943 | 1.000 | 0.965 |

Whether a provision finds its textual twin in the sister act; twins share most words, so keyword recall is expected to be high. Textually similar is all a twin means.

- hybrid: some questions are longer than the 200 characters a served query is cut to, so no reader can ask them whole

Skipped:

- the twins are identical: 178
- the twins differ only in numbering: 40

## P4 coordinate

Asked: the act's label, then the unit as the site prints it. Answer: that unit, named first by the resolver.

| n | resolved | rate |
|---|---|---|
| 500 | 500 | 1.000 |

Whether the coordinate forms the site prints resolve; a check of the resolver, not of ranking.

Nothing was skipped.

## Latency

1458 questions on the hybrid path: p50 79.100 ms, p95 234.300 ms; measured on the machine that ran it; each question's time includes the embedder round trip, both ranking halves and their fusion, not the details a served page reads.

---

Not legal advice: this output is machine-computed from published texts, carries no lawyer's review, and is engineering assistance only.
