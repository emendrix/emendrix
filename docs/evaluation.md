# Evaluation: what is measured, and what each number does not mean

The three-way corroboration the deterministic figures are scored against, the labelled corpus that
supplies its own ground truth, and how the model layer is measured without blurring citation
validity into explanation quality. The published table itself lives in
[`../README.md`](../README.md), generated from a committed report; this file is the reading of it.

## Corroboration: three answers to the same question

The diff is not the only thing that knows which provisions changed, and that is the point.
`emendrix.corroborate` merges it with two signals derived completely independently of it:

- **The corpus's own modification metadata.** The Publications Office publishes, in each act's
  branch notice, provision-level coordinates for every amendment ever made to it: 88 annotations
  for the AI Act's Digital Omnibus amendment, 391 for REACH. `emendrix.eu.modmeta` reads them.
  Their role codes have **no published English labels**, so the readings (`R` = replace, `J` =
  insert, `DEL` and `A` = delete, and two rarer ones) are empirical and documented as such in
  `eu/mod_roles.py`, with the counts they were established from.
- **The amending act's own instructions.** *"in Article 1(2), point (g) is replaced by the
  following:"* is a machine-readable order, and `emendrix.eu.instructions` reads it out of the
  markup rather than out of flattened prose, which is what recovers the identifiers EU drafting
  omits when it writes *"the following Article is inserted:"* without a number.

Both are **capabilities of the EU adapter, not part of the seam**: they hand the corroborator plain
`core.SignalReport`s, so `emendrix.corroborate` contains no legal vocabulary at all and runs on the
toy corpus unchanged.

Four rules govern the merge, and the first two are the reason the numbers are worth anything:

- **A signal that could not be computed is `UNAVAILABLE`, not dissent.** A corpus that publishes no
  amendment metadata is not disagreeing with the diff, and neither is a corpus that published
  none *for this pair of versions*: a window nobody annotated carries no reference set, so there
  is nothing for the diff to contradict. The second half of that rule was true of the vocabulary
  from the start and false of the EU adapter until 2026-08-12, which is why the disputed rate
  published before that date answers a different question. Where the corpus did annotate the
  window, a unit missing from the annotations is a real disagreement and still ships `disputed`.
  The instruction parse has followed the same rule since 2026-10-08: an amending act read whole
  that claims nothing in the consolidation's window is `UNAVAILABLE` there, not silent.
- **Disagreement ships.** A unit the metadata names and the diff missed is appended to the delta as
  a change with a location, a kind and *no text*, since the diff is the only signal that carries
  text, and marked `disputed`. Nothing is dropped and nothing is merged away. A unit only the
  instruction parse names, which neither the diff nor the metadata names, is not appended as a
  change since 2026-10-08: it is published by name in the report as `instruction_only_units`,
  because one textless signal naming a unit nobody else names is not evidence of a change in
  that consolidation. Every disputed change carries a `dispute_reason` saying which signal
  disagreed and how, and the report counts them by reason.
- **The unit is where signals are compared.** The two location vocabularies agree on the article or
  annex and not always below it, so an annotation on `AR 5 PA 1 ALN 1 PTA (bb)` is a claim about
  `AR 5`; inserting a point *into* Article 5 is a modification of it, not an insertion of it.
  Since 2026-10-08 the metadata's location codes are read as the units the markup names before
  they are compared: a legacy Arabic annex number is the markup's Roman one (`AN 4` is `AN IV`),
  a dotted article is the article it sits in (`AR 3.1` is `AR 3`), and a key naming a part,
  chapter, title or recital is never claimed as a unit.
- **A division confirms and never adds.** Since 2026-12-24 a part, title, chapter or section the
  metadata names, and since 2026-12-25 one an amending act's clause names, is looked up in the
  act's own structure, and a changed article inside it counts as named. The articles in it whose
  text did not change are listed as `group_only_units` and are not changes. A unit confirmed only
  that way is left out of both sides of every pairing.

