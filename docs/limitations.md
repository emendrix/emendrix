# Known failure modes

Honesty rule 4: a tool that documents its own holes is more trustworthy than one that appears to
have none. These are the ones that would bite a real user, and none of them is a tuning problem.
Start at [`../README.md`](../README.md) for what emendrix does.

**The release's own limitations are enumerated in [`../CHANGELOG.md`](../CHANGELOG.md) under
"Known limitations", with the measurement behind each one.** That list is the authority on what
`0.1.0` cannot do, and it names limitations this file does not repeat. This file explains the
mechanisms: what breaks, why it breaks, and what a reader should watch for. Where the two describe
the same thing, the changelog is the fuller record and this file points at it rather than
restating its numbers.

**Renumbering is entirely unvalidated.** No renumbering occurred in any of the seven end-to-end
traces, and no CELLAR role code plausibly meaning "renumbered" exists in 540 observed annotations.
`RENUMBERED` is a change type the diff can produce and nothing has ever exercised. The ambition is
capped on purpose: emendrix reports a renumbering, it does not attempt to rewrite the
cross-references that break because of one.

**A deletion is read from the source's own marks, and a mark removes text and does nothing else.**
A consolidated document still prints what an amending act deleted, between two processing
instructions that name the deleting act. Until 2026-12-24 the parser dropped the instructions and
kept the text, so a repealed article was stored, compared and explained as if it were in force.
This file also said that whole-provision deletion had never been exercised, which was not true:
that day the published changelogs held 59 `DELETED` changes, and 179 more should have read so, 158
of them absent and 21 shown as another kind. Every marked passage is now cut before the tree is
built, so an article deleted whole is absent from the version that deletes it and the diff reports
it `DELETED`, with its last text as the before side.
What a reader should know about the rule:

- *A mark is not a signal.* It comes from the same file as the text the diff compares, so counting
  it would be hearing one witness twice. It never makes a change agreed or `disputed`.
- *Implicit deletions are cut too.* Some marks say the deletion is a consequence the amending act
  did not spell out, often a closing "and". The EU's own web page is uneven about them: read on
  2026-12-24, it prints 12 of the 19 distinct passages and leaves out 7. It also still prints four
  passages of the POPs Regulation's Annex I that the amending acts say in words are deleted, so
  that page does not settle what is in force.
- *A deleted part of a provision still in force is not listed.* It leaves the text and the
  provision reads `MODIFIED`; only whole articles and annexes are listed by name as deleted, so a
  question about a deleted paragraph is answered as "no such provision".
- *A deletion the metadata names only by its chapter or title is confirmed by that name*, since
  2026-12-24, when the name can be read as one division of the older text (the next paragraph says
  when it cannot). An entry published before that shows it `disputed` until `emendrix repair places`
  corrects it.
- *A mark that cannot be read cuts nothing and is counted* as `ParserCoverage.marks_unread`. None
  was found in the 541 versions the published changelogs named on 2026-12-24. The count is in the
  evaluation and not in the hosted poll's summary, so an unreadable mark in a later version would
  leave deleted text in place without an alert.
- *Changelogs published before that date show the old rows until they are repaired*, by `emendrix
  repair evidence`, one new commit per entry. The hosted record was repaired on 2026-12-24 and holds
  238 `DELETED` changes since. 62 changes there stay unexplained, because the character cap would
  leave a prompt two identical texts.

**The metadata names some changes by a code that is not a unit, and not every one of those can be
resolved.** Since 2026-10-08 the corpus metadata's location codes are read as the units the
Formex markup names before they are compared: a legacy annex number in Arabic (`AN 4`) is the
markup's Roman one (`AN IV`), by an explicit converter that refuses rather than guesses beyond
Annex L, and a dotted article (`AR 3.1`) is the article it sits in (`AR 3`). Until that date
REACH's `AN 4` and `AN 5` shipped as two textless units beside the `AN IV` and `AN V` the diff
found, all four `disputed`; that was a difference of notation, and the published entries written
before the date still carry it until they are repaired. A code naming a part, chapter, title,
section or recital (`PRT`, `CHA`, `TIT`, `TIS`, `SCT`, `SECTION`, `P`, `CONSID`, or a bare `AN`)
is not a unit of change at all, and is not appended as a textless change. A dotted annex code
(`AN I.7`) is not rewritten and still reads as its own unit.

Since 2026-12-24 such codes are read through the act's own structure, taken from the two versions
being compared. An article named inside a longer code (`CHA III AR 15`) is that article. A range
(`AR 495i-495v`) is every article the act holds between its two ends. An article with a Latin
suffix (`AR 22 BI`) is the lettered one, Article 22a, when the text holds it. A part, title,
chapter or section confirms a change found in an article it holds, and never adds one: "replaced"
can mean that only its heading was. Its other articles are listed by name in the entry's
corroboration report, as `group_only_units`.

Some consolidations close a title too early and print its later chapters beside it, as the CRR's
did from 2021-06-29 to 2025-01-01 with Title IV of Part Three. Since 2026-12-25 a chapter standing
directly in a part is read as the title's when its number is the next one after the title's last
chapter. A chapter that does not carry on the count stays where it is printed.

What stays a counted gap, and a changed article whose only annotation is one of these still ships
`disputed`:

- a code that names only a heading, a recital, a bare `AN`, or a division with no number or with a
  Latin suffix;
- a division the act prints more than once under that name, or not at all, or whose own heading
  could not be read;
- a range whose two ends are not both in the text, in that order;
- a Latin suffix naming an article the version does not hold. It is claimed as the article without
  the letter, as before, and counted.

**A label for the kind of edit is a reading of characters or of marks, not of effect.** Since
2026-12-25 a change says when both texts hold the same letters and digits (`same_letters`) and when
the consolidated text puts every new edit in it down to a corrigendum (`corrected_by`).