On the AI Act's Digital Omnibus amendment all three signals name the same 45 units and classify
every one of them the same way: precision, recall and F1 of 1.000 on all three pairings, zero
disputes. On the MDR's one-year postponement, the same. On REACH 2008 → 2009 they disagree loudly,
the diff finds 45 changed units and the metadata names 8, and the disagreement is *correct*: the
CLP Regulation ordered one word replaced "throughout the text", and the corpus annotates such a
blanket amendment once without enumerating where it lands. That transition ships 32 disputed
changes rather than leaving any of them out, which is the whole argument for publishing the
disagreements. Until 2026-12-24 it read 40 units and 32 disputed changes: the CLP Regulation also
deleted Title XI, and its Articles 112 to 116 were read as living text because the document still
prints them between deletion marks. The five are `DELETED` changes since. The two readings compare
different texts and are not comparable. Later the same day the metadata's `TIT XI` began to confirm
the five articles under it, so the pair ships 32 disputed changes of 45 where it shipped 37, every
one of them an article or annex no annotation names. The pairing then leaves the five out of both
sides: 40 units against 8, precision 0.200, where it read 45 against 8, 0.178. That is a smaller
denominator, not a closer agreement, and the two are not comparable. Until 2026-10-08 the metadata
side read 9 units and the transition 33 disputed changes: the ninth was `TIT XI` itself, a title,
shipped as a textless change no diff could key.

## Measured, on a corpus that supplies its own labels

The claim that the diff finds the right provisions is not a sentence in a README; it is a
number anybody can recompute. `emendrix.eval_` generates a labelled corpus from the four acts'
own CELLAR notices: **18 transitions**, all of the AI Act and the MDR, a documented ten-transition
sample of REACH, and the DSA as a member with nothing yet to compare. It commits every document it
scores and runs the shipped pipeline over them offline.

Every number in the published table is read out of the newest committed report by
`uv run emendrix eval publish-readme`, and a test regenerates the section and fails on any
difference, so a figure there cannot drift from the run that produced it, and cannot be quoted
without the sentence that says what it does not mean.

**The table itself is in [`../README.md`](../README.md)**, between the `emendrix:metrics` sentinel
comments. It is generated, and there is one of it: a second copy here would be a hand-typed number
with nothing regenerating it, which is the failure this project exists to avoid.

Corpus coverage is **18 of the 70 transitions the four acts offer**, and in the reports of
2026-10-08, 2026-12-24, 2026-12-25 and 2026-12-26 98 changes ship, 2 of them marked `disputed`,
both because the metadata of a window it did annotate does not name a unit the diff found. The
reports of 2026-09-04 and 2026-09-19 read 13 of 101 and 12 of 100; why those figures and these
answer different questions is below.

What those numbers do *not* mean is written into the report itself, in fixed text that does not
soften when a result is flattering. The short version: precision is dragged down by a named class
where the *reference set* is the silent one, a blanket amendment CELLAR annotates once. Until
2026-10-08 a second class sat beside it, one act whose annexes the notices number in Arabic and
the markup in Roman; that was a difference of notation, and it is read as one unit now. A third class,
the corrigendum consolidation, does not enter the pairing at all: nobody annotated its window,
so there is no reference set to score against and the transition contributes neither units nor a
score. Until 2026-08-12 it was scored as a reference set that contradicted every unit the diff
found, and **the localisation and disputed figures before and after that date are not
comparable**, because one is computed over a denominator the other does not have. The disputed
figure moved again on 2026-09-04, when an amending article's own heading stopped being read as
the provision its instruction points at, and the two readings are not comparable either: three of
the changes counted before that date existed only because a claim named the amending act's own
article number, so the denominator differs, and the third signal now reads the amended act's
article numbers where it read the amending act's. Those transitions all stay in the corpus, their
disagreements are printed verbatim, and the units only the diff found are counted as their own
class rather than as errors.

**Three rules came into force on 2026-10-08, and they do not move the same figures.** None of them
is the pipeline getting better; each makes a signal say less when it knows less, and none makes a
signal agree where it disagrees.

- *A silent instruction parse is unavailable.* Six REACH windows each shipped one change disputed
  by an instruction parse that read its amending act and claimed nothing there. That rule moves the
  disputed figure (12 of 100 to 6 of 100, the same rows under a narrower question) and both
  instruction pairings, which from that date until 2026-12-25 were computed over the 7 transitions
  where the parse claimed something instead of 13, and read 1.000 over a smaller denominator. The
  parse is still *read* on 13 of 18 transitions, and the report's coverage line still says so.
  Localisation and classification never consult the parse and do not move under it.
- *A unit only the instruction parse names moves to the report.* No such unit exists in the
  committed corpus, so this rule moves no eval figure at all: `instruction_only_units` reads 0. It
  moves the published changelogs, where such rows were common.