- *Neither says the edit does not matter.* A lost decimal point, or a hyphen typed for a minus
  sign, leaves the same letters and digits, and a corrigendum can change what a provision requires.
- *Neither moves `disputed`.* A corrected article the metadata does not name still ships `disputed`.
  The marks are in the file the diff compares, so counting them would be hearing one witness twice.
- *A formula that lost a letter or an operator is not labelled*, because letters of every script
  and mathematical signs count beside the digits. Fifteen provisions of the CRR's version of
  2015-01-18 lost such signs, and stay unlabelled.
- *A mark that names no act, or an act in a form not read, keeps the label off*, as does a signal
  that names an amending act. An empty `corrected_by` therefore means none found or none read.
- *Published entries gain `corrected_by` only when repaired*, by `emendrix repair corrections`.

**The same names in an amending act's own sentences are read less fully.** Since 2026-12-24
"Articles 15 to 21 are replaced" is claimed as every article between the two ends. Since 2026-12-25
every member of a list is claimed, two ranges in one clause included, an article number keeps all
its letters (`AR 325az`), and "Annex I is amended in accordance with Annex I to this Regulation" is
a change to the first of those two annexes. A clause that names a division and no article confirms a
changed article inside it and adds none, as in the metadata. An article a replacement quotes without
naming is claimed with no kind, because the clause does not say whether it is new. What is still not
read falls into two groups.

Counted, as an unread clause or in the signal's note:

- an order written with "shall be replaced" or "shall be deleted";
- a clause that names only the act, as in "The following Regulations are amended as set out in the
  Annex";
- a clause about the title or heading of a division;
- a range whose two ends are not both in the text, which is claimed as its first member;
- a division the act's structure does not resolve to one place, which is not claimed.

Not counted anywhere, so nothing in an entry shows them:

- *The detailed instructions inside an amending act's own annex.* The annex they change is claimed.
  What they order below it is not read, except a whole annex they add or replace.
- *A list that cannot be followed to its end.* "Articles 26 and 27, Article 28(1) and (2)" goes on in
  a form that is not read, so only Article 26 is claimed, and with a paragraph number that belongs to
  Article 28. Articles 27 and 28 are left out.
- *A list of annexes opened by the singular word.* "Annex II and III … are amended" (`32017R1410`)
  claims Annex II alone.

An article or annex left out this way can ship `disputed` because of our reading and not because the
sources differ.

**Text extraction degrades on older Formex generations.** Structure is stable from the 2006 schema
to the 2016 one; whitespace at element boundaries is not, and uncorrected it once reported *every*
article of REACH as modified. The fix is that a verbatim form and a comparison form are extracted
separately and neither is derived from the other, but the risk is a quality risk that scales with
the age of the act, not a solved problem.

**A missed line break is the quietest defect here, and correcting one costs money.** Two were
found by reading, on 2026-08-12 and 2026-09-01, and each ran a sentence into the block it
interrupts: `59Derogation`, `CouncilRegulation`, `the following point is added:(i)`. Such text is
not malformed, raises nothing and passes every schema and type check in this project. The join
rule is now an invariant asserted over every committed package, and a tag that reopens it is
counted as `ParserCoverage.undetached_blocks` rather than silently joined, but the invariant is
only as wide as the fixtures: a package fetched at run time can carry a tag no fixture holds, and
the count is what makes that visible. The reason this matters more than a rendering blemish is
that an explanation is the one thing this pipeline cannot recompute. It is a paid, non-repeatable
call written about a particular pair of verbatim texts, so a text that moves after the call leaves
prose describing evidence the page no longer shows. Entries written from 2026-09-05 carry an
evidence digest and can be asked directly; the 5 261 changes published before that carry none, and
`scripts/validation/evidence_staleness.py` answers for them by comparing stored text against
today's parse.

**Blanket amendments make the reference set the silent one.** "…shall be replaced by … throughout
the text" is one annotation and dozens of touched provisions. Precision against the metadata
collapses and the diff is the one that is right. Those units are counted as their own class, not
as false positives, and the transitions stay in the corpus.

**An amending article that states its instructions in prose is read as one instruction, unless two
of its paragraphs each give one.** The instruction parser reads a list item at a time where the
drafting uses a list. Where it does not, and two or more paragraphs or subparagraphs each order a
change to something they name, each is read apart since 2026-12-25 (`32021R0525`, `32013R0952`).
Otherwise the whole article is a single clause: every alinea and paragraph of it is flattened into
one string and one instruction is read from that. Since 2026-12-24 such an instruction claims every
article a range in it covers and, where it inserts, every provision it quotes, and since 2026-12-25
every member of a list it names. Two separate amendments inside one paragraph still give one
instruction. A list under a numbered paragraph is read only where that paragraph's own opening says
"is amended as follows", and the other paragraphs of that article are then not read. This is not
measurable from the published record, because a collapsed instruction leaves nothing behind to count:
there is no second claim missing from a total anybody can recompute. The third signal is a measured
cross-check rather than ground truth, which is the standing reason a gap in it is counted and stated
rather than approximated.

**An amending act rarely dates its own instructions, and its notice cannot date the ones it
stages.** Every instruction record carries the date it takes effect where the act's own text
states one: in the clause itself (*"… is deleted with effect from 26 June 2026;"*), in the
final-provisions article where that article names the coordinates the clause was drafted at
(*"Article 1, point (1), and Article 2, point (1), shall apply from 10 January 2025"*, both of
them), or, failing both, from the act's own date of application. Where the text states none, the
day is read from the act's own CELLAR notice, which publishes the entry-into-force and
application dates the Publications Office computed from that same text. Measured 2026-09-05 with
[`../scripts/validation/instruction_effect_dates.py`](../scripts/validation/instruction_effect_dates.py)
over the 168 amending acts whose packages this installation has fetched and the 4 610
instructions they yield: one of those four answers is reached for 1 956 of them (0.424), of which
the notice supplies 1 346; 2 654 carry no date at all. It read 1 714 (0.372) over the same acts
and the same instructions before a statement that writes out every point it defers was read to
all of them, and 585 (0.127) before the notice was read at all. Each is a reading of a different
rule over one cache, published under its own date, and none is adjusted for another.