- *The metadata's codes are read as the units the markup names.* This is the one that moves
  localisation, because it re-keys the reference set that pairing reads. REACH's `AN 4` and `AN 5`
  are counted as the `AN IV` and `AN V` the diff always found, so over the same 17 transitions and
  83 diff units localisation reads P 0.976 / R 1.000 / F1 0.988, macro 0.974, where it read
  P 0.952 / R 0.975 / F1 0.963, macro 0.915; classification is over 81 units where it was 79,
  still 1.000; and the disputed figure reads 2 of 98 where it read 6 of 100, because four
  disputed changes cleared: the textless `AN 4` and `AN 5` rows, which were the same annexes
  under a second spelling and are no longer rows at all, and the `AN IV` and `AN V` the diff
  found, which all three signals now name. The earlier statement in this file, that
  corrections to the corroboration leave localisation alone, held for every correction to the
  instruction parse and stops holding here: this one changes the metadata side.

Every figure before and after that date is published under its own date
(`reports/eval/2026-09-19-20d3761.md` and `reports/eval/2026-10-08-dfe620a.md`), and neither set is
adjusted for the other. The committed floors under localisation moved to the new figures with the
reason in their comment. The flagship does not move: 45 changes, 0 disputed, 42 touched units,
F1 1.000.

**Deleted text left the parse on 2026-12-24, and the parser counts on either side are not
comparable.** A consolidation still prints what an amending act deleted, between marks that say so,
and until that date the parser counted it as law. Over the same 67 documents the report reads 5 292
units where it read 5 382, 82 013 located nodes where it read 82 687, and 7 553 flattened containers
where it read 7 733. Nine REACH transitions count 5 fewer unchanged units each, which are the
Articles 112 to 116 deleted before both of their versions. 7 071 marked passages were cut, and no
mark was unreadable. The counts fell because less text is read, and the documents are the same.

No rate moved: localisation, both instruction pairings, classification, the disputed figure and
the flagship read in `reports/eval/2026-12-24-4f90ed3.md` as they do in
`reports/eval/2026-10-08-dfe620a.md`, because in every corpus transition the deleted text was
either on both sides or a part of a unit that changes anyway. That is a fact about these 18
transitions and not about the rule. Over the published changelogs the same rule moves 244 of 467
entries, and [`../CHANGELOG.md`](../CHANGELOG.md) has the totals.

**Seven more readings came in on 2026-12-24, and none of them moves a figure of this corpus.** The
first five are about the metadata's location codes, the last two about the amending act's prose:

- *A longer code is the article it names.* `CHA III AR 15` is `AR 15`.
- *A range is every article it covers.* `AR 495i-495v` is read from the act's own order, not from
  the numbers, and is a claim on each article.
- *A division is a group.* `CHA III` confirms the changed articles inside it and adds none.
- *The role `A` means deleted.* It reads like "add". Over the watched acts it covers a whole article
  73 times, and all 73 are deleted at that version.
- *A Latin suffix is a letter.* `AR 22 BI` is Article 22a, when the text holds one.
- *A range in an amending act's prose is every article it covers*, and an article that is one
  instruction inserts every provision it quotes.
- *A list under a numbered paragraph is read*, when that paragraph's opening says "is amended as
  follows".

Those are gaps in our reading that closed. A lower disputed count under them says that fewer
sources were misread as silent. It says nothing about how often the comparison is right, and a
count before and a count after answer different questions and are **not comparable**.

What keeps the score honest is what a group is not allowed to do. It agrees with whatever it holds,
so scoring it would raise the agreement by construction. A unit the metadata names only through a
group is therefore left out of both sides of the pairings and out of the classification, and
counted as `group_confirmed_units`; a transition where every unit is confirmed that way is scored
nowhere rather than as 1.000. A range and a lettered article are scored, because the source names
the article.

In the report of 2026-12-24 both group counts read 0, because no annotation and no instruction
scored in the 18 transitions names a range, a division or a lettered article. So this corpus does
not test these rules; the tests over the pinned acts in `tests/fixtures/eu/places/` do. One thing
did change in it: two annotations of REACH's Annex XVII carry the role `A` and read `DELETED` where
they read `INSERTED`. Both sit below the annex, so the unit is modified either way.

**More of an amending act's own clauses is read since 2026-12-25, and both instruction pairings
answer over a different set of transitions.** The readings that came in:

- *Every member of a list is claimed.* "Articles 30, 31 and 32" was read as Article 30.
- *An article number keeps all its letters.* `AR 325ae` was read as `AR 325a`, another article.
- *An annex amended through the amending act's own annex is claimed.* "Annex I is amended in
  accordance with Annex I to this Regulation" modifies the first of the two, and the amending act's
  own annex is never a target.