Those counts are of the reading of that date. A clause that names several provisions has given
several instructions since 2026-12-25, and a deferral has been read by the rule below, so a run of
the script today counts something else and is not comparable.

**A deferral that is not read in full dates nothing.** Bare point numbers, letters listed under a
point and ranges of points (*"points (11) to (14)"*) are read since 2026-12-25. These are not, and
each of them withdraws a date rather than guessing one:

- points listed somewhere else (*"The following points of Article 1 … shall apply from 27 June
  2019:"*, whose points are drafted in the sub-list below it);
- a statement narrowed by a description (*"point (9), as regards …"*, *"point (1), containing …"*);
- a range of articles (*"Articles 95 to 98"*), which names units it does not write and takes the
  act's own date away from the whole act;
- a unit written after its points and joined to another one (*"… of Annex I and Annex II"*);
- a value outside the span an act's dates fall in, which is counted and never read. `1001-01-01`,
  which 17 of the 295 cached notices wrote on 2026-09-05 for a day a later decision will fix, is the
  one this meets, on 8 acts.

The rule costs dates that had been read rightly. None of the instructions of `32024R2865` and
`32019R0876` carries a date since 2026-12-25, although two points of the first and one of the second
did before, and rightly. An instruction with no date is claimed in every window its act touches, so
it can be named in a window it did not apply in. In the CLP Regulation's consolidation of 2024-12-10
the reading of 2026-12-25 names `32024R2865` for Article 1, Annex II and Annex VIII, although that act
applies those instructions from 2026-07-01 (Annex II) and 2027-01-01 (the other two). Those three
changes are `disputed` under either reading, because the metadata does not name them.

An act whose notice publishes several staged application dates publishes no act-wide answer on
the notice's own account: the annotation on each names the provision that *states* the date and
never the provisions the date covers, so the notice cannot place its own staging. The act's final
provisions can, and where every dated statement of the act was read in full and the days they
attribute cover every day the notice staged, the staging is placed and the act's own entry into
force stands for the rest. 72 of the 168 acts stage, carrying 2 406 of the 4 610 instructions,
and reading their statements in full places the staging on 4 of them. All of it is counted
rather than approximated, and an instruction whose date could not be read is claimed exactly as
it was before the date existed.

**What the third signal claims alone is published in the report, not as a change.** An undated
instruction belongs to every window its act touches, so a staged act names units in
consolidations whose text does not yet, or no longer, show them changing. Since 2026-10-08 a unit
only the instruction parse names, which neither the structural diff nor the corpus metadata
names, is not appended as a textless change: it is listed by name in the entry's corroboration
report as `instruction_only_units`, where a reader can still see it, and the eval counts it. A
unit the metadata names and the diff does not still ships as a textless change, `disputed`. From
the same date an instruction parse that claims nothing in a window is `UNAVAILABLE` there, with a
note that keeps its coverage figure, rather than available and silent, so it no longer marks every
unit the diff found as one it failed to see. Neither rule makes the parse read more: the clauses
it cannot date or cannot read are exactly the gap they were, and an instruction-only unit may
still be a real amendment the other two signals missed, which is why it is published rather than
dropped.

**An entry keeps the instruction reading it was published with until it is repaired, and a repair does
not bring all of it up to date.** `emendrix repair places` rewrites an entry when a signal, a verdict
or a row moves. Two things stay as published:

- *The coverage figure in a signal's note, when only the note would change.* Since 2026-12-25 a clause
  about a division is read and one about its heading is counted as unread, so the figure is computed
  over other clauses than before. In a rehearsal over a copy of the public record on that date, 22
  entries would keep a figure computed the older way beside entries that carry the newer one. The two
  are not comparable.
- *An instruction signal that took no part.* The repair corrects a signal and does not add one. Of
  the 137 such entries that could be computed again that day, 121 would have a reading if they were
  published now. A new consolidation of the same kind carries one.

**`applies_from` is `unknown` far more often than not.** The dates are machine-tagged but the
binding that says which provision they govern is prose. It is populated only when the change
itself moves a date in the act's own application article; otherwise the answer is `unknown`, with
the applicable prose quoted verbatim. It is never inferred by the model. Many unknowns is the
correct outcome, and the metrics count them. On an inserted provision the reason reads "no
application date was read for this inserted provision". It says what the pipeline did, and it is not
a statement that the provision has no such date. The site lists the machine-readable dates a change
added to and removed from a provision's text, per change and gathered per act, as facts about the
text and nothing more: which of them a provision applies from is this field's answer, and where
it is `unknown` the site says so rather than picking one of the dates it just printed.

**Every model-layer figure describes one recording of one subset by one pair of models.** All four
committed cassette sets were recorded on 2026-08-12 against
`openrouter:anthropic/claude-sonnet-5`, judged by `openrouter:openai/gpt-5.6-sol`. They
are not a claim about models in general, and at n = 20 the faithfulness rate is not a claim about
much at all: over the recording of 2026-08-09 a person reading the same twenty triples found 18
faithful where the judge found 17, and over the prose of 2026-08-08, under a narrower question,
the two were 15 against 16 and 13 against 18. Every reading is published, and the hand one is the
number with no model in it. The readings are not a trend line: the question and the character cap
both moved between them, so a rising hand-reviewed rate is not the model improving. Nor is the
judge's 0.800 over the recording of 2026-08-12 the 0.850 before it declining: every prompt changed
when stored text stopped running words together, so that is a new recording rather than the old
one moving. The same holds for the 0.750 over the recording of 2026-09-19, where the judge
failed one re-recorded explanation whose prompt had gained an annex's subject in its heading
line. It holds again on 2026-10-08, when one explanation and its judgement were recorded again
because the prompt of a REACH annex no longer said its change was disputed: the new verdict is
faithful as the old one was, the rate still reads 15 of 20, and the sample digest moved, so the
hand review stays owed. And it holds on 2026-12-24, when four explanations and one judgement were
recorded again because their prompts had shown deleted text as current: 15 of 20 again, the same
five entries failing, and a digest that moved once more. On 2026-12-26 eight explanations and two
judgements were recorded again, because the reason for an unknown application date changed in their
prompts. The rate reads 14 of 20 over that recording: the judge failed the new explanation of the AI
Act's Article 60a over its paragraph 6, not over a date. [`./evaluation.md`](./evaluation.md) reads
the whole sequence, and [`../CHANGELOG.md`](../CHANGELOG.md) states which of those figures
may be compared with which.

**A modified provision with an edit past the character cap ships without sentences.** The model is
shown the first 40 000 characters of each text. Until 2026-12-25 it was asked whenever the two
shown parts differed at all, so for a long annex it described the edits near the start as if they
were the change, and text cut on one side only could read as added or removed. Since that date the
stage does not ask when the last edit to a letter, digit or mathematical sign ends past the cap on
either side, nor when the two shown parts are identical. A reader gets both verbatim texts, the
table entries that changed where the table is read, and the reason. Three things follow:

- *Long annexes are mostly unexplained*, and they are among the most amended provisions of the
  chemicals and cosmetics acts. Showing the changed passages instead is not built.
- *A true explanation of the part that was shown goes too.* One rule decides, and nothing is
  exempted by hand.
- *An insertion or deletion longer than the cap is still explained from its start.* It is one text,
  so nothing is compared, and the truncation is marked in the prompt.

None of the 55 subset changes is refused: exactly one is longer than the cap, and its last edit is
in view. So the evaluation counts this case at zero, which says nothing about how often it happens.
Entries published before that date are corrected by `emendrix repair withdraw`. The measurements
are in [`../CHANGELOG.md`](../CHANGELOG.md).

**Explanations can still outrun their evidence, and the shape of it has changed.** The failures
the hand reviews find now sit over text fully visible on both sides rather than past a truncation
marker: all three that failed the reading of 2026-08-13, over the recording that ships, overstate
what visible text says, and so did both failures of the reading before it. That is the failure
mode a bigger cap cannot touch, and no deterministic check in this project covers it. The reading
of 2026-08-08, under the narrower question that preceded 2026-08-09, marked 3 of its 20 entries
unfaithful at the truncation marker in three different ways; those verdicts stand as measured
against the question they answered, and [`../CHANGELOG.md`](../CHANGELOG.md) separates the three,
because the separation is the finding rather than the count.

**The deterministic coordinate check is a floor in both directions.** The gate counts the
coordinates a sentence names that neither the structural diff localised nor the capped evidence
contains: **0** over the committed subset recording, where the recording of 2026-08-09 produced 1
and the two recordings of 2026-08-12 produced none. It undercounts, because a coordinate readable
on either shown side counts as supported however wrong the sentence naming it is. The only hit it
has ever produced was on an entry the hand review ticked: a sentence naming "point (30) of Article
2(1)" of the MDR, which the corpus's own markup spells with no numbered paragraph in the path at
all, so the coordinate resolved to nothing while the text it pointed at was fully visible. That
sentence is gone: its prompt lost a dispute note on 2026-08-12 and the exchange was recorded
again, and recorded again the same day when the stored text changed, and neither replacement names
an article coordinate at all. So the zero is the check finding nothing to look at rather than the
check passing, which is exactly why it only counts and never drops a sentence.

**Correcting a stale explanation is the only thing this project pays for twice, and it is
bounded by what it can be sure of.** `emendrix repair evidence` re-parses both versions of a
published transition and asks the model again about the changes whose evidence moved. Three
limits are worth knowing. A change the model fails on a second time keeps the sentences it has
and the stored text they were written about, so a reader is never shown prose about one text
beside another, and the change stays selectable for a later pass; it is counted as remaining and
is never reported as repaired. A change published with no sentences takes the corrected text and
stays unexplained, and is counted as remaining too. A pass with a change budget starts an entry or it does not, and
never asks about half of one, because a corrected text under an un-re-explained sentence is the
one state nothing downstream can detect. And a transition whose versions today's parser cannot
produce, which is a package the cache lacks or a version with no readable English, is counted and
named and its entry is left exactly as it is: a correction that cannot see the corrected text is
not attempted.

**Consolidation lags publication by roughly ten days**, and it is not a fixed number (10 days for
the AI Act, 17 and counting for the MDR). "Amended, consolidation pending" is a persisted,
exactly-once-resolving state; seeing it is normal, seeing it for a month is a finding.

## Substance tables

Eight acts print tables whose rows the record reads as **table entries**, each keyed by the column
the act numbers its rows by and carrying the CAS, EC and CLP Index numbers its cells print: REACH
`32006R1907`, CLP `32008R1272`, Cosmetics `32009R1223`, Biocides `32012R0528`, PIC `32012R0649`,
POPs `32019R1021`, plant protection products `32009R1107` and Batteries `32023R1542`. The 28 tables,
and which column keys each and which carry numbers, are the profiles in
[`../src/emendrix/eu/substances/profiles.py`](../src/emendrix/eu/substances/profiles.py), read off
the markup on 2026-10-16 over every English consolidated version the disk cache held. The lens says
where a number **appears**, in the act's own row, and nothing about what the law makes of a
substance; [`./site.md`](./site.md) §"Substance pages" and
[`./output-format.md`](./output-format.md) §"The register" say what is published. These are its
gaps.

**Only the profiled tables are read, and some tables that print numbers are left out on purpose.**
CLP Annex VIII, the cement and concrete standard formulas, prints EC numbers in 20 of its tables,
but no column keys an entry: the numbers name the components of a formula, and the sub-header rows
that name its columns are not marked as headers in the markup. REACH Annex XVII Appendices 9, 10, 11
and 15 hold fewer than three cells with a valid number, below the threshold at which the survey of
2026-10-16 calls a table a substance table, and were never measured as entries. POPs Annex I Part B
and Annex II, and PIC Annexes III and VI, are header rows with no body. The tables an amending act
prints are evidence and not the record: three amending acts the cache held (`32009R0790`,
`32018R0172`, `32019R0330`) print such tables, and none is read. No other of the 130 acts the cache
held has a table with three or more valid numbers in any cached version
(`scripts/validation/results/substance-tables-survey-2026-10-16.txt`).

**A profile fails closed, so a reshaped table is counted and not read.** A table is read only at
its profiled position (act, unit, the container the parser places it in, its ordinal there) and
only when its header cells hold the words the profile requires. A table at that position whose
header fails to match is `unrecognised`: counted per side, listed in the register, and never
read, because a renumbered or replaced table would otherwise be read under another table's keys.
The measured case is PIC Annex V Part 2, unrecognised in its four versions before 2019-05-01,
whose two-column table printed no "No" column (the profiles' docstring states it).

**Three kinds of row are not diffed like the rest.** A row whose key cell is empty, a dash, or
an Index number failing its check character is **unkeyed**: kept, with its numbers, so the
register and the substance pages still list it, but never compared, and counted per side. A key
a table prints more than once is **repeated**: REACH Annex XVII prints entry `68` twice in every
version since 2022-03-01. Repeated keys pair first with first while both versions print the key
equally often, and a key printed a different number of times on the two sides is listed in
`unpaired` and none of its rows is diffed. And PIC, POPs, Biocides and REACH Annex XVII
Appendix 12 number nothing, so their entries are keyed by **name**, the first line of the name
cell with footnote markers removed and case folded. A renaming therefore reads as one entry
removed and another added. Measured on 2026-10-16 over every cached version of each, every
removal of a name key was a first line the act rewrote (a formula joined to the name, a synonym
added): PIC 50 removals, POPs 3, Biocides 1, Appendix 12 none (the profiles' docstring holds the
counts).

**The sentence that names a change's moved rows shows some of them, and never all that changed.**
Since 2026-12-25 one computed sentence (`row_note`) names the rows that are new, read differently or
are gone. No sentence means "not shown", not "no row moved": it is left out when the later text
still prints an identifier of a row that is gone, when a row that differs holds the same letters and
digits on both sides, when a row differs only by cells that another moved row of its table took or
gave, and when ten or more changed words are not accounted for by the listed rows. A provision
inserted or deleted whole has none either. The plain count of moved rows stays on the pages in those
cases, and the payload lists every row. What the sentence cannot see:

- *Text that only moved.* Words outside the rows are counted and not placed, so a paragraph printed
  somewhere else in the same provision reads as no change.
- *A renumbered row.* It is one row gone and one new to the diff. No sentence is shown when an
  identifier of the row that is gone is still printed. A renumbered row with no identifier is named
  as gone and as new, and nothing connects the two. Where another row took the old number, the diff
  sees that number's row as amended and the new number's row as added, and the sentence says so.
- *Footnotes.* A footnote's text is outside the rows. A short edit to one is said only as "Text
  outside these rows also changed.", without naming the footnote or the row it belongs to.
- *Rows without a number or name of their own.* They are not compared, and the sentence counts them.
  Keys printed a different number of times and tables that were not read are counted the same way.

It is not an explanation: it says nothing about what a row means, and a change that has one still
counts as unexplained when it carries no cited sentences.

**A number failing its check digit is never published as an identifier.** The row still prints it
verbatim, so it is visible on the event and substance pages, but it has no page, no search label
and no file, and each entry counts it in `failed_check_digits`. The survey of 2026-10-16 found,
in the identifier columns of the eight acts' consolidations: in REACH, CAS `5455-55-1` (Annex XVII
entry 8, four versions, then corrected), `27741-01-3`, `736665-18-6`, `6472-05-8`, `14110-84-6`
and EC `270-760-3`, `274-544-0`, `247-684-6`; in CLP, EC `250-366-9`; in Cosmetics, CAS
`542-56-2`, `148-24-2`, `2611-07-2`, `84930-17-4` and EC `202-499-6`, `415-480-1`, `604-708-8`;
in PIC, CAS `92-92-3`, `115-32-3` and EC `278-636-6`, `200-273-9`, `210-172-5`, `401-210-1`,
`205-239-0`. EC `239-793-2` is printed with the same digit in five tables of three acts (both CLP
Annex VI tables, REACH Annex XVII Appendices 1 and 6, Cosmetics Annex II), so a reader looking
that number up finds nothing. An EC number whose weighted sum leaves a remainder of 10 is read as
written with check digit `1`: 223 of the 224 such values in the cache end in `1`, and the one
that does not, `200-233-3` in REACH Annex IV, is counted as failing. The full list, with rows and
versions, is in `scripts/validation/results/substance-tables-survey-2026-10-16.txt`.

**Many entries print no number, which is why a substance page never claims absence.** An entry
can name a group of substances ("lead compounds") and print no CAS or EC number at all. In the
newest version the survey read, 20 of the 73 entries of REACH Annex XVII's main table print none,
125 of the 4 444 entries of CLP Annex VI's first table, and 111 of the 154 entries of Cosmetics
Annex IV, whose colours are identified by Colour Index number. A number no entry prints may still
be covered by one of those. Absence therefore has one wording on every surface, "no entry in the
record prints this number", and a test refuses the words that would say more.

**Whitespace is not a change, and other typography is labelled rather than dropped.** Two paired
entries equal once whitespace collapses are counted as `whitespace_only` and are not changes: a
re-typesetting moves thousands of rows that way (CLP 2019-07-26 to 2019-12-01, 1 594 of them,
[`./output-format.md`](./output-format.md) §"The JSON"). An entry that differs in anything else is
`amended`, and `typography_only` marks one equal once spacing, dash forms and accents are set
aside. The label never removes the change from a page, a payload or a register. It does decide
one thing: a `substance` watch item in the account service is not notified of a typography-only
amendment, by email or in its feed, while act and provision items are unaffected because they
match on the structural diff ([`./accounts.md`](./accounts.md) §"Matching").

**The entry diff is not held against the amending acts as a signal.** Measured on 2026-10-16 over
the record at `6c4fcdc` (`scripts/validation/results/substance-crosscheck-2026-10-16.txt`): of 7500
entry keys the row diff called added or amended in REACH, CLP, Cosmetics, Biocides, PIC and POPs,
6977 (0.930) are printed or named by an amending act the change names; 267 of the rest changed only
in spacing, dash forms or accents, 199 are printed by an act the consolidation lists but the change
does not name, 41 carry their number under another key in the amending act, and 16 are a corrigendum
or unclassified. Agreement is about keys, not row content, and the Cosmetics and REACH Annex XVII
figures are upper bounds because entry numbers repeat across annexes. It is a measurement, not a
signal: no entry is marked disputed by it. Plant protection products and Batteries were not
cross-checked. The same reading found that the amending acts a change names miss one the
consolidation's own list holds in 54 of the 211 changes checked, so a page calls the amending act
"the act this change names", never the act that made the change.

**Cosmetics numbers its new rows only in the consolidation.** The amending acts print a new row
of a Cosmetics annex with the reference number `x`, and the consolidation assigns the number. A
key-only comparison cannot pair the two: the cross-check counts 41 keys whose row it found under
another key in the amending act, 26 of them in Cosmetics.

**Table interiors still give the diff no coordinates.** Rows are read beside the provision tree,
never as nodes of it, so a change inside a table still localises to the enclosing provision
(`AN VI`, `AN XVII`) and `changed_within` gets no finer. The entry diff names the rows; the
structural diff, corroboration, the eval figures and the flagship are computed exactly as without
it.

**Lookup is by CAS, EC and CLP Index number only.** A REACH Annex XVII entry number or a Cosmetics
reference number is shown in its row but is not a search label, a name is searched only as the
row prints it (no synonyms), and an Index number has no page of its own: it leads to the page of
the first CAS, else EC, number its entry prints, and an Index entry printing neither leads nowhere.

## Twin provisions

For each pair of watched acts named in a `[[twins]]` block, `emendrix twins build` pairs their
provisions by textual similarity and commits a twin map; the site turns it into a note under each
change, a line on each provision page and a twin page per pair
([`./output-format.md`](./output-format.md) §"The twin map", [`./site.md`](./site.md) §"Twin
pages"). These are its gaps.

**Twin means textually similar, by one measure.** The score is the word ratio,
`difflib.SequenceMatcher` over the two comparison texts split into words, and two units are
twins when each is the other's best match of the same kind (article with article, annex with
annex) at or above the floor, **0.90**. The floor was read off the MDR and the IVDR on 2026-10-19
by a rule stated before the reading: the lowest floor from 0.50 up at which at least 95% of the
mutual-best pairs share a normalised heading, else 0.90. None reached 0.95: agreement rose from
0.817 at 0.50 to 0.882 at 0.90, 75 of 85 pairs
(`scripts/validation/results/twin-floor-fetch-2026-10-19.txt`). Heading agreement is a proxy for
the precision of a pairing, and it cuts both ways. A shared heading does not show a pair is right:
two provisions can share one and differ in substance. A different heading does not show it is
wrong: of the 10 pairs at the floor whose headings differ, seven are articles of the clinical
investigation chapter whose IVDR heading says "performance study" where the MDR's says "clinical
investigation", two more put "performance" for "clinical" and one drops a repeated "on". Nothing
in the score reads what a provision requires, so a twin is similar wording and never similar
effect. Below the floor nothing is a twin, however a reader would describe the pair: the
transitional provisions (MDR Articles 120, 122 and 123, IVDR Articles 110, 112 and 113) are each
other's closest match at lower ratios, and over the two acts' 20250110 texts 56 MDR and 44 IVDR
units have no twin.

**The pairing is computed on the newest stored versions, not on each event's.** The map reads
each act's newest stored version, so a change made in 2020 carries a note about a pair read off
later texts, and every note and twin page names the dates it was paired on for that reason. An
insertion or a renumbering between an event's version and the paired one can make an old note
name a twin under a number the provision did not then carry, or a twin that did not then exist,
and nothing checks the pairing against the event's own texts. The two sides need not share a
date either: on 2026-10-19 the newest MDR consolidation listed was 20260719 and the IVDR's
20250110, and the floor reading over those two gives the same 0.90, with 85 pairs at it and 75
of them sharing a heading, as the reading over 20250110 for both.

**Passages are excerpts of comparison text.** A twin page shows each differing span with up to
6 words of context either side, from the comparison text with its whitespace collapsed rather
than the verbatim text, each side cut at 400 characters and marked `[…]`, at most 12 to a pair
with the rest counted. A pair whose shown passages, context and markers included, exceed 30% of
either unit's comparison text shows none and says the two differ too widely to excerpt: over the
MDR and IVDR 20250110 texts on 2026-10-19, 32 of the 84 non-identical pairs, 29 of the 65 twin
pages. **Withheld does not mean more
different.** The share is mostly context: counting every passage rather than the 12 shown would
withhold 42, and counting the differing words alone, without context, would withhold none. So a
pair at 0.966 with one short passage on a short article (MDR Article 116, IVDR Article 109) is
withheld, while longer pairs at lower scores show their passages. That pair also differs in
numbering alone, so the site writes no page for it.

**"Identical apart from numbering" does not check what a number points at.** A pair is
`numbering_only` when its texts are equal once every number after `Article`, `Annex` and the
other division words, and every lone point label, is masked, and a pair so marked has no twin
page. The test does not check that a renumbered cross-reference points at the provision's own
twin: `Article 26` against `Article 25` is masked whether or not those two articles are twins
themselves, so a reference that was redirected to a different provision, rather than renumbered,
reads as numbering. A number outside a numbering position is never masked, so a changed date,
amount or act number always keeps a pair's page. Over the MDR and IVDR 20250110 texts on
2026-10-19, 19 of the 84 non-identical pairs are numbering-only, leaving 65 twin pages.

**"The same amending act changed it: no" reads the record.** The note's answer is read off the
committed record through the attribution an amending act's own page uses: `yes` when an event of
the sister act attributed to the same instrument changed the twin, `no` when such an event
changed only other units or other parts of the twin's unit. An IVDR event missing from the record
(an unwatched window, a consolidation still pending, a transition never backfilled) makes the
answer "the record holds no IVDR version made by the same amending act", never `no`, because
silence in the record is not evidence about the law. Neither answer says the act should have
amended the twin. Sibling instruments are two acts to this test: MDR Article 44 was changed by
`32023R0502` and IVDR Article 40, its twin, by `32023R0503`, in consolidations of the same date
(`scripts/validation/results/twin-divergence-fetch-2026-10-19.txt` lists both acts among those
with no event of the other act), and the note can only say the record holds no IVDR version
made by the first.

**No divergence feed exists.** A feed of changes that landed on one twin and not the other under
the same amending act was to be built only if the record held at least 5 such one-sided changes
from at least 2 amending acts. Counted on 2026-10-19 over the public record at `1db1143`, it held
0: the one amending act the record shows changing a twin in both acts, `32024R1860`, changed
both sides of the two pairs it reached (MDR Article 78 and IVDR Article 74, MDR Article 10a and
IVDR Article 10a). The IVDR has no consolidation after 20250110 in the record, so
every MDR change since has nothing on the other side to compare with; the count is re-run with
`scripts/validation/twin_provisions.py divergence --fetch` before a feed is reconsidered
(`scripts/validation/results/twin-divergence-fetch-2026-10-19.txt`).

**One pair is configured in the example watchlist: the MDR and the IVDR.** A screen on
2026-10-19 of every pair of the 72 acts the disk cache held, newest version each (8-word
shingles, then the word ratio at 0.90), found eleven other pairs of acts with at least ten mutual-best article pairs: the three European
Supervisory Authorities regulations (`32010R1093`, `32010R1094`, `32010R1095`) with each other,
the cableway, personal protective equipment and gas appliance regulations (`32016R0424`,
`32016R0425`, `32016R0426`) with each other, the anti-dumping and anti-subsidy regulations
(`32016R1036`, `32016R1037`), the fertilising products regulation `32019R1009` with each of the
three 2016 product regulations, and `32016R0425` with the Machinery Regulation `32023R1230`
(`scripts/validation/results/twin-screen-2026-10-19.txt`). The screen finds 78 of the 85 MDR/IVDR
pairs the full run finds, so it undercounts by about 8%. None of the eleven is configured in
`watchlist.example.toml`. The hosted instance pairs four of them since 2026-10-19, the three
European Supervisory Authorities regulations with each other and the anti-dumping and
anti-subsidy regulations, at the MDR/IVDR floor, which was not read off their own headings; the
seven among the 2016 product regulations, the fertilising products regulation and the Machinery
Regulation are left out, because 32 of the 77 pages that would show passages differed in article
numbers alone (CHANGELOG.md). Adding a pair is a `[[twins]]` block naming two watched acts.

## The text store

`emendrix texts build` keeps the verbatim text of every provision of every stored version of
every watched act beside the changelogs ([`./text-store.md`](./text-store.md)). What it does not
do:

**It is not published, and not a source of truth.** No page, feed, sitemap or API file reads it,
and the reference deployment mounts it into no web-facing service. `search index` reads it from a
container that serves nothing and copies each unit's text into the search index, from which a
text call returns one provision per call and never more ([§"Search"](#search)). CELLAR is the
source: every file is rebuilt from the corpus by `texts build --rebuild`, so a lost store costs a
rebuild and nothing else.

**A stored version may be the Official Journal text.** Where a consolidation has no English text
of its own, the adapter serves the act as published in the Official Journal, and the file's
header says so (`served_version` differs from `version`). A version the corpus answers with a
state (`consolidation_pending`, `english_unavailable`, `structured_text_unavailable`) has no file:
it is recorded in `states.json` and asked again on every build. Measured on 2026-10-19 over the
458 consolidations the disk cache held for 72 acts, 456 parsed to a tree, 2 answered
`structured_text_unavailable` (REACH 20150513 and 20150601) and none was served from the
Official Journal (`scripts/validation/results/text-store-size-2026-10-19.txt`).

**Its size is a measurement of a cache, not of a deployment.** The 456 versions came to
219,486,762 bytes gzipped (1,581,720,376 raw, 758,574 nodes) with a writer of the same layout in
`scripts/validation/text_store_survey.py`, not with `texts build` itself. The notices then listed
504 consolidations over 76 acts, 46 of them uncached
(`scripts/validation/results/text-store-coverage-fetch-2026-10-19.txt`), and a build also stores
each act's Official Journal original, which the reading did not measure. A node's text is its
whole subtree, so the layout repeats text at every depth by design; pooling each act's identical
texts across its versions would have saved 0.413 of the gzipped bytes (the size reading), and
nothing writes that layout.

**Its token lengths are a proxy.** Of 104,611 distinct comparison texts, 1,215 (1.16%) exceed
2,048 tokens and 217 (0.21%) exceed it with no child that a finer record could stand in for,
counted as `ceil(characters / 4)` on 2026-10-19 because no tokenizer was installed
(`scripts/validation/results/text-store-tokens-2026-10-19.txt`). Four characters per token
overstates plain English and understates numbers, identifiers and tables read as prose, CLP
Annex VI above all, so the real count is measured before anything relies on it.

## Search

`emendrix-service search` finds provisions and recorded changes by keyword and by wording
similarity ([`./search.md`](./search.md)). It decides nothing about what changed. These are its
gaps, as the code stood on 2026-11-14.

**A semantic match is similarity, not meaning.** The semantic half ranks by the cosine distance
between two vectors an embedding model made, one of the query and one of a provision's text. Near
vectors mean related wording; they do not mean the provision is about the query, requires what
the reader asked or applies to them. A result found by that half alone is labelled `similar` and
carries a note saying so. A `keyword` match says only that the words occur.

**Excerpts are of comparison text.** A result's excerpt is cut from the comparison form of the
provision, with its whitespace collapsed, not from the verbatim text, and at most 300 characters
of it; the text call returns the verbatim text. A change result's excerpt is cut from the same
form of the changed provision, and it is empty when the store holds neither the changed node nor
its unit at the version read.

**A change result's marks are read after the excerpt is cut.** A provision's keyword excerpt
is marked from the same `ts_headline` that chose its fragment; a change's excerpt, and a
`similar` provision's, is the opening of a text, marked afterwards by one `ts_headline` per page
over the excerpts themselves. A word is marked wherever the keyword half's parser matches it in
those 300 characters, which is not the same as saying the change was found by that word: the
change document it was ranked on also holds the explanation, which a search answer never shows.
An `exact` result carries no marks.

**`matches` is the best N, not a total.** An answer's `matches` counts the results the search
kept for the query, every page together, and each ranking half returns at most 50 documents, so
a common word that occurs in hundreds of provisions still reads at most about a hundred. It
says how far the cursor can page, never how much of the law mentions the words.

**The keyword half stems English only, and asks for every word.** It reads the query with
`websearch_to_tsquery('english', ...)`: English stemming and stop words, no synonyms, and every
word of the query required in one document unless the query says `or`. A long query therefore
finds little through the keyword half, and a query in another language finds only what its
words share with the English text. The API refuses a query of more than 200 characters, and the
page cuts one at 200.

**Coordinates resolve in fixed forms only.** An act named by its label, an alias or its key,
with a reference the record's location parser accepts, resolves before ranking; a form the
parser refuses (`Article 6(1)(a)`) is not read as a coordinate and is not read as the act
either. A CAS or EC number resolves only when some loaded table row carries it. Nothing else is
guessed.

**A provision no change has touched links to its act's page.** The site writes a page only for
a touched provision, so such a result leads to the act's page and to EUR-Lex at the unit, never
to a page of its own.

**The heading proxy's hybrid row is an upper bound.** P1 asks a unit's heading, and the keyword
half matches headings, so the fused row is partly the question finding itself; the semantic row,
over bodies embedded without their headings, is the honest one.

**The twin proxy's printed expectation is doubtful.** P3's meaning, as the code prints it, says
keyword recall is expected to be high because twins share most words. The keyword half requires
every word of the question, a unit's first 1,000 characters, to be in the other unit, and its
questions are also longer than any served query, so its keyword row may well be low. The
measurement of 2026-11-29 on `embeddinggemma` read it at recall@10 0.633 against the semantic
half's 1.000: lower than the printed sentence expects, and the sentence still prints as it is
([`../reports/search/2026-11-29/search-measure.md`](../reports/search/2026-11-29/search-measure.md)).

**An embedder that does not answer gives keyword-only answers, slowly.** The query is embedded
under the same retry rule as an index run: a 503, a refused connection or a timeout is asked
again after 2, 4 and 8 seconds, each request allowed 60 seconds. An embedder that refuses at once
costs a query about 14 seconds before it answers keyword-only; one that accepts and hangs, as a
server still loading its model may, can hold a query for minutes, past the reverse proxy's own
timeout. The MCP server waits 20 seconds for the search process and then answers `unavailable`,
so while the embedder starts an assistant can get no answer where a reader of the API would get
a keyword-only one.

**Every MCP search shares one rate limit.** The limit is 60 requests a minute per client address,
and the MCP server asks the search process directly, without the client-address header the
reverse proxy sets, so all of its searches count against the one address it connects from. The
limit is held in the process's memory and resets when it restarts.

**A document over the budget is embedded truncated, and counted.** A node of more than 7,200
characters with no child to stand in for it is embedded from its opening only; the rest of it is
found by the keyword half alone. Each run counts such documents under `truncated`. The budget is
four characters a token, the proxy [§"The text store"](#the-text-store) names, not a tokenizer's
count.

**The index follows the record, not the other way round.** It is as fresh as the last
`search index` run, hourly in the reference deployment; a change whose payload bytes differ from
the hash `content` holds for it is skipped, counted, and tried again on the next run. Vectors are
filed under one model and revision: after either changes, the semantic half sees only the texts
embedded again since, and `search index --rebuild` re-embeds everything.