- *A whole new annex is an insertion*, under the number the clause or the own annex gives it.
- *Deleting something inside a provision modifies the provision.* Only "Annex VI is deleted" deletes
  an annex.
- *Words inside a quotation are not targets.* In "the words 'Article 12' are replaced", Article 12 is
  not changed.
- *A division is a group here too.* It confirms a changed article inside it and adds none.
- *An article a replacement quotes and does not name is claimed with no kind.*
- *Two paragraphs that each give an instruction are read apart.*
- *A deferral of dates is read in full or dates nothing.*

One of them reaches this corpus. In six REACH transitions the amending act has one clause, which
points at its own annex. Until that date the clause was unread, the parse claimed nothing there,
and by the rule of 2026-10-08 the transition was in neither instruction pairing. It claims one
annex in each of them now. `reports/eval/2026-12-25-cf88efb.md` therefore computes both pairings
over 13 transitions and 72 units where `reports/eval/2026-12-24-4f90ed3.md` computed them over 7
and 66, and counts 0 unread instructions where that report counted 6. Precision, recall and F1 read
1.000 in both reports. **The two are not comparable**: 7 transitions and 13 are different
denominators, and until that date the parse had no reading of the six that joined. The 1.000 says
that the clauses read in these 13 transitions name the units the diff found. It says nothing about
the clauses that are still not read, which [`./limitations.md`](./limitations.md) lists.

Nothing else in the report moved: localisation, classification, the disputed figure (2 of 98), the
parser counts, the flagship and the whole model layer read as they did, no prompt changed, and
`human review` stays `pending`.

**Table entries are in none of these figures.** The keyed diff of substance-table rows that rides
on a change as `table_entries` has no labelled set to be scored against: the corpus metadata
annotates an annex, never a row, so no reference exists for which rows an amendment moved. Every
figure above is computed from the provision trees' nodes and the three signals, which the rows
do not touch, so none of them moved when the rows began to be read on 2026-10-16. The one
measurement of the entry diff is a cross-check against the tables the amending acts print,
taken once on 2026-10-16 by `scripts/validation/substance_crosscheck.py` and committed as
`scripts/validation/results/substance-crosscheck-2026-10-16.txt`: 6977 of 7500 keys (0.930)
printed or named by an amending act the change names, about keys and not row content.
[`./limitations.md`](./limitations.md) §"Substance tables" says what it does and does not mean;
it is a dated measurement, not a signal, and marks no change disputed.

```bash
uv run emendrix eval run --fixture-dir tests/fixtures/eu   # offline, what CI runs on every push
uv run emendrix eval publish-readme                        # regenerate the published table
uv run emendrix eval sample-digest                         # identify the faithfulness sample
uv run emendrix eval build-corpus                          # re-select and re-pin (network)
uv run emendrix eval build-subset                          # then this
```

The last two are a pair and run in that order. `build-corpus` writes `explain_subset: null`, and
`build-subset` is what fills it back in; stopping after the first leaves the model layer with no
pinned subset to measure over. `build-corpus` also stamps `built_on` from the clock, so
reproducing the committed `corpus.json` byte for byte takes
`--no-fetch --built-on 2026-08-06`, the date already in the file.

[`../src/emendrix/eval_/thresholds.py`](../src/emendrix/eval_/thresholds.py) commits a floor under
each headline number and CI fails when one is breached. A measured number may rise silently; it may
never fall.

## Measuring the model layer: grounding first, faithfulness separately

The last three rows of the table are a different exercise, and the discipline that keeps them
worth anything is that they are three rows and not one. Blurring citation validity into
explanation quality would produce a single flattering number and destroy the meaning of both.

They are measured over a **pinned explanation subset**: every explainable change of the flagship
AI Act transition (45) plus ten more sampled evenly across the other transitions, 55 changes in
all, chosen by a rule in `eval_/subset.py` and committed into `corpus.json` as explicit unit
locations, so a change that stops appearing in a delta shows up as a *named missing unit* rather
than as a quietly smaller denominator. The subset is small because each change in it is one
recorded exchange with a provider, committed under `tests/cassettes-eval/` and replayed offline.

- **Citation grounding** is a property of the deterministic gate: the share of changes whose
  first explanation cited only keys it had been offered. It is computed by running the *shipped*
  path, explain → gate → revise → settle, through `graph.stages`, over the subset, so the
  retry policy being measured is the retry policy that ships.
- **Faithfulness** is judged, not computed. Twenty triples are sampled (evenly, seedlessly) and
  each is shown to a different and stronger model (`openrouter:openai/gpt-5.6-sol`, against the
  explainer's Sonnet 5) as three strings: the before text, the after text and the sentences that
  shipped, plus the enclosing provision when the prompt carried one. No signals, no metadata, no
  change type, so the judge is answering the question actually being asked. It is *not* an
  independent check: both models read the same public English, and shared blind spots survive a
  change of vendor. The committed judgements were taken under this cross-vendor pair, and
  the report names whichever pair produced the number it prints.
  The genuinely independent one is a person, so every run also writes
  `reports/faithfulness-review-<date>.md`, the same twenty triples as an unticked checklist,
  and the report says `human review: pending` until somebody does it. Nothing in emendrix ticks
  a box on its own behalf.

**Both are measured over one recording, made on 2026-08-12 against the pinned models**, and every
committed cassette says `"synthetic": false`. Grounding is a fact about the deterministic gate on
that recording: 55 of 55 first answers cited only keys they had been offered, so the gate never
asked for a revision and never had to quote a provision itself. Every change of the subset reaches
the model, because no edit of theirs lies past the character cap; the stage refuses a prompt that
would hide one, and the report counts that case whether it fires or not.

The faithfulness rate is published as measured and it is the weakest number in the table twice
over. It is a judge's opinion rather than a computation, and it is an opinion at n = 20: the
judge marked 16 of the twenty sampled triples faithful, so the table reads 0.800. Read that as
what one model said about another model's sentences and not as a measurement of correctness.
The report of 2026-09-19 reads 15 of 20 (0.750). On that date the parser began storing an
annex's subject as its heading, which moved three subset prompts and one judged triple, and the
judge failed the re-recorded Annex I explanation of the Medical Devices Regulation. That is one
verdict on new prose at n = 20, not a decline, and the 0.800 stays a reading of the recording it
describes.

**That 0.800 is not the 0.850 of the recording before it declining.** The two are different
recordings of different prompts. On 2026-08-12 stored verbatim text stopped running words together
where the markup opened a block, which changed every prompt the explainer was sent and every text
the judge was shown, so the whole set was recorded again. The deterministic layer did not move by
a byte across that fix. A model-layer figure that moves under it moves because the model was given
better-formed evidence, which is a change of input rather than an improvement or a regression of a
measurement, and at n = 20 one entry is worth 0.05. Both rates are published under their own
dates and neither is adjusted for the other.

### The hand reviews

Twenty triples were read by hand on 2026-08-09, and that number is worth more than the
rate. The reviewer marked **18 of 20 faithful, 0.900**, against the judge's 0.850 on the same
sample. Both are published, and neither is folded into the other: the human number is the one with
no model in it. `reports/faithfulness-review-2026-08-10.md` is the ticked sheet, with a
one-sentence reason on each of the two failures. A sheet is named for the run date it was
generated for rather than the day it was read, and the two dates differ there because the sheets of
the two readings before it already hold their own names and a ticked sheet is never overwritten. A
fourth reading on 2026-08-11 came out at the same 18 of 20 over a sample that had moved by one
triple (`reports/faithfulness-review-2026-08-11.md`, signed off in
`reports/faithfulness-signoff-2026-08-11.json`).

**The recording of 2026-08-12 was read by hand on 2026-08-13: 17 of 20 faithful, 0.850**, against
the judge's 0.800 on the same sample. The ticked sheet is
`reports/faithfulness-review-2026-08-12.md`, transcribed into
`reports/faithfulness-signoff-2026-08-12.json`, with a one-sentence reason on each of the three
failures. It asks the same question as the reading of 2026-08-11, over a sample that had moved
twice on 2026-08-12: first `32017R0745@20170505 AR 2`, entry 18 of it, lost a dispute note when
the definition of `disputed` was corrected; then stored text stopped running words together across
block boundaries, which moved every prompt in the subset. The sign-off's digest stopped matching
on its own each time and the published line reverted with it, so all twenty were owed again even
where some carried sentences that resembled ones already read: a verdict is written against a
sample rather than against a triple. All three failures were also flagged by the judge.

**That 0.850 is not the 0.900 of the reading before it declining.** They are two readings of two
recordings of different prompts, not one number moving, and at n = 20 a single entry is worth
0.05. Both are published under their own dates and neither is adjusted for the other. Nothing here
re-scores a verdict a reviewer wrote, and nothing here ticks a sheet.

**That 0.900 is not the 0.750 of the reading before it improved.** Two things moved between those
two readings, and neither of them is the model getting better at its job. The question widened on
2026-08-09 to ask whether every sentence follows from *the evidence the writer was given*, which
includes the deterministic-facts header the prompt opens with; and the character cap rose far
enough that all but one entry of the sample shows whole provisions on both sides. A comparison
against 0.750 is not like for like. The earlier verdicts stand exactly as recorded, against the
question they answered, and are never re-scored under this one.

The single most useful thing that reading produced is a measurement of the widening rather than a
verdict: **no entry on that sample rests a coordinate on the header alone.** At the raised cap
every coordinate a sentence names is also readable in the shown text, so every tick is one the
narrower question would have produced too, and widening the evidence base changed no verdict on
that sample.

The two readers disagree on exactly one entry, the AI Act's `AR 76`, and there the judge was
the stricter one: it failed a sentence the reviewer ticked, on a misreading of the pipeline's own
coordinate notation. The reading of 2026-08-13 came out the same way, one entry apart and again
on `AR 76`, with the judge again the stricter reader. That reverses the pattern of the two
earliest readings, where every disagreement went the other way and the judge was lenient in all of
them (`reports/faithfulness-review-2026-08-08.md` and `reports/faithfulness-review-2026-08-09.md`,
scored in `reports/judge-benchmark-2026-08-08.md` and `reports/judge-benchmark-2026-08-09.md`).
Five readings in, what this project can honestly say about a judge of its own choosing is that it
disagrees with a person on between one and five entries in twenty and that the direction of the
disagreement is not stable, which is why the human number is published beside the judged one
rather than instead of it.

Each review is published through `reports/faithfulness-signoff-<date>.json`, a committed file a
person writes: the summary line, and their verdict on each of the twenty triples. One file per
sheet, and they accumulate, because an older review is the label set the judge benchmark scores
against. A report publishes the newest of them, and only while a digest over the exact sample it
reviewed still matches: re-recording a cassette, re-pinning the subset or a change ceasing to reach
the model at all sends the published string back to `pending` on its own, which is what the most
recent re-record did to the review before this one, and what widening the evidence base did to the
one before that, since the header the worksheet quotes is part of the digest. There is no override.
That is where the published string stands as of the report of 2026-09-04: re-recording four of
the subset's prompts on 2026-09-01 moved the sample the sign-off of 2026-08-13 was written
against, so the review lapsed on its own and twenty triples are owed a reading before any
hand-reviewed rate is published again. That reading of 17 of 20 stands as a reading of the
sample it covered, the judged rate beside it is unchanged at 0.800, and no sheet was ticked, no
sign-off back-dated and no verdict re-scored to avoid the lapse.
The same holds after the report of 2026-09-19, whose judged rate reads 0.750 and whose sample
digest moved again with the re-recorded Annex I triple, so `human review` stays `pending`. It holds
again after the report of 2026-10-08: REACH's 2008 `AN IV` stopped being disputed when the
metadata's annex numbers were read as the markup's, its prompt lost the line saying so and changed
key, and that one explanation and its one judgement were recorded again. The new judgement is
faithful, as the old one was, so the judged rate still reads 15 of 20 (0.750); the sample digest
moved, and `human review` stays `pending`. And it holds after the report of 2026-12-24. Four
prompts had shown the model deleted text as current, those of the AI Act's Article 10, Annex I and
Annex VIII and of Article 122 of the Medical Devices Regulation, and the four explanations and the
one judgement among them were recorded again. The judged rate reads 15 of 20 (0.750) with the same
five entries failing, over a sample whose digest moved. Citation validity counts 186 individual
keys where the recording before it offered 179, which is how many keys this prose cited and not a
rate. The report of 2026-12-26 reads 14 of 20 (0.700), over a recording in which eight explanations
and two judgements of the AI Act were made again because their prompts give another reason for an
unknown application date: the judge failed the new explanation of Article 60a, which is one verdict
on new prose and not a decline, the digest moved, and `human review` stays `pending`.
`uv run emendrix eval sample-digest` prints the digest and the entries the next review has to
cover.

```bash
uv run emendrix eval run                             # both layers; model layer replays offline
uv run emendrix eval judge-benchmark                 # score the judges against the hand review
uv run pytest -m "record and live" tests/eval        # re-record the subset (needs a key + budget)
```

The failure modes these numbers do not catch are in [`./limitations.md`](./limitations.md).
