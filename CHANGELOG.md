# Changelog

All notable changes to **emendrix itself** are recorded here. The format is
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

This is the changelog of the *tool*. The changelogs the tool *produces* live in an output git
repository of your own; `docs/output-format.md` describes the layout and the JSON schema.

Released versions link to their tag, and a first release has nothing to compare against:
[0.1.0](https://github.com/emendrix/emendrix/releases/tag/v0.1.0).

> Not legal advice: this output is machine-computed from published texts, carries no lawyer's
> review, and is engineering assistance only.

## 0.1.0 - 2026-08-13

The first release. emendrix watches EU legislation for amendments, computes what changed between
two consolidated versions, and emits a reviewable changelog into an output git repository you own.

### Added

- **The loop**: `WATCH → FETCH → DELTA → CORROBORATE → EXPLAIN → GATE → EMIT`, wired as a
  LangGraph `StateGraph` with a checkpointer. Every stage except `EXPLAIN` is deterministic Python:
  the model never decides whether something changed, which provisions are involved, or how it is
  classified.
- **`emendrix.core`**: the typed vocabulary, and the four-method `CorpusAdapter` protocol that is
  the whole seam to a body of documents.
- **The EU adapter**: a CELLAR client with a disk cache and the mandatory English fallback chain,
  a Formex 4 parser, modification metadata, instructions, the notification feed and citation URLs.
- **The structural diff and classification** into `core.Delta`, generic enough to run on a toy
  corpus that is not law at all.
- **Three-way corroboration**: structural diff × modification metadata × instruction parse.
  Signals disagree and the change ships marked `disputed`, never dropped and never merged away.
- **The explain stage**: pydantic-ai against a typed schema, at most 40 000 characters of each
  text with any cut visibly marked, and a cassette store so CI replays with no key and no socket.
- **The citation gate**: parse, resolve, containment; one retry; then a verbatim quotation of the
  provision, visibly marked as the gate's own words. An unquoted applicability note is dropped,
  and unsupported coordinates are counted.
- **The watcher**: a watchlist with an optional `domain` per act, a notification poller, and a
  seen-state cursor that survives a crash and re-runs a window safely.
- **`emendrix backfill`**: every consecutive pair of readable versions a watched act published,
  through the same graph. `--dry-run` prints the bill and spends nothing; `--limit`, `--since` and
  `--act` narrow it; an emitted transition is skipped.
- **`emendrix repair`**: the one command that reaches into entries already committed, to correct
  one part of one entry while every other entry in that act's changelog keeps its bytes. It is
  explicitly invoked and is never reached from a resume, because `holds_finished` treats a settled
  change as settled on purpose and a repair a backfill could trigger would re-address the same
  entries for ever. Four properties hold for every repair it carries and each is a test: an entry
  taken apart and put back unchanged re-serialises to the bytes it came from; repairing one change
  leaves every sibling's prose, citations and gate outcome byte-identical; an entry it does not
  actually change is not written, compared against the re-serialised original so that schema drift
  alone never counts as a change; and running it twice produces one commit. `corroboration` is the
  first repair on it: it recomputes the third signal from the amending act's own package, which is
  a cache read, calls no model and spends nothing, and it carries every committed explanation over
  rather than re-asking for it. `--dry-run` prints what would move, disputed flags flipped among
  it, and writes nothing at all. What a repair did is recorded on the entry as a `repairs` entry
  with the date it ran, beside an `explain` block that keeps recording the run that produced the
  entry: no repair retracts a call that was made, and summing the two would turn a record of one
  run into a lifetime total. The field has a default and `schema_version` stays `1.0`.
- **`emendrix repair explanations`**: the second repair, and the one that spends money. A change
  that shipped with no explanation because the model answered and the answer was unusable is asked
  again, gated, and spliced into the entry that already exists; every sibling explanation keeps
  its bytes, and a change that fails again keeps the reason it was committed with and is counted
  as still failed rather than reported as repaired. The whole prompt is rebuilt from the committed
  payload, so nothing is fetched and nothing is re-diffed: a change carries both verbatim texts,
  and running today's parser over a document whose stored text predates a parser fix would produce
  an explanation of text no reader can see. Two decisions are stated rather than defaulted into.
  The gate resolves citations against the provisions the entry itself carries text for, which is
  narrower than the loop's resolution against two whole provision trees: an offered key still
  resolves and an unknown one is still rejected, but a key naming a provision the version does not
  contain cannot be caught there. And no coordinate check runs, because the support sets are
  computed from the trees, so the contexts carry `coordinates_checked=False`, the gate counts
  nothing rather than counting every mention as unsupported, and the repair record on the entry
  says the check did not run. The unsupported-coordinate figure this project publishes is computed
  by the eval harness over the committed corpus and never over a changelog repository, so no
  published number moves either way. `--limit` counts changes rather than entries, because a
  change is what a call is paid for, and `--dry-run` names every change it would ask about, prints
  the characters it would send and prices them at the published rate with the model named beside
  the figure, building no engine and reading no API key. The price is a floor: one call per change,
  counting neither the gate's one retry nor a schema repair. A repaired explanation was produced by
  a call the entry's own `explain` block does not count, and the repair record beside it is where
  that call's tokens are.
- **The output repository**: Markdown and versioned JSON (`schema_version` 1.0) committed into a
  local git repository you own, ordered by the version each entry describes; each change names the
  acts that amended it and what each signal claimed.
- **The evaluation harness**: a labelled corpus of four acts by pinned identifier, the
  deterministic layers scored in CI, the model layer replayed from cassettes, a dated report under
  `reports/eval/` that every published number comes from, a judge benchmark, and a hand-review
  sign-off published only while its digest matches the sample it describes.
- **The static site** (`emendrix site build`): a search-first home page, an act index, a page per
  act whose every change opens onto its before and after text as a word diff, a methodology page
  carrying the metrics with their caveats, Atom feeds, and a discovery layer. It renders committed
  artifacts and nothing else: no network, no clock below the command line, no model, no cookies, no
  analytics, and two builds of one set of artifacts produce identical bytes.
- **The site counts events naming no amending act apart from amendments.** A version pair whose
  corroboration window names no amending act ships with both non-diff signals unavailable, no
  per-change attribution and no in-force date; the commonest shape is the act as published set
  against its own first consolidation, where no amending act can exist yet. The site derives the
  class at build time from the committed document's own fields, with no pipeline, schema or
  output-repository change: the front page excludes such events from "Latest amendments" and
  states how many, the acts index counts them apart and never answers its date fact with one, the
  act page keeps and labels every one, and the feeds keep every one with the fact leading the
  summary. The label says only what was established, that no amending act is named, never a cause
  such as a corrigendum.
- **Deployment**: a two-stage `Dockerfile` with a non-root runtime and a reference `compose.yaml`.
- **The CLI**: `diff`, `watch`, `explain`, `run`, `backfill`, `repair`, `eval` and `site`, with the
  delay between network calls set by `--polite-delay` or `EMENDRIX_POLITE_DELAY_S`.

### Known limitations

Named rather than discovered later; the eval report's disagreement list is the long version.

- **Renumbering is unexercised.** No renumbering occurred in any of the seven validation traces
  and no corpus role code plausibly meaning "renumbered" exists in 540 observed annotations. It is
  a change type the diff can report and a case nothing has proven.
- **Whole-provision deletion was read only where the source stopped printing the provision, until
  2026-12-24.** Until that date this entry said nothing had exercised the case, which was wrong:
  the published changelogs held 59 `DELETED` changes that day. What was missing, and what the reading
  still leaves out, is in the entry of that date at the end of this list.
- **Annex structure is flattened** where the corpus's two location vocabularies spell an annex
  differently (Arabic in some legacy notices, Roman in the markup). Measured: 4 of REACH's 20
  annotated annex units.
- **Text extraction degrades on older Formex generations.** The structure is stable from the 2006
  schema to the 2016 one; whitespace at element boundaries is not, and uncorrected it once
  reported every article of REACH as modified.
- **`applies_from` is `unknown` far more often than not.** The dates are machine-tagged but the
  binding that says which provision they govern is prose, and it is never inferred by the model.
  Many unknowns is the correct outcome.
- **A change whose whole difference falls beyond the character cap would be counted, not
  explained.** The prompt shows at most 40 000 characters a side, cut from the front with the cut
  visibly marked. When the difference lies entirely past that point the two blocks are identical,
  and the stage refuses the prompt rather than asking a model to describe a difference it has been
  shown none of. The change keeps its slot and ships with both verbatim texts, but it ships with
  no sentences at all. Measured over the pinned 55-change subset on 2026-08-09: **0 changes**,
  where the same subset at the 8 000-character cap produced 1, the MDR's `Annex I`. The refusal
  stays in the code and the report keeps printing the row at zero, because raising a cap moves the
  cliff rather than removing it: `Annex I` is roughly 51 000 characters a side and is now
  truncated rather than refused, and a difference that fell past 40 000 characters would be
  refused exactly as before. A zero here says this corpus stopped exercising the case, not that
  the case is gone. Still 0 over the recording of 2026-08-12, with one prompt trimmed as before:
  the boundary separator lengthened `Annex I`, whose dropped characters went from 23 115 to 24
  066, and it is the only unit in the subset whose set of shown coordinates moved at all.
- **A footnote and a quoted act ran into the sentence they interrupt, and no longer do.** The
  2026-08-12 pass gave the verbatim form a line break wherever the markup opens a block, and it
  did not cover two tags, both read as inline because both sit *inside* a run of text: `NOTE`, a
  footnote, and `QUOT.S`, the quoted text of another act. Their content is a block all the same,
  and it was joined to the interrupted sentence with nothing, producing `CouncilRegulation (EU)
  2017/745` and `the following point is added:(i)` in MDR Article 118, and the same two shapes on
  the ESPR pair `32024R1781` to `02024R1781-20240628` that exposed it. The published Formex was
  read on both sides first and says neither: the citation appears once, inside a `NOTE` the
  extraction was inlining. Since 2026-09-01 the line breaks before such content and not after it,
  a second break there stranding the resumed sentence's closing full stop on a line of its own.
  Measured over the 44 committed packages: 2025 of 69 223 nodes moved, 509 of them top-level
  units, across 34 of the 44, and `NOTE` (1904) with `QUOT.S` (346) are the only tags outside the
  block set that hold a block child inside a unit subtree, so this is the whole class and not two
  instances of it. **The deterministic layer does not move at all**: the whole `EvalRun` over the
  committed corpus serialises to identical bytes on either side of the fix, verified rather than
  assumed, because the diff reads `comparison_text`, which separates at every boundary already.
  The flagship numbers are untouched. What moved is stored text, so 4 of the 55 pinned subset
  prompts changed key and were re-recorded, with 1 of the 20 judgements and the run set's
  Article 118 exchange; the 6 superseded recordings were deleted, nothing asking for them again.
  The published model-layer figures are unchanged over the new recording: citation grounding
  1.000, quote fallback 0.000, citation validity 1.000 over 179 keys, judged faithfulness 16 of 20
  (0.800). The one subset entry carrying a truncation marker is still `32017R0745@20260101
  Annex I` and still the only one, its dropped characters moving from 11 631 to 11 635 on the
  before side and 12 435 to 12 440 on the after, which is the inserted breaks and nothing else.
  `human review` reverted to `pending` on its own, the sample digest having moved with the prompt.
  Changelogs already published keep the text they were written with and are corrected forward, not
  rewritten: measured 2026-09-01 over 369 committed change files of an output repository, 246
  carry a run of this class.
- **An annex titled only by its number is stored with its subject as its heading, since
  2026-09-19.** Formex often titles an annex `ANNEX II` and names what it is about in the title of
  a group wrapping everything else, so the parser stored `ANNEX IX` where the document says
  `CONFORMITY ASSESSMENT BASED ON A QUALITY MANAGEMENT SYSTEM AND ON ASSESSMENT OF TECHNICAL
  DOCUMENTATION`. An annex with no subtitle now takes the title of the one unnumbered `GR.SEQ`
  that is the sole content of its `CONTENTS`, character for character, unless that title opens
  with a word that heads a division (`FOREWORD`, `PART`, `ENTRY`, in any case) or with a number,
  in which case it keeps its bare title. The list of division words is the site's own, held equal
  to it by a test. Measured over the 44 committed packages: of 323 annex elements without a
  subtitle, the rule stores a subject for 185, every one a top-level annex (all seventeen MDR
  annexes in each of its 8 packages, and REACH Annexes II, V and XIII), and declines 37, REACH's
  unnumbered `Appendices 1 to 6` under `FOREWORD` and Annex XVII's `Appendix 10` under `Entry 43`.
  No location moved and no stored text did. **The deterministic layer does not move at all**: the
  whole `EvalRun` over the committed corpus serialises to identical bytes on either side, verified,
  because no heading enters it. The heading is in the explain prompt, so 3 of the 55 pinned subset
  prompts changed key (MDR Annexes VIII, IX and I), with the run set's Annex IX exchange and 1 of
  the 20 judgements, the sampled `32017R0745@20260101 Annex I`: 5 recordings replacing 5, each
  prompt differing from the one it replaced in its heading line alone. They were recorded one
  missing key at a time, every other prompt replayed rather than asked again, and the provider's
  own usage prices them at USD 0.329 against an estimate of USD 0.30 to 0.70 (four explain calls
  USD 0.236, of which the run set's Annex IX took two requests for one schema repair; one
  judgement USD 0.093). No change was sent back by the gate. Citation grounding 1.000, quote
  fallback 0.000 and citation validity 1.000 over 179 keys are unchanged. **Judged faithfulness
  reads 15 of 20 (0.750) over the new recording**, where it read 16 of 20 (0.800) over the one it
  replaces: the judge now fails the re-recorded `Annex I` explanation, finding that one sentence
  says ECHA "may" consult two committees where the text says it "shall". That is one entry at
  n = 20 where an entry is worth 0.05, a verdict on new prose rather than on the old, and neither
  an improvement nor a decline of anything; neither rate is adjusted for the other. The one subset
  entry carrying a truncation marker is still `Annex I`, with the same dropped characters, since
  only its header grew. `human review` stays `pending`, the sample digest having moved with the
  header. Changelogs already published keep the headings they were written with and are corrected
  forward, not rewritten; the site already reads such an annex's subject from the second line of
  its stored text, and a changelog written after this date carries it in its own heading.
- **An amending article's own heading was read as the provision it points at, and no longer is.**
  Where an amending act states an instruction in prose instead of in a list, the instruction parser
  built the clause from the whole `ARTICLE` element, heading included, so the reference grammar met
  the amending act's own article number before the provision the sentence pointed at and read the
  first as the second. Since 2026-09-04 `TI.ART` and `STI.ART` are excluded from a clause beside
  the enumerator and the quoted text that were already there, and the clause is the instruction's
  own words. `source_ref` is untouched: it names the amending article the claim came from, which is
  provenance and was always right. Measured 2026-09-04 over the public changelog, every one of the
  82 claims that path has ever produced carried the amending act's article number, 81 of them
  naming a unit no other signal saw, 8 of them naming an article number larger than the amended act
  has articles; they land in 79 committed changelogs across 44 acts. Changelogs already published
  keep the text they were written with and are corrected forward, not rewritten, which is the
  posture the 2026-09-01 fix above took, so a page served today may still show a phantom unit. Over
  the committed corpus, scored offline from the fixtures, the disputed rate reads 13 of 101 changes
  (0.129) where it read 17 of 104 (0.163), `metadata_only_units` reads 3 where it read 6, the
  structural diff against the instruction parse reads P 0.917 / R 0.985 / F1 0.950 and macro F1
  0.531 over 13 transitions where it read P 0.875 / R 0.940 / F1 0.906 and macro F1 0.378, and the
  metadata against the instruction parse reads P 0.889 / R 0.955 / F1 0.921 and macro F1 0.455
  where it read the same four figures as the pairing above it. **Neither set is the other
  improved.** Three of the 104 were phantom units and were never changes at all, so the denominator
  differs, and the third signal now reads the amended act's article numbers where it read the
  amending act's, so the right-hand side of every pairing it enters is a different set of claims;
  the question each figure asks is unchanged. Both sets are published under their own dates, in
  `reports/eval/2026-08-13-ea13042.md` and `reports/eval/2026-09-04-984347f.md`, and neither is
  adjusted for the other. Localisation does not move in any component, pairing the structural diff
  against the metadata and never consulting the instruction parse; classification, the case count,
  `instruction_unread` and both parser counters do not move, and neither does the flagship, so no
  committed floor moved and only the two `source` strings did. What this does not fix is that an
  article on that path still yields one claim for the whole article: every alinea and paragraph is
  flattened into one string and one record is written from it, so an article stating two or three
  amendments in prose names at most one of them, and a collapsed instruction leaves nothing behind
  to count. `docs/limitations.md` carries that as the named gap it is.
- **An amending act's instructions were claimed in every window that act touched, and are
  scoped to one since 2026-09-05.** The third signal was read out of an amending act's own
  package whole, so an act amending a regulation over several consolidations had its entire
  instruction set attributed to each of them, however the act itself dated the orders in it. The
  consolidation window `(after, until]` now goes down to that signal as well as to the
  annotations: a record whose effect date the act's own text yields and which falls outside the
  window is out of scope for that transition and is not claimed there. Only the act's own text
  dates a record, never an annotation, because the metadata may say which document the third
  signal reads and must never say what it finds in it; intersecting the two would delete the
  cases where the instruction parse is the only signal corroborating the structural diff against
  silent metadata, and it is not done. A record the act dated nowhere is claimed exactly as it
  was before any date was read, which is the safe direction of every failure here and the reason
  the change is small. The signal's note now carries both counts, how many records the window
  excluded and how many carried no readable date, so an empty signal and a scoped one are told
  apart in the payload itself. Over the committed corpus, scored offline from the fixtures, the
  disputed rate reads 12 of 100 changes (0.120) where it read 13 of 101 (0.129),
  `metadata_only_units` reads 2 where it read 3, the structural diff against the instruction
  parse reads P 0.917 / R 1.000 / F1 0.957 and macro F1 0.538 over 13 transitions where it read
  P 0.917 / R 0.985 / F1 0.950 and macro F1 0.531, and the metadata against the instruction
  parse reads P 0.889 / R 0.970 / F1 0.928 and macro F1 0.462 where it read P 0.889 / R 0.955 /
  F1 0.921 and macro F1 0.455. **Neither set is the other improved.** One of the 101 was never a
  change in the window it shipped in, so the denominator differs, and the right-hand side of both
  pairings the third signal enters is a different set of claims; the question each figure asks is
  unchanged. Both sets are published under their own dates, in
  `reports/eval/2026-09-04-984347f.md` and `reports/eval/2026-09-05-6097989.md`, and neither is
  adjusted for the other. Localisation does not move in any component, pairing the structural
  diff against the metadata and never consulting the instruction parse; classification, the case
  count, `instruction_unread` and both parser counters do not move, and neither does the
  flagship, so no committed floor moved. The transition that moved is `32017R0745@20240709`, its
  amending act ordering an article into existence from a day six months past the far end of that
  window. What this does not fix is how rarely an act says when its own instructions apply.
  Measured on 2026-09-05 over a clone of the published corpus as it stood on 2026-08-14, 369
  events and 4,588 changes carrying 1,309 claims no other signal named, the window excludes 85 of
  them, 0.065, across 13 events: changes with no text on either side fall from 1,580 to 1,495,
  0.344 to 0.326, where removing the whole class would have taken them to 271. Only 0.183 of
  instruction records carry a date at all and four fifths of those come from the act's single
  date of application, so an act that states one date for everything is scoped exactly once and
  an act that states none is not scoped at all. That is a counted coverage gap and not a
  disappointment to be widened away: a rule that dropped a claim on a date nobody read would lose
  a finding to gain a smaller number. Where the act does date an instruction the scoping bites
  hard and correctly: `32019R2033` dates a deletion into one window in its own words, and that
  claim stays there, ships `disputed` against a structural diff that found nothing, and is the
  kind of disagreement this project exists to publish, while the same act's other orders stop
  appearing in two windows seven years apart. Changelogs already published keep the text they
  were written with and are corrected forward, not rewritten, so a page served today may still
  show a claim in a window its act dates elsewhere; the note on every committed payload is stale
  by its new counts as well, so the pass that corrects them will rewrite entries whose claims did
  not move.
- **An amending act's own dates are read from its notice as well as from its text, since
  2026-09-05.** Most amending acts enter into force *"on the twentieth day following that of its
  publication"* and never write that day, so the four tiers that read the act's own words had
  nothing to read and the whole instruction set of such an act carried no date at all. The day is
  published: the act's own CELLAR notice carries `RESOURCE_LEGAL_DATE_ENTRY-INTO-FORCE`, one
  element per date, each annotated with a type of date and a comment saying how the Publications
  Office arrived at it. On `32024R1860` the entry-into-force annotation reads `DATPUB V ART 3`,
  which is that office recording that it applied the act's own Article 3 to the publication date.
  That is the twentieth-day arithmetic, already done, by the authority that publishes the act, and
  reading it is not inference. It is checked against the one thing that can check it: on the same
  act the notice's application date is 10 January 2025, which is exactly the day the markup reader
  takes out of `<DATE ISO="20250110">` in that act's Article 3 and attaches to `AR 1 PO 1`. Two
  independent readings, one answer, and the agreement is asserted in the suite. The tier sits
  below the act's own words and above nothing, the notice is fetched in the composition root and
  reaches the parse as a value, and a default the markup reader withdrew stays withdrawn, because
  a second source cannot say which instructions an unattributable statement was about either.
  **What the annotation does not say is what the date covers**, and the whole safety of the read
  turns on that. Measured 2026-09-05 over the 295 tree notices in the disk cache and the 742 dated
  entries in them, every comment names the provision that *states* the date: on `32021R2117` all
  five name Article 6, that act's entry-into-force article, while the parts they stage sit in
  Articles 1, 2 and 3. So an entry marked as partial cannot be resolved onto an instruction
  coordinate, and an act carrying one publishes no act-wide answer at all rather than a date
  picked from several. 29 entries carry that mark in the type of date and a disjoint 262 in the
  comment; the `1001-01-01` that 17 of the notices write for a day a later decision will fix is
  outside the span an act's dates fall in and is counted rather than read. Of the 168 cached
  amending acts, 72 carry an entry the notice cannot place, and with them 2 406 of the 4 610
  instructions; 8 carry an implausible value. Every ambiguity resolves to unread and is counted,
  exactly as the tiers below it decided: under-scoping leaves a true claim in place, over-scoping
  deletes one.
  **The coverage figure moves and it is not the earlier one improving.** Over the disk cache as it
  stood on 2026-09-05, 168 amending acts and the 4 610 instructions they yield, the five tiers
  date 1 714 (0.372) where the four that read the act's own words date 585 (0.127) over the same
  acts and the same instructions; 113 acts are dated in full and 38 yield no date anywhere. The
  0.183 of 317 over 1 734 published earlier the same day was measured over a smaller cache, 84
  amending acts against 168, so it is a different denominator and not this figure before it moved.
  Both are published under their own dates and neither is adjusted for the other.
  **No published evaluation figure moves at all.** Scored offline from the fixtures, the disputed
  rate, `metadata_only_units`, both pairings the third signal enters, localisation,
  classification, `instruction_unread`, the parser counters, the model layer and the flagship all
  read exactly what they read before, and no floor was touched. What moved is six signal notes:
  `32008R0987`, `32020R0561`, `32023R0502`, `32023R0607`, `32025R2457` and `32026R1744` now report
  0 records undated where they reported 2, 26, 1, 6, 4 and 84, because each of those acts has a
  day and none of the 123 records falls outside the window that folded its act in. A re-score on
  the same date supersedes the earlier one, so `reports/eval/2026-09-05-8cb6d5f.md` is replaced by
  `reports/eval/2026-09-05-6097989.md` rather than joined by it, and the two carry the same
  figures.
  **Over the published corpus the tier withdraws nothing, and that is the measurement.** Measured
  2026-09-05 over the same clone of the corpus as it stood on 2026-08-14, 369 events and 4 588
  changes carrying 1 309 claims no other signal named: 963 of those claims, across 54 amending
  acts, gain a date they did not have, and every single one of them falls inside the window it was
  already claimed in. Not one claim is withdrawn that the act's own text had not already
  withdrawn. That is what should be expected of a corpus of consolidations, since a consolidation
  is dated at the day the amendment it folds in took effect, and it is worth publishing as a zero:
  the replay this scoping exists to stop is caused by acts that stage their orders across later
  windows, and a staged act is exactly the act whose notice cannot place its dates. The six acts
  whose thin coverage prompted the tier, `32019R0876`, `32021R2117`, `32024R2809`, `32023R2845`,
  `32019R0834` and `32019R2033`, read 0.023, 0.078, 0.091, 0.106, 0.000 and 0.776 after it,
  exactly what they read before. Their notices do carry their dates and every one of them is
  staged, and a second rule blocks them independently: their final provisions name the instruction
  article as an exception, so the markup reader guards it and no act-wide date of any provenance
  may reach the instructions drafted there. Widening either rule to reach them would date
  instructions the act deliberately took out of its own default, which loses a true claim to gain
  a number.
  **The blast radius of the scoping was re-measured while this was counted, and reads larger than
  it was published at.** Over the same clone, deriving each window from the payload's own version
  identifiers and each amending act from the payload's own instruction claims, so that all 369
  events resolve, the window excludes 151 of the 1 309 claims (0.115) across 76 events, where the
  reading published beside the scoping rule earlier the same day read 85 across 13 events. Nothing
  in the code differs between the two readings, which are the same question measured over
  different numbers of resolvable events, and neither is adjusted for the other. Changelogs
  already published keep the text they were written with and are corrected forward, not rewritten,
  so the note on every committed payload is stale by its undated count as well, and the pass that
  corrects them will rewrite entries whose claims did not move.
- **A deferral that writes out every point it defers is read to all of them, since 2026-09-05.**
  An amending act's final provisions state which of its own instructions take effect later, and
  `32021R2117` Article 6 states four such sentences that between them name twenty coordinates, each
  one written out: *"Article 1, points (8)(d)(i), (8)(d)(iii), (10)(a)(ii) and (38), shall apply
  from 1 January 2021"*. The reference grammar keeps the first coordinate at each nesting depth,
  which is right for an instruction clause pointing at one provision and wrong for a sentence
  listing several, so that statement resolved to `AR 1 PO 8` and the nineteen others were
  discarded. The reader then had to guard the whole of Article 1 against its own default, because
  it could no longer say which part of that article the date covered. **The defect was never the
  twenty points; it was the blast radius of the doubt.** Article 1 of that act drafts 200
  instructions and defers 19 of them, and guarding the article took the date away from all 200. A
  new grammar reads the subject of such a statement as the list it is, strictly: every fragment
  must parse, nothing may be left over, and a range (*"points (11) to (14)"*), a second act
  (*"as regards Article 104a of Regulation (EU) No 575/2013"*), a description
  (*"containing the provisions on own funds"*) or a list written in the sub-list below
  (*"The following points of Article 1 … :"*) is refused entirely and read exactly as it was
  before. Nothing is resolved optimistically: this removes an ambiguity rather than starting to
  guess at one, and every refusal that refused before still refuses, each with a test.
  **The staged notice is the second half of it.** An act whose notice dates part of it separately
  publishes no act-wide answer on the notice's own account, because the notice never says which
  part; that rule was published on 2026-09-05 and stands. It is not the only document that can
  say. Where every dated statement of the act was read in full and the days those statements
  attribute to coordinates cover every day the notice staged, the staging is placed and the act's
  own entry into force stands for the rest. Only a statement read in full may place a day: one
  read to its first coordinate has left the reader with the same not-knowing the notice has, and
  two of those do not make an answer. Over the disk cache as it stood on 2026-09-05, 4 of the 72
  staged acts are placed this way, `32021R2117` among them at 7 December 2021.
  **The coverage figure moves and it is not the earlier one improving.** Measured 2026-09-05 with
  `scripts/validation/instruction_effect_dates.py` over the same 168 amending acts and the same
  4 610 instructions the notice tier was measured over that morning, the tiers date 1 956 (0.424)
  where they dated 1 714 (0.372), the notice supplying 1 346 where it supplied 1 129. That is one
  cache read under two rules, not one number improving; both are published under their own dates
  and neither is adjusted for the other. Of the six acts whose claims repeat across windows,
  `32021R2117` reads 1.000 where it read 0.078 and `32019R2033` reads 1.000 where it read 0.776;
  `32019R0876` (0.023), `32023R2845` (0.106), `32024R2809` (0.091) and `32019R0834` (0.000) do not
  move at all, each of them stating a deferral this grammar refuses, and that is published as
  measured rather than widened away.
  **No published evaluation figure moves.** Scored offline from the fixtures, the disputed rate,
  `metadata_only_units`, both pairings the third signal enters, localisation, classification,
  `instruction_unread`, the parser counters, the model layer and the flagship all read exactly
  what they read before, and no floor was touched. What moved is one signal note: `32024R1860`
  now reports 0 records undated where it reported 13, its Article 3 deferring both the points it
  names instead of the first, and the day its notice publishes reaching the other 13. A re-score
  on the same date supersedes the earlier one, so `reports/eval/2026-09-05-73d375c.md` is replaced
  by `reports/eval/2026-09-05-6097989.md` rather than joined by it, and the two carry the same
  figures.
  **The corpus blast radius was re-measured, and the script that measures it is now committed.**
  `scripts/validation/instruction_claim_scoping.py` takes each event's window from the payload's
  own version identifiers and each amending act from the payload's own instruction claims, counts
  the top-level units the third signal alone claimed, and asks which of them the window would
  exclude today. Run against a clone of the published corpus at `efd21ab`, the corpus as it stood
  on 2026-08-14, it reproduces **151 of 1 309 (0.115) across 76 events** on the code as it stood
  before this change, which is the second of the two readings published on 2026-09-05 and not the
  first. The first, 85 across 13 events, was the same question over a much smaller set of events
  the measurement of the day could resolve; it stands under its own date and is not corrected
  here. With the deferral read in full the same script reads **164 of 1 309 (0.125) across 80
  events**, published under its own date beside both. Changelogs already published keep the text
  they were written with and are corrected forward, not rewritten, so a page served today may
  still show a claim in a window its act dates elsewhere.
- **A touched unit carrying no text was counted substantive, and is counted in its own bucket
  since 2026-09-05.** The corroborator appends one change for every unit another signal named and
  the structural diff never saw, and the diff is the only signal carrying text, so such a change
  has a location, a kind, `disputed: true` and nothing quotable at all. `substantive` was computed
  as every touched unit that was not date-only, so it covered them. It is now every touched unit
  that is neither date-only nor textless, and the units it no longer covers are counted as
  `textless` and printed on the count line, in the Markdown header and in the Atom summary as
  `with no text`. Measured 2026-09-05 over the 446 committed events of the public changelog and
  their 5 259 touched units: `substantive` reads 3 414 where it read 5 218, and `textless` is
  published for the first time at 1 804, 34.3% of the 5 261 changes. **This is not the corpus
  having shrunk and no row was dropped**: `touched` reads 5 259, `date_only` 41 and `disputed`
  2 865, each unchanged, and the three buckets sum to the touched count. The question the word
  answers changed, from "not date-only" to "not date-only and carrying text", so the two readings
  are two definitions rather than one number improving, both are published under their own dates
  and neither is adjusted for the other. 148 events change their count line and 26, every unit of
  which is of this kind, state that in a clause in place of the three-way split, in their first
  line, their title, their meta description and their feed entry's title; no permalink and no Atom
  entry id moves, so nothing renotifies. No published evaluation figure moves with any of it,
  nothing in `eval_` reading these counts, no cassette moves and no faithfulness sign-off is
  affected; the flagship AI Act event and the MDR postponement the goldens are built on carry no
  such unit, so their numbers are identical either side. `schema_version` is `1.1` for documents
  written from this date, because a consumer summing `substantive` and `date_only` to get
  `touched` was right before it and is wrong after, which is exactly what a version is for; the
  446 already published say `1.0`, still validate, and read back with `textless` at 0 and the
  `substantive` their own run computed. The site reads these counts off the committed document and
  is forbidden from recomputing them, so a page served today still shows the older split until the
  document behind it is rewritten, which is the corrected-forward posture the two fixes above take.
  The curated reason those changes ship with lost the one backtick pair in it on the same date: it
  is stored on a published document and is read into Markdown, into JSON and into an HTML page
  that escapes what it is given, so only one of the three surfaces would have read a fence as
  anything but two stray characters. The 1 804 stored copies are corrected forward with the counts.
- **An explanation records what it was shown, from 2026-09-05, and no earlier one is given a
  record it cannot have earned.** Every stage of this loop is deterministic and free to recompute
  except the model call, which is paid, non-repeatable and written *about* a particular pair of
  verbatim texts. The two extractor fixes above moved stored text, so prose written before them
  describes evidence the pages no longer show, and nothing in a payload said what the writer had
  been shown: the only way to ask which explanations went stale was to re-parse the whole corpus
  and diff it against every committed document. A change written from this date carries an
  `evidence` digest, `sha256` over its canonical location and its two verbatim texts in that
  order, NUL-separated and UTF-8 encoded, with an absent side tagged apart from an empty one. It
  digests the **evidence and not the prompt**: a reworded instruction, a moved header date or a
  renamed citation key does not make a shipped sentence describe text that is no longer there,
  and a changed verbatim text does. `schema_version` is `1.2` for documents written from this
  date, because a consumer reading a missing digest as "unchanged" would be wrong about every
  document published before it; adding the field alone would not have been a bump. **Nothing is
  retro-fitted.** The digest states what one call was shown, so it is written by the run that made
  the call and carried over untouched by any repair that does not re-ask, exactly as `detected_on`
  is; a repair that does re-ask records the one change it asked about and leaves every sibling as
  it found it. The 5 261 changes already published carry none and read as provenance unknown,
  which is a counted state in the register of `ApplicabilityUnknown` and not a gap to fill in:
  deriving one from a payload's own stored texts would assert a fact about a call nobody
  witnessed.
- **The join rule the verbatim form rests on is asserted over every committed package, since
  2026-09-05.** The 2026-09-01 fix rested on a claim measured that day, that `NOTE` and `QUOT.S`
  were the only tags outside the block set holding a block child inside a unit subtree. Nothing
  held that true afterwards, and a run-on is not malformed, raises nothing and passes every schema
  and type check here, so a fixture or a fetched package could reopen the class in silence. The
  parser now counts, on every parse, any element outside both sets that holds a child either set
  would break the line before, as `ParserCoverage.undetached_blocks`: a counted coverage gap
  naming the tag, never an exception, with the text still shipping joined the conservative way an
  unrecognised tag always is. Both sets count on the inside, not just the block one: a wrapper
  outside them gets no break of its own, so a `NOTE` sitting first inside it opens on a line
  nothing has opened and runs into the sentence before it, which is the 2026-09-01 defect wearing
  one more layer. The invariant reads empty over all 44 committed packages, every parent of a
  `NOTE` or a `QUOT.S` in them being a block element itself. **The symptom scan beside it ships two
  rules of the three proposed, and says why.** A bracketed enumerator welded to the full stop,
  colon or semicolon before it (`added:(i)`) reads 0 over those packages, and two word halves
  welded at a case change (`CouncilRegulation`, two letters required on each side) reads 0 with an
  empty allowlist. The wider forms are not shipped and the measurements are the reason: any word
  character butting against an opening bracket fires 18 673 times, all of it ordinary drafting
  (`Article 114(3)`, `test(s)`), and any lower-to-upper transition inside a word fires 3 074 times
  over 34 distinct words, every one of them chemical nomenclature or a unit (`vPvB`, `pH`, `kPa`,
  `decaBDE`, `mL`), an allowlist that would grow with every re-pinned REACH annex. A guard nobody
  trusts is worse than no guard.
- **The stale set is measurable, and the script that measures it is committed.**
  `scripts/validation/evidence_staleness.py` re-derives both versions of every committed event
  through today's parser off the shared disk cache, and reports per change whether the evidence
  matches, differs, or cannot be derived. It calls no model, writes nothing and is offline unless
  `--fetch` is passed. Run against a clone of the published corpus at `e007d1e`, the corpus as it
  stood on 2026-09-05: **5 261 changes, of which 4 602 match, 539 differ and 120 cannot be
  derived**, the last being 17 consolidations the disk cache does not hold. 1 804 of the matches
  are textless changes, which carry no evidence on either side and so cannot go stale. **240 of
  the 446 transitions carry at least one differing change**, and those changes hold 137 627 136
  characters of stored evidence between them, of which 17 616 892 fall inside the 40 000-character
  prompt cap and would actually be sent. Every change in that reading has unknown provenance, so
  the left-hand side is the payload's stored text rather than a witnessed digest, and the script
  counts the two bases apart. This reading answers a different question from the two blast-radius
  readings published on 2026-09-05 for the instruction scoping (85 and 151, then 164, of 1 309):
  those count claims a window withdraws, this counts explanations whose evidence moved. All of
  them are published under their own dates and none is adjusted for another.
- **The published corpus was rewritten on 2026-09-05, so the entries say what the code produces
  today.** The corroboration repair walked all 446 committed events and rebuilt the 337 whose
  third signal can be recomputed from the payload alone, an event qualifying when its committed
  instruction signal was available and its claims name exactly one amending act. The window that
  signal is scoped to is read off the event's own version pair, a consolidated identifier being
  `<celex>-<YYYYMMDD>`, so the pass scopes exactly the window that was published and reads
  neither a clock nor a version inventory to find out which one that is. **313 claims were
  withdrawn across 27 events**, every one of them a unit only the unscoped instruction parse
  ever named, and **6 changes stopped being disputed**. Nothing was added anywhere: no event, no
  unit, no claim, and no file changed its name, so no permalink and no feed entry id moves. Of
  the 337, **225 had a claim move and 112 changed only in what the signal's note reports**, that
  note now carrying the two window counts, so an event whose claims stood still is rewritten by
  the suffix alone. 1 394 changes with no text had their stated reason restated from the
  constant rather than carried from the document: nothing was ever asked about such a change, so
  the only sentence it holds is this project's own, and the wording corrected the same day
  reaches the events already published instead of standing in them. Every rebuilt event is
  written at `schema_version` 1.2 with its counts recomputed, `textless` among them. **No model
  was called and nothing was spent.** The pass reads the amending acts' packages through the
  shared disk cache and never touches `ExplainSettings`, and the repair record it wrote on each
  event records zero requests, zero tokens and zero schema repairs. Measured over the whole
  corpus either side of it:
  5 261 changes before and 4 948 after, of which 1 804 and 1 491 carry no text (0.343 and 0.301)
  and 2 865 and 2 558 ship disputed (0.545 and 0.517). **Neither pair is one rate improving.**
  The right-hand side of each is a different set of claims, the question each figure asks is
  unchanged, and neither reading is adjusted for the other. The site reads its counts off these
  documents and is forbidden from recomputing them, so it shows none of this until it is rebuilt
  from them. The dated entries above are left as they were written, each being true of the day
  it describes.
- **An explanation written about text a parser fix has since corrected can be asked again, and
  only that explanation.** `emendrix repair evidence` re-fetches, which its two siblings must
  never do: `repair explanations` rebuilds its prompt from the committed payload precisely so
  that it never describes a document the page does not show, and `repair corroboration` never
  touches stored text at all, so pointed at this defect the first would ask again about the same
  corrupted text and the second would carry it over. The defect is in the stored evidence, so the
  verb parses both versions again through the shared disk cache, re-derives the delta, merges it
  with the two signals the payload already carries, and then decides per change. Evidence that
  still reads as it was published keeps its sentences, its gate decision and its citations
  untouched and costs nothing; evidence that moved is asked about again, about the corrected
  text, and gated against both trees, so this is the one repair whose record can say
  `coordinates_checked: true`; a change today's delta no longer holds is withdrawn; and one it
  holds that the entry does not is asked about and counted apart, because the two answer
  different questions. Which of those a change is, is decided by the comparison
  `scripts/validation/evidence_staleness.py` already measures the corpus with, lifted into
  `emendrix.repair.staleness` and imported by the script, because two notions of "differs" would
  drift within a month. **Three rules bound what a pass will do.** A change the model fails on
  again keeps its sentences *and* the stored text they were written about, since correcting one
  without the other would leave a reader prose about one text beside another and would leave the
  next pass unable to see the change is still stale; it is counted as remaining and never
  reported as repaired. `--limit` counts changes, and an entry is asked about in full or not
  started, for the same reason. And a transition today's parse cannot produce is counted, named
  and left exactly as it is. A digest is written only for a change the pass itself watched a call
  for, so every sibling keeps the provenance it arrived with, which for the corpus published
  before 2026-09-05 is none. Where an entry's own digest proves its sentences were written about
  the text today's parser produces, a stored text that has drifted from it is corrected with no
  call at all and counted apart from the re-asked.
  **Priced before it ran, on 2026-09-05**, against a clone at `351bf4c`, the corpus as the
  corroboration pass of the same day left it. All 446 entries re-derived: none of the 17
  consolidations the disk cache had been missing refused, so no transition was left unread. Of
  the 4 948 changes, **557 differed, across 247 of the 446 transitions**; every other change with
  text still read as the evidence it was published with. **No unit was added and none was
  withdrawn anywhere**, and no change newly carried no text. The prompts held **20 029 173
  characters**, about 8 901 855 input and 195 507 output tokens at one call per change, which the
  USD 2.00 and USD 10.00 per million tokens this repository has on file for
  `openrouter:anthropic/claude-sonnet-5`, checked 2026-08-08, priced at **about USD 19.76**, a
  floor counting neither the gate's one retry nor a schema repair. **That reading is not the one
  of 539 of 5 261 published earlier the same day**, which the validation script took before the
  corroboration pass withdrew 313 claims and rewrote 337 entries, and which counted 120 changes
  it could not derive at all; the denominator differs, the underivable are now derived, and
  neither figure is adjusted for the other. The zeroes for added and withdrawn are not a re-parse
  finding today's delta unchanged in every respect: the merge holds today's diff against the
  signals the payload already carries, so a unit only a signal ever named is re-created exactly as
  it was published, and what the zeroes say is that the diff itself now finds the same units the
  published entries hold.
- **The pass ran on 2026-09-05 and cost about USD 18 against an estimate of USD 19.76.** It went
  in three tranches, priced against the provider between each, and **472 of the 557 changes were
  re-explained across 206 rewritten entries**. Every one of the 557 was asked about at least once.
  **85 changes across 66 entries still differ and were deliberately left exactly as published**,
  text and prose together: the model failed on them again, which is counted and is never reported
  as repaired, and keeping the pair intact is what lets a later pass still see them as stale. The
  identifiers held: **no entry's act, version pair or `detected_on` moved, and no file was added,
  removed or renamed**, so nothing a permalink or a feed id is derived from can have changed; 240
  files moved, being 206 payloads and the 34 act changelogs they sit in. **3 054 changes inside
  the rewritten entries kept every byte**, prose, citations and gate outcome included, verified
  against the versions they replaced rather than counted, and **not one explanation moved on a
  change whose text did not**. 472 evidence digests were written, one per change this pass
  watched a call for, each verified to be the digest of the change it names; every other change
  carries the provenance it arrived with, which for this corpus is none.
  **On the estimate.** The provider billed **USD 16.25** for the second and third tranches, read
  from its own credit meter; the first was not metered there and its repair records price it at
  **USD 1.43**, so the pass cost **about USD 18**, under a floor of USD 19.76 and well inside the
  USD 40 ceiling it was authorised against. The floor held despite counting neither of the two
  things that did happen: the written entries record **574 requests for 500 changes addressed,
  102 of them schema repairs**. What made up the difference is the character-to-token assumption:
  the estimate reads 2.25 prompt characters per input token, measured 2026-09-04 over 71
  exchanges, and this pass recorded 7 624 638 input tokens where that ratio predicted 8 901 855
  for fewer requests. **The estimator undershot by a factor of two on the recorded run of
  2026-09-04 and overshot by a tenth here**, so it is a floor with a real spread rather than a
  reliable multiple, and the spread is what a reader should carry rather than either number.
  Nothing was pushed, no site was rebuilt and no feed was reissued: the corrected entries sit in
  the output repository until the hostname move, so that the feeds reissue exactly once.
- **The site took its own name on 2026-09-05, and every Atom id moves with it, once.** An entry's
  `<id>` is the address the event is published at, `{site_url}/acts/{slug}/#{key}`, and
  `--site-url` is the one absolute base the whole build has: it feeds the entry id and its
  alternate link, the feed id and its `rel="self"`, the canonical, `og:url`, every JSON-LD `url`,
  every sitemap `<loc>` and the `Sitemap:` line of `robots.txt`. Pointing it at emendrix.eu moves
  every one of them, and the first rebuild at the new base reissues them all in one poll.
  **Counted from the feeds as served on 2026-09-05, before the move: 87 feed documents carrying
  979 `<id>` elements, of which 87 are the feeds' own ids and 892 are entry ids.** The 892 are 446
  events counted twice, each carried in its own act's feed and in the feed of every act, so a
  reader subscribed to the global feed is handed 446 entries a second time and a reader subscribed
  to one act's feed is handed that act's events again. **The reissue was decided, not
  discovered.** The alternative was to keep minting ids under the old address for ever, which is
  what the rule this project established says: an id keeps the address it was published at and a
  link follows the content, which is why the day the site grew a page per event moved every
  `rel="alternate"` and not one `<id>`. It was rejected because honouring that rule across a
  hostname move means carrying a second absolute base in the configuration for ever, and resting a
  permanent promise on a name the project does not own, where the new name is its own. The
  redirect this move needs either way is what keeps the older addresses alive: the old address
  answers `301` to the same path on the new host, permanently and indefinitely, so every link
  already published and every id already delivered still resolves. The published copy on `/feeds/`
  states the date and what a subscriber paid rather than quietly dropping a claim it can no longer
  make, and the module that mints the ids records that the base is the one part of an id that can
  move. Nothing else about an id moved: the entry key is still the version the event produced, and
  no event, change, permalink fragment or file name in the output repository was touched by any of
  it.
- **A model failure ships as a stated reason, and the verbatim fallback deliberately does not
  cover it.** A live call can fail in ways the pipeline does not control: a timeout, a refusal, a
  rate limit, pydantic-ai's schema-repair budget exhausted. Since 2026-08-31 every such failure
  is one first-class state, kind `model_failed`, shipping one curated sentence in the register of
  the rest of the output and counted in the report's reason breakdown beside the cap's refusal;
  the exception's class and message go to the operator's log and never to a stored field. Before
  that date the exception's own text shipped in the `unexplained` field, and the published
  changelog carries the two measured instances, `Art. 25` and `Art. 57` of the AI Act event
  `02024R1689-20260727`, until that repository is amended; no committed document in this
  repository carries one, verified 2026-08-31 by searching every golden, report and cassette for
  library exception names. The gate's verbatim quotation was considered for this case and
  rejected: the fallback replaces a claim the gate rejected, a change that never got an
  explanation made no claim, the texts a quotation would repeat already ship with the entry, and
  counting a failed call into `fallback` would fold provider availability into the quote-fallback
  rate, which measures citation failures. Whether the same two provisions fail again on a
  re-record is unknown and left unanswered on purpose: a failed exchange is never recorded, a
  cassette holds only a well-formed answer, and answering would cost a recording about a question
  no published figure depends on.
- **A provider that never answered leaves the entry unfinished, since 2026-09-04.** The kind
  above settles a change: the model answered and the answer was unusable, which is a fact about
  that change. A refused or unreachable provider is not, and until this date it was counted the
  same way. That mattered because `backfill.emitted` resumes on the payload file existing, so an
  installation whose provider credit ran out mid-run published the gap once and then skipped past
  it on every later run. `provider_unavailable` is now its own counted kind, reaching the payload
  as `unexplained_kind`, and `OutputRepo.holds_finished` reads the file rather than only looking
  for it, so a later backfill completes what an interrupted one left. An unrecognised HTTP status
  settles the change rather than marking it unfinished, because settling one wrongly costs a
  thinner entry once while the other way costs a re-run on every backfill for ever; an unreadable
  payload settles for the same reason. Entries written before this date carry no such field and
  read as finished, which is correct: nothing structural separates them from older entries whose
  reasons predate any counter, so clearing them is a one-off rather than something this can infer.
  Measured 2026-09-04 over the public changelog: 43 entries, 176 changes across four chemicals
  acts, carry a provider refusal that no later run would ever have revisited.
- **The schema-repair budget is two attempts since 2026-09-04, and was one before.** Measured the
  same day over the 5 336 changes the public changelog then held, 90 shipped with no explanation
  because the budget ran out, 2.8% of the 3 213 that reached the model. The character counts of
  the failed and the explained changes overlap heavily and the largest act sits on the base rate,
  so the failure reads as stochastic rather than as a property of a change, and a second attempt
  is cheaper than the gap it prevents: a repair costs one request, a failure costs the whole call
  and returns nothing. Re-running those 90 was considered and rejected. The unit a re-run replaces
  is a whole transition, so recovering them would re-explain 1 979 changes to fix 90, and because
  the model is not deterministic it would rewrite 1 889 explanations that are already correct.
  `emendrix repair explanations` is what replaces the change instead of the transition, so those
  1 889 keep their bytes; the 90 stay in the published record until a pass is run against it, and
  the failure being stochastic means a pass is expected to leave a few of them still unexplained.
- **All ninety were asked again on 2026-09-04, in two passes, and eighty-nine of them now carry
  prose.** The first pass reached fifteen: 14 changes across 11 entries got sentences and 1 failed
  a second time. The other seventy-five were unreachable, because the repair selects on the counted
  kind `model_failed` or on the curated sentence above and that sentence has existed only since
  2026-08-31; those seventy-five predate it and carried the provider library's own error text in
  `unexplained`, which a reader saw on the page. `emendrix repair unexplained` restated them in the
  register the rest of the output is written in and stamped the kind beside them, matching one
  exact string and an empty kind rather than a prefix, since the same field carries the ordinary
  reason of every other unexplained change. That pass calls no model and opens no adapter: 75 notes
  across 40 entries in 19 acts, after which no published page renders a library exception name at
  all. A second explanation pass then repaired 75 of the 76 changes that had become selectable,
  the seventy-sixth being the one the first pass had already failed on and which is free to try
  again.
  **No explanation that already existed was rewritten in any of it.** Across the 40 entries the
  second pass wrote there are 2 345 changes, of which 75 gained sentences and 0 that already had
  them moved by a byte; in the densest, a Capital Requirements Regulation entry of 293 rendered
  change blocks, exactly the 3 repaired blocks moved. `detected_on` is carried over everywhere,
  because a repair is not a detection. **A repaired explanation was produced by a call the entry's
  own `explain` block does not count**: that block records the run that first wrote the entry, so
  the repair records itself beside it with its own usage and a `coordinates_checked` flag that
  reads false, this repair holding neither provision tree and an unrun check never being allowed
  to read as a passed one. Measured cost was USD 2.66 against a floor estimate of USD 1.41, the
  difference being 52 schema repairs across 127 requests for 75 changes, which the estimate states
  it cannot count.
  **One change still has no explanation and three notes are deliberately left as they are.**
  `AR 14` exhausted the repair budget twice and keeps the sentence it shipped with, which is one in
  seventy-six and in line with the measured rate of this failure. Separately, three changes in
  `32014R0600`, `32014R0806` and `32017R0745` carry a note naming a second library shape, a
  connection error, and the restatement counts them and refuses to write them: that is a provider
  that could not be reached rather than a model that answered badly, so `model_failed` would claim
  an answer that never came and `provider_unavailable` would make `holds_finished` reopen those
  entries and re-run three whole transitions whose explanations are already correct. Naming them
  wrongly is worse than leaving them named as they are, so they stay, counted and stated, until
  something establishes what they should say.

- **Explanations can still outrun their evidence, and the shape of it has changed.** The hand
  review of 2026-08-08 over the prose that shipped then marked 3 of 20 entries unfaithful at the
  truncation marker. That count was published as one class and it was three different things, and
  separating them is the finding rather than the count:
  - The AI Act's `Art. 57` wrote "the text is truncated before further differences in paragraphs
    12 and 14 can be described". Paragraph 14 was in that prompt's own `SUB-PROVISIONS THAT
    DIFFER` line; paragraph 12 was in neither that line nor anything the diff localised, its
    after-side text lay past the marker, and its before-side text was fully visible. Nothing the
    model was shown could establish that paragraph 12 differed, and the difference was asserted
    anyway. That is the real one. At the raised cap the same provision ships whole and the reading
    of 2026-08-09 ticked it.
  - The MDR's `Art. 78` named `Art. 78(14)(1)` and `(2)`, both listed verbatim in that prompt's
    `SUB-PROVISIONS THAT DIFFER` line, and explicitly declined to describe them. It described
    nothing past the marker: the sentence rested on the pipeline header rather than on the two
    texts, and the reviewer, who was shown the two texts alone, marked it unfaithful. They
    answered the question they were asked and answered it correctly. The defect was in the
    question. The prompt prints the header precisely so the model relies on it, while the two
    auditors were shown less than the writer had, so the setup was measuring the pipeline twice
    and reporting the second reading as a model failure. Widening the evidence base is what
    settled it, and the verdict stands as recorded against the question it answered: no verdict a
    reviewer wrote is ever re-scored under a later question.
  - REACH's `Annex XIV` claimed the entry list otherwise appeared unchanged when both texts were
    truncated at different points. That one is its own limitation, below. So one of the three was
    a defect in the prose, one was a defect in the measurement, and one was a defect in the prose
    of a kind nothing checks. The reviewer's verdicts stand exactly as recorded and the
    hand-reviewed rate for that reading stays 15 of 20. What replaced them is not an improvement
    of the same thing: read on 2026-08-09, no entry of the sample describes anything past a
    marker, and the two entries that failed failed over text fully visible on both sides, one
    compressing a list of delegated powers into a broader one and one opening by asserting the
    opposite of what its own second half says. That is the failure mode a bigger cap cannot touch,
    and no deterministic check in this project covers it. The reading of 2026-08-13, over the
    recording that ships, found three failures and none of them describes anything past a marker
    either: all three overstate what text fully visible on both sides says.
- **An exhaustiveness claim over unshown text is checked by nothing.** A sentence saying that the
  rest of two texts agree, "otherwise unchanged", "and beyond", "the remainder", is unverifiable
  from evidence that was cut, and REACH's `Annex XIV` on the recording of 2026-08-08 is the
  measured instance: both sides truncated at different points and the entry list asserted
  otherwise unchanged. The obvious check was considered on 2026-08-08 and **rejected**: it reduces
  to a hand-authored phrase list over an open-ended semantic class, and a heuristic wearing a
  deterministic costume is worse for this project than a gap it admits to. Diff-anchored windowing
  in place of the prefix cap was rejected the same day and for a concrete reason: on `Annex XIV`
  the structural diff localised nothing finer than the annex itself, so there was no window to
  anchor to. The raised cap reduces the exposure and does not close the gap. The shape is still
  present on the reading of 2026-08-09, in four of the twenty entries, and what changed is that
  all four now stand over untruncated text, so each is a claim a reader can walk end to end; two
  were walked and survived. A claim a reader can check is not a claim a machine checks.
- **The unsupported-coordinate count is a floor, and a low one proves little.** The gate counts
  the paragraph coordinates a shipped sentence names that neither the structural diff localised
  nor the capped evidence contains: 0 over the recording of 2026-08-08, 1 over the recording of
  2026-08-09, and **0 again over the tree as it ships**, over two further recordings of
  2026-08-12. The one sentence that ever produced the 1 was on `32017R0745@20170505` `AR 2`, and
  neither replacement names an article coordinate at all, so the check has nothing to catch rather
  than nothing to complain about, and the count is back to proving less than the 1 did. It
  undercounts by construction. The recogniser is deliberately conservative and a mention it misses
  is never counted; a coordinate whose own text is visible on one shown side counts as supported
  however wrong the sentence naming it is. And a low number after the cap raise is substantially a
  fact about the corpus rather than about the check: at a cap the texts rarely overrun, nearly
  every coordinate is visible, so the prompts have largely stopped exercising it and synthetic
  tests are what keep it able to fire. The one instance it has ever produced was a notation
  mismatch, a sentence citing "point (30) of Article 2(1)" of a path the markup spells `AR 2 ALN 1
  PO 30`, on an entry the reviewer ticked. That is why the check counts and never drops, and why a
  zero here is never read as the check having passed.
- **The shipped changelog carries no applicability note at all.** The gate drops a note that is
  not a verbatim quotation of the after text as the model was shown it, and the count reaches the
  output. That check is not what emptied the field: the recording that ships writes no note on any
  of the nine changes of the MDR postponement, so `notes_dropped` is 0 across both the run set and
  the subset because none was written rather than because every one passed. An earlier recording
  wrote three, of which `Art. 59` was a verbatim quotation and would have survived the check, and
  the committed golden (`tests/output/golden/mdr-changelog.md`) has carried none since. Prompt
  rule 7 calls the note optional and usually omitted, so this sits inside what was asked for; it
  is still a reader-visible loss, and it is named here rather than left to be noticed. Three
  recordings in a row have written none, the third over prompts carrying the repaired verbatim
  text, so this is the expected behaviour of the pinned model on this prompt rather than one run's
  accident.
- **Every model-layer figure describes one recording of one subset by one pair of models.** The
  committed cassettes are recorded against `openrouter:anthropic/claude-sonnet-5` as the explainer
  and `openrouter:openai/gpt-5.6-sol` as the judge, and each file declares `"synthetic": false`.
  The set of 2026-08-09 was superseded on 2026-08-12: the boundary-separator fix moved every
  stored text, so all 55 pinned subset prompts, the 9 of the MDR postponement, the 4 pinned prompt
  shapes and all 20 judgements were recorded again that day, and the superseded files were
  deleted, because a recording nothing will ask for again is a number about a prompt the project
  no longer sends. Two earlier dated exceptions inside the 2026-08-09 set are now history rather
  than live: one exchange and its judgement on 2026-08-11 for the instruction-scope fix, and three
  exchanges plus one judgement earlier on 2026-08-12 for the `disputed` correction. None of it is
  a claim about models in general. The explanation-faithfulness rate is the weakest number
  published: 16 of 20 (0.800), which is one model's opinion of another's sentences at n = 20,
  where a single entry moves the rate by 0.05. From 2026-09-19 the published rate was 15 of 20 (0.750), over the
  recording in which the annex-subject heading re-recorded three subset explanations and one
  judgement; the entry above dated that day says what moved. Since 2026-12-26 it is 14 of 20
  (0.700), over the recording the entry below of that date describes.
- **The published faithfulness rate has been 0.800, 0.850 and 0.800 in turn, and no two of those
  are comparable.** Nothing in the sequence is evidence that the model improved or declined, and
  it must never be published as though it were. Three things have moved under it, and each changes
  what the number means rather than what the prose is worth. The question widened on 2026-08-09 to
  ask whether every sentence follows from *the evidence the writer was given*, header included,
  where it had asked about the two texts alone; the character cap rose from 8 000 to 40 000 the
  same day, so all but one entry of the sample now shows whole provisions on both sides; and on
  2026-08-12 the stored verbatim text stopped running words together across block boundaries, so
  every prompt and every judged text is a different string. A rate answering a narrower question
  over shorter evidence is not the same measurement, and a rate over new prose about repaired
  evidence is not the previous one moving. The hand-reviewed rate moved with the question too, 15
  of 20 (0.750) on 2026-08-08 against 18 of 20 (0.900) on 2026-08-09, over samples that share 10
  of their 20 units, and it is not a trend line either. Two readings under the widened question
  have followed, 18 of 20 (0.900) on 2026-08-11 and 17 of 20 (0.850) on 2026-08-13, and that 0.850
  is not the 0.900 declining: they read two recordings of different prompts, at n = 20 where a
  single entry is worth 0.05, and neither is adjusted for the other. The reading of 2026-08-09
  concluded that the widened question moved nothing on its own sample: no entry there rests a
  coordinate on the header alone, so every tick is one the narrower question would have produced
  too. Every number is published as measured, under its own date, none is adjusted for another,
  and every verdict stands against the question it answered. A fourth judged rate followed on 2026-09-19, 15 of 20
  (0.750), when the judge failed the re-recorded MDR `Annex I` explanation after its prompt's
  heading line changed. It is not the 0.800 declining either: it is a verdict on new prose, at
  n = 20 where that one entry is the whole difference.


- **A `<lastmod>` in the future was published until 2026-09-16, and a sitemap index is served
  from that date.** `event_dated` reads the day an amendment takes effect, and a consolidation is
  routinely notified before it applies, so the corpus hands the sitemap dates that have not
  arrived. Counted on the sitemap as served on 2026-09-16: 13 of 3380 locations carried a
  `<lastmod>` ahead of the build that wrote them, dated 2026-09-21 and 2026-10-01, and four of
  those were the home page, the roster, the feeds page and the amendments index, which take the
  newest date on the site. A page's content cannot have moved after the build that wrote it, so
  such a date is now left out and the newest date the build can stand behind is published in its
  place; where a page has none, it carries no `<lastmod>`, which is the answer a quiet act already
  gets. Clamping to the build date was rejected: it would stamp the affected URLs with the one
  value the sitemap refuses to publish, and a rebuild that changed nothing would tell a crawler
  the whole site had. **This is not a crawler having rejected the sitemap.** The file validated
  against the published schema on either side of the change and was read whole by other crawlers
  throughout; a date ahead of the reader is a field a crawler discards, and a sitemap it distrusts
  the field across, never a document it fails to parse. Alongside it, `sitemap_index.xml` is now
  written beside `sitemap.xml` and `robots.txt` names the index instead: one address for a search
  engine to keep, behind which the sitemap may be split or renamed without that address moving.
  No deterministic figure moved and no page or feed did; the golden moves by three files, the two
  discovery files and the new index.

- **A site build can reuse the comparisons it made before, since 2026-10-07, and writes the same
  bytes either way.** The before and after texts of a committed entry never change, yet every
  build compared every pair again, and that was 99% of the build: profiled on 2026-10-07, the
  hourly build spent 443 of 450 seconds in `difflib`, four comparisons of CLP's Annex VI alone
  taking 79% of it. `emendrix site build --comparison-cache <dir>` keeps the matcher's opcodes,
  one file per comparison keyed by a SHA-256 of the algorithm and both texts in full, and checks
  every stored answer against the tokens of the texts it claims to describe before using it; an
  entry that is missing, unreadable or does not fit is computed again and written back. The ratio
  is derived from the opcodes by `difflib`'s own formula rather than stored, and is tested equal to
  `SequenceMatcher.ratio()` exactly. Measured on 2026-10-07 over the public changelogs and the
  deployed watchlist (86 acts, 3403 pages, 87 feeds, 2809 distinct comparisons): 508.7 s with no
  cache, 476.0 s with a cold one, 14.0 s with a warm one, and `diff -r` over the three trees
  printed nothing. The directory held 2809 files in 14 MB. With three entries damaged by hand (one
  truncated, one emptied to `{}`, one with an `equal` run's bounds moved) the next build reported
  `3 rejected`, wrote the same tree and left all three repaired. There is no default directory and
  without the flag the build runs exactly as before. **No page, feed, sitemap or golden moved.**
  The matcher became `cydifflib`, a compiled build of `difflib`, the same day, once its opcodes
  and ratio were found identical to `difflib`'s on all 2809 of those comparisons: the same build
  then took 75.0 s with a cold cache where it took 476.0 s, and 63.0 s with none, the four CLP
  Annex VI comparisons together 33.5 s where they took 379.2 s, and a tree built at the previous
  commit was byte-identical to all three.

- **A change ships `disputed` only when a signal that had something to say disagrees, and says
  which, since 2026-10-08.** Four rules came in that day. An instruction parse that read its
  amending act and claims nothing in the consolidation's window is `UNAVAILABLE` there, with a
  note saying so, which is the rule the metadata signal has followed since 2026-08-12: silence is
  not dissent. The metadata's location codes are read as the units the markup names, a legacy
  `AN 4` as `AN IV` and `AR 3.1` as `AR 3`, and a key naming a part, chapter, title, section or
  recital is counted in the signal's note instead of claimed as a unit; this is EU vocabulary and
  lives in the EU adapter. A unit only the instruction parse names, which neither the structural
  diff nor the metadata names, is no longer appended as a textless change: it is published by
  name in the entry's report as `instruction_only_units`, and nothing leaves the record. Every
  disputed change carries a `dispute_reason`, a code read off its own signals alone that says
  which signal disagreed and how, in the JSON payload, the Markdown marker and the page;
  `schema_version` stays `1.2`, because a payload written before the field reads back with it
  filled in. Over the committed corpus, scored offline from the fixtures, the disputed rate reads
  2 of 98 changes (0.020) where it read 12 of 100 (0.120), both of them `metadata_silent`
  (REACH's `AN I` at 2015-03-23 and `AN XIV` at 2021-02-15), and `metadata_only_units` reads 0
  where it read 2. Localisation reads P 0.976 / R 1.000 / F1 0.988, macro F1 0.974, over the
  same 17 transitions and 83 diff units where it read P 0.952 / R 0.975 / F1 0.963, macro F1
  0.915, and classification reads 1.000 over 81 units where it read 1.000 over 79. Both
  instruction pairings read P 1.000 / R 1.000 / F1 1.000, macro F1 1.000, over 7 transitions
  where the structural diff against the parse read P 0.917 / R 1.000 / F1 0.957, macro F1 0.538,
  and the metadata against the parse read P 0.889 / R 0.970 / F1 0.928, macro F1 0.462, both over
  13. **None of these is the pipeline getting better.** The disputed rate is computed over
  different rows, because two of the 100 were REACH's Annexes IV and V under a second spelling,
  and over a narrower question, because six REACH windows each counted as dissent an instruction
  parse that claimed nothing in them; the parse is still read on 13 of 18 transitions, and the
  pairings are computed only over the 7 where it claims something, so their 1.000s are over a
  smaller denominator. Localisation moved because the metadata set it pairs against was re-keyed,
  which makes this the first correction to the corroboration to move that figure: the earlier
  statement that such corrections leave localisation alone held for every correction to the
  instruction parse and does not hold for the metadata side. The diff did not move, and recall
  stops reporting a notation gap rather than finding anything new. Both sets are published under
  their own dates, in `reports/eval/2026-09-19-20d3761.md` and
  `reports/eval/2026-10-08-dfe620a.md`, which also counts the disputed changes by reason, and
  neither is adjusted for the other; the three localisation floors moved to the new figures with
  the reason in their comment. **The REACH annex-numbering disagreement is retired as of
  2026-10-08.** It was a difference of notation between a legacy notice and the markup, not of
  substance, so the known limitation above that annex structure is flattened where the two
  vocabularies spell an annex differently no longer holds for an annex the converter reads, and
  the eval report's third known class no longer produces a dispute. On REACH 2008 → 2009 the
  metadata names 8 units where it named 9, the ninth having been `TIT XI`, a title, so that
  transition ships 40 changes and 32 disputed where it shipped 41 and 33. Exactly one prompt of
  the pinned explanation subset changed key, REACH's 2008-10-12 `AN IV`, which lost the line
  saying it was disputed and gained its in-force date; that one explanation and its one judgement
  were recorded again, USD 0.045 billed, and the two superseded recordings deleted. The new
  judgement is faithful, as the old one was, so judged faithfulness still reads 15 of 20 (0.750),
  and grounding (1.000), fallback (0.000) and the 179 valid keys do not move. The sample digest
  moved, so `human review` remains `pending`, and no sheet was ticked or sign-off back-dated to
  avoid it. The flagship does not move: 45 changes, 0 disputed, 42 touched units, F1 1.000. The
  changelogs already published keep the bytes they were written with until `emendrix repair
  signals` corrects them forward: it rebuilds both second opinions from the claims each committed
  entry already carries, fetches nothing, calls no model, carries every explanation over
  byte-identical and records a repair of kind `signals` on each entry it rewrites. As a dry run
  on 2026-10-08 over a local copy of the published changelogs, 446 entries across 72 acts and
  smaller than the hosted record, it reads 3,662 changes where there were 4,948 and 1,063
  disputed where there were 2,558 (0.290 where it was 0.517): 1,290 textless rows are no longer
  appended, four of which come back under a re-keyed unit, 1,165 instruction-only units are
  listed, 209 changes stop being disputed and none starts, and 200 of the 446 entries would be
  rewritten. Those are figures about that copy, not about what is served, and the hosted record
  has to be measured again before it is repaired; a page served today may still show a dispute
  these rules no longer raise.

- **A changelogs repository carries an index of every change it holds, since 2026-10-08.** Every
  commit the writer makes now also holds `index.json` at the root, one row per act, and
  `<corpus>/<act>/index.json`, one row per entry and one per change to each provision, staged in
  the same commit as the entry, so any commit of the repository is self-consistent and a mirror
  of it carries the index with no extra job. Neither file carries provision text or a timestamp;
  each event row names the payload's path and the sha256 of its committed bytes, and each change
  row carries its signals, its `dispute_reason` (filled whether or not the payload stores the key)
  and which verbatim sides the payload holds. Polls, backfills and repairs all write through the
  same writer, so each moves the index in its own commit, and re-emitting an event into a
  repository whose index is current still commits nothing. Only the written act is rebuilt from
  its payloads; every other act's index is read as it stands, or built once when it has none. A
  repository written before this date, the hosted one included, carries no index until its next
  write, or until `emendrix index rebuild` is run over it, which reads only the repository's own
  files and writes one commit, `index the repository`; the same command repairs an act index
  edited by hand or left stale, and history-level work on the repository must run it in the
  window the poller is suspended in. The fields, the correction
  protocol and the versioning rule are in `docs/output-format.md` §"The index". **No published
  figure moved**: the index is read off committed payloads, and the eval layer, the payloads and
  the changelogs are byte-identical to before.

- **The site serves the JSON API's own half and a page about it, since 2026-10-08.** Every build
  now writes `/api/`, a page that says where each file of the API lives, what its dates, signals
  and dispute reasons mean, how a correction shows and how to poll, with two `curl` examples
  against the site's own address and an example GitHub Actions workflow at `#watch-in-ci` that
  opens an issue when a pinned provision changes; the same workflow is in `docs/api.md`, and a test
  holds the two to the same bytes. Beside it the build writes `api/v1/catalogue.json`, every
  watched act with its watchlist labels and the address of each of its pages and its feed, and
  `api/v1/schema/`, the five JSON Schemas, byte-identical to `docs/schema/`. The record itself is
  not copied into the site: the reference deployment's web container now mounts the changelogs
  volume read-only and serves the root index, the act indexes and the payloads under `/api/v1/`
  as committed, through a `deploy/default.conf` that is the pinned image's own with two locations
  added, allow-listed so that nothing else in the repository is reachable, and with CORS. The
  feeds page links `/api/` and the sitemap lists it. **No published figure moved**: the eval
  layer, the payloads and the changelogs are byte-identical to before, and only the new files, the
  sitemap and the feeds page moved in the site golden.

- **A reader can follow one provision, since 2026-10-08.** Every provision with a committed
  change now has its own Atom feed at `feeds/acts/<celex>/<provision>.xml`, one entry per change,
  newest first, carrying the kind, the in-force and applies-from dates, the dates moved, the
  reason where the sources differ, the amending acts and the disclaimer, and no verbatim text;
  each act with a change has `feeds/acts/<celex>/provisions.opml` listing them for a feed
  reader's import, and the feeds page lists those files. Each provision page offers its own feed
  first in its head and links it, with `Watch it from CI`, to the example workflow on `/api/`. An
  entry's id is the change's own block on its version page, which cannot equal an act-feed id,
  and **no act-feed or global-feed id or byte moved**. The build's summary line counts the
  provision feeds apart from the others. **No published figure moved**: the eval layer, the
  payloads and the changelogs are byte-identical to before.

- **The change record is served to model clients as an MCP endpoint, since 2026-10-08**, at
  `emendrix.eu/mcp`, the day it first answered from the edge, and the hosted changelogs carry
  their index from the same day. `packages/emendrix-mcp` is a server beside the pipeline that
  answers MCP's streamable HTTP with one JSON response per request and no session: seven
  read-only tools (`list_acts`, `find_provisions`, `changes_since`, `provision_history`,
  `get_change`, `get_event`, `list_disputed`) and four resources, over the published indexes,
  payloads and the site's catalogue, read from disk. Every result carries the disclaimer, the
  path and sha256 of what it read and the stored index row with all three signals; verbatim text
  is returned as stored, paged behind a visible marker. It decides nothing: no model, no diff, no
  classifier, no outbound connection and no clock, and it imports nothing of the pipeline, which
  its own architecture test checks. It is keyless, refuses a Host it was not configured for and a
  `null` or `http://` Origin, and answers only POST. It ships as its own image,
  `ghcr.io/emendrix/emendrix-mcp`, and the reference deployment runs it as a read-only `mcp`
  service behind the web container's `/mcp`. **Self-hosters: `deploy/compose.yaml` now requires
  `EMENDRIX_PUBLIC_HOST` in `deploy/.env`** (template `deploy/.env.example`), which sets both the
  site's address and the hosts the server answers, so the two cannot disagree; a compose setup
  that relied on the address written into the file must create that file before its next `up`.
  **No published figure moved**: the eval layer, the payloads and the changelogs are
  byte-identical to before.

- **Every page points at the API and the MCP server, since 2026-10-08.** The header bar gains a
  seventh destination, `API`, after `Feeds`; the footer says on every page that the record is
  also served as JSON and to model clients over MCP, linking `/api/`; and the not-found page
  lists the JSON API among its ways back. The home page, after its measured claim, and the About
  page, after `The code and the data`, print the same three doors, the JSON API, the MCP server
  and watching a provision from CI, each a name and one line of purpose worded once in
  `site_/pages/take_away.py`, and `/api/` opens with them as an index into itself. The block is
  drawn in rules and type alone, in the site's own tokens, and restates no fact the API page
  carries. No existing anchor moved, and the stylesheet's fingerprinted name moved with its new
  rules. **No published figure moved**: the eval layer, the payloads, the feeds and the
  changelogs are byte-identical to before.

- **A model is told how to use the record, since 2026-10-08.** Every build with a site URL
  writes `/llms.txt` at the site root, in the llms.txt convention's shape: the site's own pitch,
  the not-legal-advice disclaimer, then the JSON API's lede and files, the `/api/` page's MCP
  section with the same install line and client configuration that page prints, the CI example
  and the feeds, and the methodology and About pages under `Optional`. It is assembled from the
  constants the pages already render, so it adds no second wording of any fact, every link in it
  is absolute and resolves in the built tree, and its bytes are ASCII because a static host
  serves `.txt` with no charset. A build without a site URL writes none, as it writes no feed and
  no sitemap. It is not a page, so the sitemap does not list it and `robots.txt` is unchanged.
  **No published figure moved**: the eval layer, the payloads, the feeds and every page are
  byte-identical to before.

- **The record has one reader, since 2026-10-09.** `packages/emendrix-record` is a workspace
  member depending on `pydantic` only that holds the models of the root index, an act index, a
  payload and the site catalogue, `Record`, the reader that reads each published file fresh on
  every call and refuses a path outside the repository, the disclaimer and the dispute-reason
  sentences. It adds the site's anchor rule, held equal to the site's by a test, and canonical
  location containment, a parser of a few typed forms (`Article 6(1)`, `Annex 4`) that refuses
  a point rather than guess its spelling, and a human form. The MCP server reads through it and
  answers byte-identically, its tool tests passing with no expectation edited, and its image
  carries the member. **No published figure moved**: the eval layer, the payloads, the feeds and
  every page are byte-identical to before.

- **Watched provisions arrive by email, since 2026-10-09.** An optional account service,
  `packages/emendrix-service`, stands beside the static site under `/account/` and `/u/`. A
  reader follows "Watch this" on an act or provision page of a site built with `--accounts`,
  signs in with an emailed link that only a button press on its page consumes, so a corporate
  mail scanner cannot spend it, and chooses instant, daily or weekly email listing exactly the
  watched provisions the record says changed, each line a stored fact with its link, why it
  matched and its dispute reason, with a monthly note when nothing did. The same changes are in a
  personal Atom feed behind a secret address. Every email stops with one click (RFC 8058), and the
  account page exports the reader's data as a file and deletes it. The service
  reads only the published record and the catalogue, makes no model call, and the pipeline does
  not know it exists. `emendrix-service status` prints aggregate counts and mails them to the
  operator, and `backup ship` encrypts a nightly dump with `age` and uploads it over SFTP to a
  host whose key is pinned. `deploy/compose.yaml` runs it all under the compose profile
  `accounts`, and without the profile the deployment runs as before. `docs/accounts.md` states
  the data held, its retention, the operator's duties as controller, the security checklist with
  the test behind each item, and the gaps the service ships with; a privacy-notice template is
  beside it. **No published figure moved**: the payloads, the index, the feeds and the eval layer
  are byte-identical to before.

- **The hosted instance runs the account service, open to sign-up, since 2026-10-09.** The hosted
  site carries "Watch this" links on act and provision pages, and the account pages render inside
  the site's own look under one content-security policy of the service's. Any address may sign up.
  For its first hours it admitted only the operator, and an address not admitted saw the same page
  and got no email, so the page never says who has an account. Every event already in the record
  when the service started was recorded as history on its first run, so none is ever announced by
  email. Mail is sent from `alerts@emendrix.eu` with SPF, DKIM and DMARC passing. Verified from the
  edge the same day: sign-up from an act page, the refusal of an address not admitted, the
  operator's status email, the personal feed and its replacement, export, and one-click unsubscribe,
  which a plain visit to the link does not trigger and which repeats harmlessly. The hosted database
  is not yet backed up off the host. **No published figure moved**: the payloads, the index, the
  feeds and the eval layer are byte-identical to before.

- **The account pages are three tabs, since 2026-10-09.** A signed-in reader finds Watching at
  `/account/`, Delivery at `/account/delivery` and Account at `/account/settings`, where one long
  page mixed all three. Watching groups what is watched by act, with how far the record has read
  each act beside its name, and gives each item its newest change in the record, linked to that
  change on its event page, or says none is recorded yet. A first visit shows three steps and
  every act the catalogue lists. A reader with one list never sees the word, a list's name or a
  switcher; the switcher, the names and renaming arrive with a second list. The header names the
  reader on the account pages and says `Account` on every other page. The pages run no script
  and no inline style and follow the site's light and dark schemes. **No published figure
  moved**: the payloads, the index, the feeds and the eval layer are byte-identical to before.

- **The hosted instance serves the redesigned account pages, since 2026-10-09.** Images
  `emendrix@sha256:fc93e7af` and `emendrix-service@sha256:cc4ecca7`, built from `02dfac6`. Every
  static page ends its header with `Account` after the search box, `/account/` is Watching, and
  `/account/delivery` and `/account/settings` answer, each sending a reader who is not signed in
  to sign-in. Verified from the edge the same day: the header and the new stylesheet on the home,
  acts and about pages, the sign-in page's one content-security policy with `style-src 'self'` and
  its `private, no-store`, and the home page in a browser in the light scheme at desktop width and
  the dark scheme at phone width. The signed-in pages were not checked from the edge: the three
  tabs, saving a delivery choice, pausing and resuming, a second list and the account pages in
  either scheme rest on the service's tests alone. **No published figure moved**: the payloads,
  the index, the feeds and the eval layer are byte-identical to before.

- **`robots.txt` asks crawlers to keep out of the account service.** It allows every path but
  `/account/` and `/u/`, written before `Allow: /` so that a parser applying the first matching
  rule, Python's `urllib.robotparser` among them, reads them too. Each act and provision page
  links its own `/account/watch` address, and on 2026-10-16 the hosted instance's edge counted
  that path as the most requested, with `/account/signin` second. Sign-in is by emailed link, so
  there is no password to guess, and the service's own per-address limits are unchanged. A
  crawler that ignores `robots.txt` is not stopped by it. **No published figure moved**: the
  payloads, the index, the feeds and the eval layer are byte-identical to before.

- **A change to a substance table names the table entries it moved, since 2026-10-16.** Eight acts
  print tables of substances (REACH, CLP, Cosmetics, Biocides, PIC, POPs, plant protection products
  and Batteries), and the rows of 28 of them are read out of the act's own markup beside the
  provision tree, each keyed by the column the act numbers its rows by, with the CAS, EC and CLP
  Index numbers its identifier columns print, recognised by check digit and never from a list
  outside the corpus. A change to a unit holding one of those tables carries `table_entries`, the
  keyed diff of its rows: every entry added, removed or amended, with its rows before and after
  verbatim and uncapped, `typography_only` on an amendment equal once spacing, dash forms and
  accents are set aside, and the counted gaps (unkeyed rows, repeated keys, tables whose header no
  longer matched their profile, numbers failing their check digit). Whitespace-only differences are
  counted and are not changes. The payload moved to schema `1.3`, because `null` now means "not
  read" rather than "no row moved", and the Markdown changelog entry gains one line, `Table entries:
  38 added, 4 amended (1 only in spacing, dash forms or accents), 0 removed: ...`. The largest field
  a single change carries, measured over every consecutive pair of cached versions, is 4 700 505
  bytes (CLP Annex VI, the original text to 2010-12-01; `docs/output-format.md`). Rows ride beside
  the tree and never as nodes, so a change inside a table still localises to its annex. The model
  never sees the field: a test builds the prompt with and without it and requires the same bytes, so
  no cassette key moved. Changelog entries published before this date read `null` until `emendrix
  repair tables` runs over them. `docs/limitations.md` §"Substance tables" names every table left
  out and every gap. **No published figure moved**: the structural diff, corroboration, the eval
  figures and the flagship are computed from the tree's nodes and the three signals, which the rows
  do not touch.

- **The entry diff is measured once against the amending acts and is not a signal, since
  2026-10-16.** Measured on 2026-10-16 over the record at `6c4fcdc`
  (`scripts/validation/results/substance-crosscheck-2026-10-16.txt`): of 7500 entry keys the row
  diff called added or amended in REACH, CLP, Cosmetics, Biocides, PIC and POPs, 6977 (0.930) are
  printed or named by an amending act the change names; 267 of the rest changed only in spacing,
  dash forms or accents, 199 are printed by an act the consolidation lists but the change does not
  name, 41 carry their number under another key in the amending act, and 16 are a corrigendum or
  unclassified. Agreement is about keys, not row content, and the Cosmetics and REACH Annex XVII
  figures are upper bounds because entry numbers repeat across annexes. It is a measurement, not a
  signal: no entry is marked disputed by it, and plant protection products and Batteries were not
  cross-checked. The same reading found that the amending acts a change names miss one the
  consolidation's own list holds in 54 of the 211 changes checked (the per-act lines of the same
  file, summed), which is why every substance surface calls an amending act "the act this change
  names". Cosmetics amending acts print a new row numbered `x` that only the consolidation numbers,
  so key-only matching cannot pair them. **No published figure moved**: the cross-check is a
  committed reading, and nothing in the pipeline reads it.

- **Each profiled act keeps a register of its newest version's table entries, since 2026-10-16.** A
  payload holds only what changed, so it cannot say where a number appears today.
  `eu/<act>/register.json` in the changelogs repository is the newest version's whole reading, cells
  verbatim, with its coverage counts (`register_schema` `1.0`, committed as
  `docs/schema/register.schema.json`). The loop writes it in the same commit as the act's newest
  entry and only then, so a backfill writing older entries leaves it where it is; `emendrix
  backfill` writes none. Measured on 2026-10-16 over the newest version each profiled act had
  published by 2026-10-08, the largest is CLP's at 8 196 241 bytes (8 642 entries), a size that says
  how many rows an act prints and nothing about how much changed. A register says where a number
  appears and nothing about what the law makes of a substance. **No published figure moved**: the
  payloads, the index, the feeds and the eval layer are byte-identical to before.

- **`emendrix repair tables` brings the published record up to the entry diff, since 2026-10-16.**
  It re-parses both versions of every committed changelog entry holding a change to a unit with a
  profiled table, sets `table_entries` on those changes exactly as the loop computes it today and
  moves the document to `1.3`; every verbatim text, explanation, citation, signal and date is
  carried over byte-identical, one commit per changelog entry rewritten, and no model is asked
  anything. A changelog entry with no such change keeps the version it was written under. A version
  the cache cannot produce leaves its changelog entry as it is, counted and named. After those it
  writes each profiled act's register from the act's newest published version, one commit per act.
  `--dry-run` prints per act the entries it would rewrite, the changes gaining table entries and
  what those entries did, typography-only amendments and whitespace-only pairs apart, and writes
  nothing. **No published figure moved**: the command changes only the record it is pointed at, and
  the eval layer reads fixtures.

- **An event page shows the table entries a change moved, since 2026-10-16.** A change block whose
  change carries `table_entries` shows them after its sentences and before its text, as a table
  under the table's own header rows: a count line ("38 entries added, 4 amended, 0 removed",
  noting how many amendments are typography only and how many entries changed in whitespace
  alone and are not listed), the first 50 entries of each kind open, the next 150 behind a
  disclosure with their count, and past 200 the remaining keys only, each with its numbers and a
  link to the change in the API file. Typography-only amendments sit in their own closed
  disclosure, and a read table with no keyed entry moved says so in words. A provision page shows
  the same table on its newest step. The rows are the act's own words and nothing on the page
  says what a row means for a substance. **No published figure moved**: the payloads, the index,
  the feeds and the eval layer are byte-identical to before, and the site golden, whose one act
  reads no profiled table, moved only in its stylesheet.

- **Every CAS and EC number an entry prints has its own page, since 2026-10-17.**
  `substances/<scheme>-<value>/` says where the number appears now (one block per entry of the
  newest version each act's register holds, with its act, annex, key, its last recorded change
  and the row as printed), then every recorded change to an entry printing it, newest first, with
  the rows before and after, under a standing note that many entries name a group of substances
  and print no number, so absence there is not absence from the law. A number gets a page when a
  register or either side of a recorded entry change carries it, so a removed entry keeps its
  history. An EC page that repeats exactly one CAS page names it as canonical and is left out of
  the sitemap; `substances/` counts each act's numbers, and `substances/acts/<celex>/` lists them,
  2,000 to a page. `api/v1/substances.json` lists every number with its page and file (and every
  CLP Index No whose entry lands on one), and `api/v1/substances/<scheme>-<value>.json` gives one
  number's entries and changes as data (`docs/schema/substance.schema.json`). A second search
  file, `substance-index.json`, is fetched only for a query that opens with a digit or on a page
  that asks for it, and the script reads a number typed without hyphens through its check digit,
  offering every reading that passes. `sitemap-substances.xml` is named beside `sitemap.xml` in a
  new `sitemap_index.xml`. Home, the act page of every act with a register, event pages holding an
  entry table, the not-found page, `/api/` and `/llms.txt` lead there. A test refuses, in every
  page's own prose, the words that would say what the law makes of a substance. A number failing
  its check digit has no page and no search label, though its row still prints it; an Index No is
  searchable and has no page; a REACH Annex XVII entry number and a Cosmetics reference number are
  not search labels. **No published figure moved**: the payloads, the index, the feeds and the
  eval layer are byte-identical to before, and `search-index.json` did not change.

- **The MCP server answers by CAS or EC number, since 2026-10-17.** Its eighth tool,
  `find_substance`, takes a number with or without hyphens, reads it by the same check-digit rules
  the pipeline recognises numbers by, and returns the entries that print it in the newest version of
  each act the record holds and every recorded change to them, each with its date, the amending act
  the change names and the file it was read from. A CLP Index No is answered with the CAS or EC
  number whose page its entry lands on. It reads the site build's substance files beside the
  catalogue, so a server given no catalogue reports every substance lookup unavailable. It reports
  where a number appears and decides nothing about legal status; a number no file names is printed
  by no entry in the record, which says nothing about the law. `emendrix-record` gained the reader's
  copy of the check-digit rules, held to the pipeline's by a contract test over values cut from the
  committed fixtures, and the models of the two substance files. **No published figure moved**: the
  record, the feeds and the eval layer are byte-identical to before, and the other seven tools
  answer as they did.

- **A reader can watch a CAS or EC number across every act, since 2026-10-17.** The account
  service gains the watch item kind `substance`, which names a number and no act and matches a
  change of any act whose table entry added, removed or amended carries the number on either side,
  with the reason "you watch CAS 50-00-0; Index No 605-001-00-5 in CLP Annex VI was amended". An
  amendment that is typography only does not notify, by email or in the feed, though it stays
  `amended` on every page. "Watch this substance" on a substance page opens
  `/account/watch?substance=<scheme>-<value>`, and the Watching tab takes a paste of up to 500
  numbers, naming every value it added, already held, read two ways and so added as neither, or
  could not read. A CLP Index No cannot be watched; the landing names the numbers its row prints.
  Migration `0002` adds the item kind, `watch_items.identifier` and `content.table_hits`, and has
  no downgrade, because Postgres cannot drop a value from an enum type. The export gains
  `items[].identifier`, and `corpus` and `act_key` are null for a number. Known gaps
  (`docs/accounts.md`): a signed-out reader who signs up from a substance landing returns to it
  signed in, with the number one button away, rather than having it added; the Watching tab links
  no page for a number no stored change names, because the service holds no registers;
  `emendrix-service status` does not count substance items; and the personal feed reads at most
  500 changes before matching, so in an event with more than 500 a late match can be missing from
  the feed, though not from email. **No published figure moved**: the payloads, the index, the
  feeds and the eval layer are byte-identical to before.

- **The hosted instance serves the chemicals lens, since 2026-10-17.** Images
  `emendrix@sha256:d6b10528`, `emendrix-mcp@sha256:f1933810` and `emendrix-service@sha256:cb3e645d`,
  built from `28538de`. The service database moved to migration `0002` on the account pod's start,
  after the `app` and `notify` schemas were dumped. `emendrix repair tables` ran over the hosted
  record with the poller suspended: a dry run examined 457 entries and would rewrite 149 of the 178
  entries of the eight acts, giving 210 changes an entry diff with none underivable; the write made
  149 entry commits and 8 register commits in 150 s; a second dry run found nothing. The planning
  count before the work was 154 entries and 219 changes: it counted every change in a unit holding
  a table, and the 9 changes it adds are ones only the metadata names, which carry no text and so
  no entry diff, on the hosted record as in a fresh run; five entries held nothing else. The next
  poll built 14 642 pages, 11 363 of them substance pages, and the account service loaded the 149
  rewritten payloads, 26 297 table hits over 7 081 numbers, announcing none. Verified from the edge
  the same day: the CLP event of 2025-09-01 with its entry table (28 added, 25 amended, 0 removed)
  and 50 links to substance pages; `substances/`, the pages of CAS 50-00-0, 83-32-9 and 51-19-4 with
  the standing note and the disclaimer; EC 200-001-8 canonical to CAS 50-00-0 and absent from
  `sitemap-substances.xml`, which `sitemap_index.xml` names; `api/v1/substances.json`, one substance
  file and CLP's `register.json`, which the recorded API route now admits; `/llms.txt` and `/api/`
  naming `find_substance`; `find_substance` over HTTP answering `50-00-0`, `50000` and
  `605-001-00-5` with the same page and refusing `50-00-1` by its check digit; the search box in a
  browser finding the number from `50-00-0`, `50000`, `200-001-8` and `605-001-00-5`; and the watch
  landing for a reader not signed in. The signed-in substance flow, the paste and a substance
  notification were not checked from the edge and rest on the service's tests alone. **No
  published figure moved**: the eval layer is byte-identical to before; the 149 payloads moved to
  schema 1.3 by gaining `table_entries`, with every sentence carried over.

- **A sign-up from a substance landing watches the number, since 2026-10-17.** The sign-up link
  `/account/watch?substance=<scheme>-<value>` sends carries the number as its intent, as a link
  from an act or provision landing carries its item, and no longer a `next` back to the landing.
  Confirming it creates the account, the first watchlist holding that one substance item and the
  session in one transaction, and opens the Watching tab; the email's subject names the number,
  "Confirm your address to start watching CAS 50-00-0". An address that already has an account
  still gets a sign-in link, which opens the landing and adds nothing until the button is pressed.
  This closes the first known gap the 2026-10-17 substance-watch bullet named. `WatchItem.corpus`
  and `WatchItem.act_key` are now typed as the nullable columns migration `0002` made them, which
  changes no behaviour. **No published figure moved**: the payloads, the index, the feeds and the
  eval layer are byte-identical to before.

- **The hosted instance watches a number from a substance sign-up, since 2026-10-17.** The
  account service runs `emendrix-service@sha256:adba06cf`, built from application commit
  `35b3eeb` and pinned in all five places; the main and MCP images keep their pins, their code
  having not changed. No migration ran: `migrate` reported head `0002`, the account Deployment
  rolled out and the next `emendrix-account-tick` Job completed on the new image. From the edge, a
  signed-out request for `/account/watch?substance=cas-50-00-0` answered 200. The sign-up itself
  was not checked from the edge, because it would create a real account: that the email names
  the number and that confirming it leaves the number watched rests on the service's tests alone.
  **No published figure moved**: no record was repaired and the site was not rebuilt.

- **The verbatim text of every stored version is kept beside the changelogs and never served,
  since 2026-10-19.** `emendrix texts build` writes every provision of every listed version of
  every watched act, its verbatim text and comparison form, one byte-stable gzipped file per
  version, into a directory named by `--text-store`, `EMENDRIX_TEXT_STORE` or `[output]
  text_store_path`, with no default and refused inside any git working tree; a version the corpus
  answers with a state is recorded in `states.json` and asked again on every build, and a damaged
  file reads as `unreadable` rather than raising. `emendrix texts show` prints a stored version's
  units or one node's text for an operator. No page, feed, sitemap or API file reads the store,
  and `deploy/compose.yaml` mounts its volume on no web-facing service; it is there for
  computation, and the twin map is built from it. Measured on 2026-10-19 with a writer of the same
  layout over the 456 versions of 72 acts the disk cache held (2 more answered
  `structured_text_unavailable`, none was served from the Official Journal): 219,486,762 bytes
  gzipped, 1,581,720,376 raw, three acts (CLP, REACH, CRR) holding 161 MB of the gzip. That is a
  reading of one cache, not of `texts build`'s own output or of a deployment's store, and the
  notices then listed 504 consolidations, 46 of them uncached. Its one limitation for what
  follows: the token lengths it was measured for are a proxy, `ceil(characters / 4)`, by which
  1,215 of 104,611 distinct texts (1.16%) exceed 2,048 tokens and 217 (0.21%) do so with no child
  to stand in. **No published figure moved**: no stage of the loop reads the store.

- **The provisions of two watched acts are paired by textual similarity, since 2026-10-19.**
  `emendrix twins build` reads each `[[twins]]` pair's newest stored versions and commits
  `twins/<corpus>-<keyA>--<corpus>-<keyB>.json` into the changelog repository when its bytes move.
  A pair is two units of one kind, each the other's best match by word ratio over the comparison
  texts, at or above a floor of 0.90. The floor was read off the MDR and the IVDR on 2026-10-19 by
  a stated rule (the lowest floor from 0.50 up at which 95% of the mutual-best pairs share a
  heading, else 0.90); none reached 0.95, and agreement at 0.90 was 0.882 over 85 pairs, because
  the IVDR words "performance study" where the MDR says "clinical investigation". Over both acts'
  20250110 texts the map holds 85 pairs (80 articles, 5 annexes), 1 identical (Article 12), 1,019
  aligned children, and 56 MDR and 44 IVDR units with no twin. The MDR and the IVDR are the one
  pair configured: a screen of every pair of the 72 cached acts found eleven others with at least
  ten article pairs at the floor (the three European Supervisory Authorities regulations, three
  2016 product regulations, the anti-dumping and anti-subsidy regulations, the fertilising
  products regulation with three of those, and the PPE Regulation with the Machinery Regulation),
  and none is configured. IVDR 20250110 is pinned as a fixture so the map builds offline, which
  moved the corpus-wide parser counts, each restated in its test: annex elements without a
  subtitle 323 to 339, subjects read 185 to 200, distinct annex readings 25 to 30 with the rule
  still never wrong, `NOTE` block holders 1904 to 1913, block boundaries 670867 to 679774. Two of
  those boundaries are an IVDR `LIST` inside an `ALINEA` opened by a colon, where the break is
  where the list begins, so the parser is unchanged and its invariant names the exception. Its
  one limitation: heading agreement is a proxy for the precision of a pairing, and twin means
  textually similar by this measure, never equivalent in effect. **No published figure moved**:
  the flagship, the eval layer and every payload are as they were.

- **Every change to a provision with a textual twin says so, and each pair has a page showing
  only where the two texts differ, since 2026-10-19.** Under such a change an event page names
  the twin, its score under the words `textually similar`, the dates of the texts it was paired
  on, and whether the record holds a change to it by the same amending act; a provision page names
  its twin in its header. `twins/<pair>/<prov>/` shows the differing passages side by side, each
  with up to 6 words of context, cut at 400 characters with `[…]`, at most 12 to a pair, and both
  units on EUR-Lex; a pair whose shown passages, context included, exceed 30% of either side shows
  none and says the two differ too widely to excerpt. Over the MDR and IVDR 20250110 texts that is
  84 pages, 32 withheld and 52 showing passages; counting every passage rather than the 12 shown
  would have withheld 42, and the rule counting what is shown was chosen on 2026-10-19. The pair
  index `twins/<pair>/`, the `twins/` index, `sitemap-twins.xml` in the sitemap index and the map's
  bytes at `api/v1/twins/<pair>.json` ship with them; the map's schema is committed as
  `docs/schema/twins.schema.json` and not served under `api/v1/schema/`. No page carries either
  provision whole, and a test refuses any window of 1,000 characters of either. Its one
  limitation: the pairing is computed on each act's newest stored version, not on the event's, so
  an old change's note can name a twin under a number its provision did not then carry, and an
  IVDR event missing from the record makes the answer "the record holds no IVDR version made by
  the same amending act", never "no". **No published figure moved**: the payloads, the index, the
  feeds and the eval layer are byte-identical to before.

- **No feed of changes that landed on one twin and not the other is published, since 2026-10-19.**
  Such a feed was to be built only if the record held at least 5 one-sided twin changes, a change to
  one twin by an amending act that also made an event of the other act without touching the twin,
  from at least 2 amending acts. Counted on 2026-10-19 over the public record at `1db1143` it held
  0: the one amending act the record shows changing a twin in both acts, `32024R1860`, changed both
  sides of the two pairs it reached. Its one limitation: "the same amending act" cannot see sibling
  instruments published together, as MDR Article 44 changed by `32023R0502` and IVDR Article 40, its
  twin, by `32023R0503`, and the IVDR has no consolidation after 20250110 in the record, so the
  count is re-run (`scripts/validation/twin_provisions.py divergence --fetch`) as IVDR
  consolidations land.

- **The hosted instance keeps the text store and serves textual twins, since 2026-10-19.** Image
  `emendrix@sha256:36f5f204`, built from `893e67d` and pinned in eleven places, the new
  `texts-build` Job included; the MCP and service images keep their pins. A 2Gi volume,
  `emendrix-texts`, is mounted by the poll pod's new `texts` and `twins` steps and by the build
  Job, and by no serving pod. With the poller suspended, a dry run listed 598 versions of 86 acts;
  the build wrote 588 in 5 min 34 s, answered 10 with a state (8 REACH versions
  `structured_text_unavailable`, `32008R0765` and `32018R0848` one `english_unavailable` each) and
  failed no fetch, leaving 234.6 MiB in the store; the cache's sidecars went from 1,498 to 1,575,
  so 77 responses were fetched, notices included, and a second run wrote nothing. The `[[twins]]`
  block went into the cluster's watchlist only once that image was live, and the next poll
  committed the MDR/IVDR map as `61387e4` on both mirrors, with no store file on either. It pairs
  MDR `02017R0745-20260719` with IVDR `02017R0746-20250110`: 85 pairs, 1 identical, 32 withheld,
  56 and 44 units unpaired, the counts the fixtures read over both acts' 20250110 texts. That poll
  built 14,728 pages, 86 more than before. Verified from the edge the same day: the note under MDR
  Article 44 on its 2023-03-11 page, naming IVDR Article 40(10)(1) at 0.985 with its gloss, its
  pairing dates, its answer and its compare link; the twin line on the `ar-44` provision page; the
  act page's link to the pair; `twins/`, the pair index, and the twin pages of Article 6 (passages
  shown), Article 4 (withheld) and Annex VII (aligned sub-provisions), each with the disclaimer and
  the gloss and none holding 300 consecutive characters of either unit; `sitemap_index.xml` naming
  `sitemap-twins.xml` with 86 addresses; `api/v1/twins/<pair>.json`; and 404 at two guessed store
  paths and at the divergence feed's, which was not built. The map's schema is not served under
  `api/v1/schema/`, as the twin pages bullet above says. **No published figure moved**: no record was
  repaired and the eval layer is as it was.

- **A twin pair whose texts differ in numbering alone has no page, since 2026-10-19.** Each pair
  of the twin map carries `numbering_only`: true when the two units' comparison texts are not
  identical and are equal once every number in a numbering position is masked, the number after
  `Article`, `Annex`, `Chapter`, `Section`, `Title`, `Part`, `point` or `paragraph`, the numbers
  joined to it by a comma, `and`, `or` or `to`, and a point label such as `(a)` or `(iv)` standing
  alone. A number anywhere else is text, so a pair differing in a date, an amount or an act number
  is never one: MDR Article 113 and IVDR Article 106 differ in a year besides their numbers and
  keep their page. The test reads the full comparison texts, not the capped passages, and the
  pair keeps its passages and every other field. The site treats such a pair as it treats an
  identical one: no twin page, no line in `sitemap-twins.xml`, an unlinked line on the pair index
  reading `identical text apart from numbering`, and the note and the provision line saying
  `textually similar (identical text apart from numbering)` with no link to compare. Over the MDR
  and IVDR 20250110 fixtures 19 of the 84 non-identical pairs are numbering-only, three of them
  withheld, so the twin pages go from 84 to 65 and those showing passages from 52 to 36; the
  hosted figure is read on the first deploy and poll after this one, since a map committed before
  the field existed omits it, reads `false` and keeps every page until `twins build` rewrites it.
  Its one limitation: the test does not check that a renumbered cross-reference points at the
  provision's own twin, so a reference redirected to another provision reads as renumbering.
  **No published figure moved**: the eval layer and the changelog payloads are untouched; the map
  gains one field per pair and its `twins_schema` stays `1.0`.

- **The hosted instance pairs four more pairs of acts for twins, since 2026-10-19.** The
  deployment's watchlist gained four `[[twins]]` blocks and no code changed. The next poll
  committed the maps as changelogs commits `b24473b`, `5c1d4d3`, `03bd331` and `8e3bd96`: EBA and
  EIOPA (`32010R1093`, `32010R1094`), 77 pairs, 32 identical, 11 withheld, paired on
  `02010R1093-20251231` and `02010R1094-20251110`; EBA and ESMA (`32010R1093`, `32010R1095`), 77
  pairs, 27 identical, 11 withheld, on `02010R1093-20251231` and `02010R1095-20251110`; EIOPA and
  ESMA (`32010R1094`, `32010R1095`), 84 pairs, 29 identical, 9 withheld, both on 20251110; and the
  Anti-Dumping and Anti-Subsidy Regulations (`32016R1036`, `32016R1037`), 15 pairs, 0 identical,
  6 withheld, both on 20200811. The site went from 14,728 to 14,897 pages, 165 twin pages and 4
  pair indexes, and `sitemap-twins.xml` lists 255 addresses. Verified from the edge the same day:
  `twins/` lists five pairs; the EIOPA/ESMA page of Article 7 shows "Frankfurt am Main" against
  "Paris" with the disclaimer and the gloss; the Anti-Dumping/Anti-Subsidy pair index and its API
  file answer 200. The seven pairs among the common-template product regulations (cableways
  2016/424, personal protective equipment 2016/425, gas appliances 2016/426, fertilising products
  2019/1009, machinery 2023/1230) reached the same screen and were left out: built locally that
  day, 32 of the 77 pages that would show passages differed in article numbers alone. These counts
  were read before the numbering-only rule above, and the hosted pages, identical pairs aside,
  still include every numbering-only pair until the maps are rewritten. **No published figure
  moved**: no record was repaired and the eval layer is as it was.

- **The register's and the twin map's schemas are served, since 2026-10-19.** Both were committed
  under `docs/schema/` and missing from `/api/v1/schema/`, where every other published document's
  schema is; the site build now writes `register.schema.json` and `twins.schema.json` there,
  byte-identical to the committed files, and the API page links them. This retires the limitation
  the twin pages bullet above names. **No published figure moved**: no document changed shape.

- **The site build can prune what it no longer writes, since 2026-10-19.** `write_site` only
  writes, so a page the build stopped producing stayed served: of 28,934 files on the hosted
  volume that day, 202 were not rewritten by the latest build, about 180 provision pages under an
  earlier numbering or unit scheme (`acts/32006R1907/an-17/` where the build writes `an-xvii`, and
  `tit-xi/` and `cha-va/` pages from before division codes stopped being units on 2026-10-08), one
  `amendments/32014R0182/` page, and 21 superseded assets (`style.<hash>.css` and
  `search.<hash>.js`, with a plain `style.css` and `search.js` from before names carried a
  digest). `emendrix site build --prune` deletes, after writing, every regular file under `--out`
  the build did not write and the directories that leaves empty, never `--out` itself;
  `--prune-dry-run` lists the same on stderr and deletes nothing. Kept regardless: dotfiles and
  dot-directories, `google<token>.html` and `BingSiteAuth.xml` at the root, and at the root every
  stylesheet, script and font named as this build's would be under another digest, because a
  page still held at the edge for up to 600 seconds links the previous build's asset. Links are
  never followed and every path is checked to resolve inside `--out`. Without either flag nothing
  is deleted, so a self-hoster's directory is untouched. The hosted page step adopts it after a
  dry run; that deploy follows separately. **No published figure moved**: no page, feed or
  document a build writes changed, and the golden tree is byte-identical.

- **A machine finds the MCP server from documents that follow moving drafts, since 2026-10-19.**
  The server answers its own card at `/mcp/server-card` (`application/mcp-server-card+json`), in
  the shape of the MCP Server Card extension (SEP-2127, final as a proposal, with its schema in an
  experimental repository): `$schema`, `name`, `description`, `version` and one streamable-HTTP
  remote, the required fields as read on 2026-10-19. A `GET` on `/mcp` still answers `405` with
  `Allow: POST`, and its body now names the card and `/llms.txt`. With a site URL the build writes
  `/.well-known/api-catalog`, an RFC 9727 linkset naming the endpoint and the JSON API, and
  `/.well-known/ai-catalog.json`, an AI Catalog 1.0 document listing the card, its fields read on
  2026-10-19 against the specification at commit `9316f00`; the home page alone links the first,
  and `llms.txt` links all three. Left out on purpose: tools, resources and capabilities in the
  card, which the extension omits because they vary at run time; the withdrawn
  `/.well-known/mcp/server-card.json` and `/.well-known/mcp.json`; a `Link` header or head link on
  every page; and the `profile` media-type parameter RFC 9727 §4.2 says the catalog response
  should carry, which the reference web server does not add, the document carrying the profile as
  a link instead. The card extension and the AI Catalog have moved before and will again; the
  card and the catalogs are what to adjust when they do. In a build without a site URL, the `/api/`
  page's MCP section still names `/.well-known/api-catalog`, which that build does not write.
  `docs/mcp-discovery.md` lists every surface, the test holding each, and the dated readings, and
  `tests/output/test_discovery_surfaces.py` fails when they disagree about the card path, the
  version, the registry name or the endpoint. **No published figure moved**: no record, payload
  or eval figure changed.

- **The registry listing and the hosted routes are human steps and may lag a release, since
  2026-10-19.** `packages/emendrix-mcp/server.json` is published to the MCP Registry by a person
  with `mcp-publisher`, after proving the `eu.emendrix` namespace by DNS or by a file under
  `/.well-known/`; nothing publishes it on a release, so the listed version can trail the served
  one. The hosted web server serves its own copy of `deploy/default.conf`, which a change here
  does not reach until it is applied and read back from the edge. A `.well-known` document the
  build stops writing stays served, because `--prune` never deletes a dot-directory.

- **Search finds provisions and changes beside the pipeline, and decides nothing, since
  2026-11-14.** The account service's member gains a `search` package and a second process.
  `emendrix-service search index` fills a new `search` schema (migration `0003`) from the text
  store, the record and the site's catalogue: every node of every stored version, documents of at
  most 7,200 characters, each distinct text embedded once per model and revision, and one
  document per recorded change; it runs incrementally, purges the query log past 90 days and
  leaves a row in `search.runs`. `emendrix-service search serve` answers `/search/v1/provisions`,
  `/search/v1/changes` and `/search/v1/text` and a `/search` page with no script, ranking by
  English full-text search and cosine distance fused by reciprocal rank, after resolving a
  coordinate (`MDR 10(9)`) or a CAS or EC number the query names. Every result carries why it
  matched (`exact`, `keyword`, `similar`, `keyword+similar`), and a `similar` one says it is a
  similarity match and not a statement that the provision is about the query; text comes one
  provision per call; every answer is `noindex`; each client address may ask 60 times a minute;
  and an anonymous log keeps each search's normalised text, day, surface and result count, no
  address and no account, for 90 days. The MCP server gains `search_provisions`,
  `search_changes`, `provision_text` and `provision_twins`, twelve tools in all, the first three
  through its one HTTP client, `search_client.py`. `emendrix texts build` writes a
  `versions.json` per act (version dates, document addresses, unit anchors) and changes no version
  file; `emendrix-record` reads the store and the twin maps. `emendrix site build --search` turns
  the header's search box into a form to `/search`, and without the flag no file names a search
  address. The service's Postgres image is `pgvector/pgvector:pg17`, pinned by digest, and a
  compose database on `postgres:17-alpine` moves to it by dump and restore
  (`docs/accounts.md` §"Self-hosting with compose"). The README's sentence that emendrix is not a
  search engine over law, and the 2026-10-19 bullet's "never served" for the text store, are
  corrected by this one: the store is still mounted into no web-facing service and published
  nowhere whole, and its text reaches a reader one provision per call from a copy in the search
  index. `docs/search.md` is the whole of it, and `docs/limitations.md` §"Search" its gaps.
  **No published figure moved**: no stage of the loop reads search, no cassette key moved, the
  flagship and every eval figure pass unchanged, and no version file of the text store changed.

- **Search quality has not been measured on a real embedder, since 2026-11-14.**
  `emendrix-service search measure` runs four proxies built from labels the corpus already holds,
  P1 a unit's heading to that unit, P2 a change's first stored sentence to the unit it touched, P3
  a unit's opening to its published twin, P4 a printed coordinate to its unit, each with what it
  does and does not mean, and refuses to write a figure when a configured embedder does not
  answer. It has run only over the deterministic fake embedder the tests use, whose figures
  measure nothing and are published nowhere, so no search quality figure exists. P1's hybrid row
  is an upper bound by construction, because its keyword half matches the heading the question
  is. P3's printed meaning expects its keyword recall to be high, which is doubtful: the keyword
  half requires every word of a 1,000-character question to be in the twin, so that row may well
  be low. A measurement on the real embedder will be published with its date, model and revision,
  and this bullet corrected forward by it.

- **Search is public, since 2026-11-29.** On the operator's go after the measurement, the hosted
  instance serves `/search` and `/search/v1/`, the site is built with
  `--search`, so the header box and the not-found page are forms to it, and the MCP server is
  0.2.0 with its four search tools. Checked from the edge the same day: the page answers 200 with
  `X-Robots-Tag: noindex, follow` and `Cache-Control: private, no-store`; the API answers with
  `noindex` and each result's page and EUR-Lex addresses; `AI Act Article 50` resolves `exact`;
  a `POST` is refused; `robots.txt` and the three sitemaps name no search address; the MCP
  server lists twelve tools and `search_provisions`, `search_changes`, `provision_text` and
  `provision_twins` answer. The privacy notice names the anonymous query log from the same date.
  The search Postgres is `pgvector/pgvector:pg17`, moved by dump and restore with every count
  equal, and the index embeds 21,897 documents hourly. This corrects forward the bullet of
  2026-11-14 saying the page is closed and nothing hosted serves search.

- **An allowed host given with its port matched nothing, until 2026-11-29.**
  `EMENDRIX_SERVICE_ALLOWED_HOSTS` was compared by Starlette's host check, which drops the port
  from the request's `Host` first, so an entry such as `localhost:8080` (as `deploy/compose.yaml`
  set it) or `search:8000` never matched and every request naming it was answered 400. Found when
  the hosted MCP server's search tools, which reach search serve by its Service name, got 400 for
  every call. The setting now keeps each entry without its port (a bracketed IPv6 address keeps
  its colons), and compose's `search` service also answers `search`, the Host the `mcp` container
  sends.

- **Search quality was measured on the real embedder, since 2026-11-29.**
  `emendrix-service search measure` ran in the hosted cluster against `embeddinggemma` at
  revision `914f7f89142e33e77833254d9c9b90c3cef7303b`, over 86 acts, 593 versions, 14,476
  provision documents and 3,705 changes, with no text lacking a vector. Hybrid recall@10, as
  served: P1 heading 0.996 (an upper bound by construction; semantic alone 0.994), P2
  explanation 0.720, P3 twin 1.000, P4 coordinate resolution 1.000 of 500; hybrid latency p50
  79.1 ms, p95 234.3 ms. The keyword half alone read 0.102 on P2 and 0.633 on P3, so the doubt
  the bullet of 2026-11-14 raised about P3's printed expectation is answered: its keyword row is
  lower than the sentence says. Every question comes from the corpus and none was judged by
  hand, so none of these is a reader's success rate. The report is
  `reports/search/2026-11-29/`, `docs/search.md` §"Measured on 2026-11-29" reads it, and the
  2026-11-14 bullet saying no figure existed is corrected forward by this one.

- **The search page is closed, and nothing hosted serves search yet, since 2026-11-14.** `/search`
  answers the site's not-found page until `EMENDRIX_SERVICE_SEARCH_PAGE_OPEN=true` reaches the
  process; `deploy/compose.yaml` as committed passes no such variable, so a compose deployment
  that wants the page open adds it to the `search` service's environment. The hosted instance
  runs none of this on the day it lands: its database has not moved to the pgvector image, no
  index has been built and no search process runs, so the operator opens the page only after the
  published figures have been read.

- **The MCP server is 0.2.0 in the source and 0.1.0 in the registry, since 2026-11-14.**
  `__version__`, the member's `pyproject.toml` and `server.json` moved together to 0.2.0 with the
  four new tools. The MCP Registry entry `eu.emendrix/emendrix` still lists 0.1.0, and the hosted
  server still serves 0.1.0 with eight tools, until a person deploys the new image and publishes
  `server.json` with `mcp-publisher`. Until the hosted server is given the search process's
  address, its three search tools answer `unavailable`.

- **A change result's excerpt is the law's own words, since 2026-11-29.** Until that date every
  change result on `/search`, in `/search/v1/changes` and through the MCP tool `search_changes`
  showed as its excerpt the change's first stored explanation sentence, which a model wrote,
  against the search rule that no answer carries one. It now shows the opening of the changed
  provision's comparison text at the version the change produced, or, for a deletion, at the
  version it was deleted from, falling back to the unit's text and else to an empty excerpt, and
  never to the explanation. Answers already served are corrected forward. Ranking is unchanged:
  the explanation stays in the indexed change document. No published search figure moved,
  because no measurement reads the excerpt. A change result also carries `heading` and
  `change_type` as the record holds them, both appended with defaults so an older reader of the
  JSON keeps working.

- **A search answer says how many results it kept, where the words sit, and whether a provision
  is disputed, and both searches take a sector, since 2026-11-29.** `/search/v1/provisions`,
  `/search/v1/changes` and the MCP tools `search_provisions` and `search_changes` gain, each
  appended with a default so an older reader of the JSON keeps working, `matches` (the results
  kept over every page together, bounded by the 50 documents each ranking half returns, so the
  best N and never a total), `marks` on both result kinds (half-open offsets, in Unicode code
  points, of the query's words in a provision's keyword excerpt; always empty on a change) and
  `disputed` on a provision result (whether any stored change to its unit is marked disputed, as
  the record stores it). `sector` keeps only acts whose watchlist domain is exactly that string,
  in both ranking halves and in what the query names outright; a sector no act carries finds
  nothing and is not refused. With no sector the rankings are unchanged, so no published search
  figure moved.

- **Search names a provision the way the site's pages do, and a reference deeper than its
  paragraph is read to the paragraph, since 2026-11-30.** Until that date every label on
  `/search`, in `/search/v1/provisions` and `/search/v1/changes` and through the MCP tools
  `search_provisions` and `search_changes` wrote `Article 6` or `Article 6(1)` and left anything
  deeper as the raw code, `AR 3 PA 1 ALN 1 PO 41`, while every page of the site writes
  `Art. 3(1)(1)(41)`. The `label` of a result and of `resolved` is now the site's label for the
  same location, `Art. 6`, `Art. 6(1)`, `Annex VI part C`, held equal to the pipeline's by a
  contract test over every location the fixtures carry; a reader that matched on `Article 6`
  sees `Art. 6`. Account pages, the watch editor, mails, digests and feeds keep their own
  `Article 6` wording, and the search measurement's probes are untouched, so no published search
  figure moved. A query such as `MDR 10(9)(a)`, which resolved to nothing, now resolves to
  `Art. 10(9)` with one note naming what was not read: the record spells a point below a
  paragraph two ways, so the point is not mapped to one location and is never guessed. Only
  parenthesised groups at the end of a reference are dropped; `MDR 10 bis` still names nothing.
- **The search page answers in the site's own words, and links no search address, since
  2026-11-30.** `/search` is one box with a scope switch and a `Refine` panel (act, sector and,
  for changes, an in-force date), each applied filter a chip that removes it. A query that names
  a provision is answered in a card above the list, the provision lifted out of it; an act, a
  substance number, or a provision the version does not hold get a card of their own. Each row
  names its act, label and heading as the page it opens does, quotes the law's words with the
  query's words marked, and dates its history in words: no row prints a version identifier, a
  raw location code or a "keyword" tag, and the sentence on similarity matches appears once.
  Every navigation inside search, the pager and the scope included, is a GET form button, so
  "next results" is no longer the page's one search link. The ways in are a provision example
  and a words example read off the record in a fixed order, and the sectors of the act index;
  no substance example is offered, because the page does not read the record's numbers. A
  history line dates only the version the newest change produced, so a provision changed again
  after the version read says how often but not when.
- **The search page shows a textually similar unit under the result it pairs with, since
  2026-11-30.** When two provision results on one page are a pair of a published twin map, such
  as MDR Art. 44 and IVDR Art. 40, the lower-ranked one is a "Textually similar" line under the
  higher-ranked one rather than a row of its own. The ranking, the count, the pager's span, the
  API and the MCP server do not move, so a page can show fewer rows than "Results 1–10" counts.
  Only results on a unit's own node are paired; a hit below a unit and every change result stay
  apart, and nothing is grouped across pages. The maps are read from the site whose shell the
  page fills, so a deployment whose shell's site lacks `api/v1/twins/` groups nothing.
- **A search whose words match nothing says so, since 2026-11-30.** A search answer carries
  `nothing_matched`, true when the keyword half found no document, nothing was found `exact` and
  the query named nothing outright: every result is then a similarity match that may be
  unrelated to the query, and the API and the MCP server's `search_provisions` and
  `search_changes` carry the field as the page's answer does. It is decided without a distance
  threshold. The query log counts such an answer as 0 results, so the queries `search queries`
  lists as finding nothing are exactly those with no keyword hit; rows logged before 2026-11-30
  count the page's results, and a reading over a window that starts earlier mixes both meanings.
  A change result also carries `unit`, the top-level unit it belongs to.
- **A change result shows the first changed paragraph, with the query's words marked, since
  2026-11-30.** A change's excerpt is read from the first changed leaf its record names in
  `changed_within`, else from the change's own node, else from its unit, where the unit's label,
  its heading or an annex's title in capitals, and one paragraph number are skipped so the excerpt
  starts at the first body sentence rather than repeating the title ("Article 44 Monitoring and
  re-assessment of notified bodies 1." no longer stands as an excerpt). The skip is mechanical
  over the string and reads no law: a unit whose body itself opens with a section heading still
  shows that heading. Every excerpt but an `exact` one, a change's and a `similar` provision's
  included, now carries `marks` on the query's words, read by one `ts_headline` with
  `HighlightAll` over the excerpts of the page, so the keyword half's own stemming decides which
  words are marked; the bullet of 2026-11-29 that says `marks` is "always empty on a change" no
  longer holds. Excerpts are read at query time, so no index is rebuilt, and no measured figure
  moves: the measurement ranks by unit and never reads an excerpt.
- **The search page says when nothing matched the words, since 2026-11-30.** When an answer is
  `nothing_matched` and still lists similarity rows, the page shows the "Nothing matched" card
  with "Try instead" first, then the rows under "Nearest by meaning, may be unrelated", and the
  pager counts "of the nearest N" rather than "of the best N"; no "Best N" header is written in
  that state. A row whose heading only repeats its label ("Annex VII" over "ANNEX VII", "Art. 44"
  over "Article 44") shows no heading, while the API keeps the record's heading. Change results
  now group by unit as provision results do: when two change results on one page changed the two
  units of a published twin pair, the lower-ranked one is a "Textually similar" line under the
  higher-ranked one, with its in-force date. The line pairs the units, not the changes: the maps
  say the two units share most of their words, and nothing about the two amendments, which the
  page then says. A change joins only a change and a provision only a provision, and the bullet
  above that says every change result stays apart no longer holds. The scope switch's
  `role="group"` moved from its `<form>` onto an element inside it.
- **A nested provision label names each level once, since 2026-12-01.** A level whose number
  extends the one before it under the same word stands for both: `AN VII SECTION 4 SECTION 4.5
  SECTION 4.5.5` reads `Annex VII section 4.5.5` where it read `Annex VII section 4 section 4.5
  section 4.5.5`, on every page, feed, search answer, API and MCP answer, and in every changelog
  written from that date. Levels under different words (`part 1 section 1.1`) or numbers that do
  not extend (`section 1 section 2`) keep both. Changelogs already published keep the long form
  and are corrected forward, not rewritten. The site's browser search matches typed text against
  the label, so a reader who types the long form now finds fewer rows there. Every model prompt,
  judge prompt and worksheet line keeps the spelled form (`ProvisionLocation.spelled`), so no
  recording changed key, no cassette was re-recorded and no published model-layer figure moved.
- **A change search result carries a redline fragment and its heading's marks, since 2026-12-01.**
  Every `MODIFIED` change in a search answer (the API, the MCP tool `search_changes`) carries
  `redline`: the first difference between the two versions of its first changed paragraph, as
  `same`, `deleted` and `inserted` parts, at most 300 characters with `[…]` where cut, and
  `redline_marks`, the query's words across it. Every change result carries `heading_marks`, the
  query's words in its heading. The search service cuts the fragment at query time with
  `difflib` over whitespace-split words of the stored comparison texts, the opening 2,000
  characters of each, so it may segment a change differently from the change's page, which keeps
  the record's full redline; it carries no count of characters or words, and none is computed.
  A text cut at those 2,000 characters gives no fragment when the first difference lies in its
  last 50 words, so a long provision whose change lies further in shows the excerpt alone. It is
  never a model's sentence and decides nothing about whether the provision changed: the record
  already says it did. A change the query named outright carries no marks of either kind.
  Nothing is stored, no index is rebuilt and no measured figure moves.
- **A change search can list newest first, and a provision search result carries its change
  dates, since 2026-12-01.** `GET /search/v1/changes` takes `order`, `best` (the default, the
  fused rank as before) or `newest`: what the query named outright still comes first, then the
  rest of the same kept results by in-force date, newest first and the undated last. It reorders
  the pool the ranking kept, at most 50 documents from each half, and does not search by date, so
  `matches` is the same under either order and a change outside the pool is listed under neither;
  every change since a date is what `changes_since` and the feeds answer. The MCP tool
  `search_changes` does not take the order. Every provision result (the API, the MCP tool
  `search_provisions`) carries `change_dates`, the dates of the stored versions a recorded change
  to its unit produced, oldest first; a version the text store holds no date for is left out, so
  the list may be shorter than `changes`. Both are read from tables already loaded: nothing is
  stored, no index is rebuilt and no measured figure moves.
- **The search page draws a change as a redline and a provision's history as dated versions,
  since 2026-12-01.** On `/search` a row's caption is its act, in the act's colour and square; a
  `MODIFIED` change shows the answer's redline fragment, removed words struck and added words
  underlined as on the change page, with "Full redline" linking that page; a provision's one meta
  line opens with a strip of dots, one per dated version a change to its unit produced (at most
  six), and names those dates in words beside the record's count of changes, which is never read
  off the dates. The query's words are marked in the heading as well, and two marks with only
  whitespace between them are drawn as one. A change listed for its words with no mark anywhere
  in its row says the words are in its explanation or further into its text, which names where
  they are not; no field-level match is recorded and the explanation is never shown. A unit's
  later changes on one page are lines under its highest-ranked change, so a page can show fewer
  rows than its span counts; `matches`, the header and the pager are untouched. A heading that
  opens with the label's last number is shown without it. The scope and "Filters" share one row,
  the filters offer the newest-first order for changes, and an abbreviated act label is shown
  with its long name in the act select. With nothing asked, "Example searches" offers two
  provisions, two sets of words and the smallest CAS number the record's tables hold, all read
  off the record. The similarity sentence is said only when a row is marked similar, and the
  paragraph is absent when no row needs it. Nothing is stored and no measured figure moves.
- **A point's label can leave out an alinea the act does not print, since 2026-12-03.** A point
  is keyed under its alinea (`AR 2 ALN 1 PO 42`), and every label so far printed that alinea,
  `Art. 2(1)(42)`, where the act reads "point (42) of Article 2". The rule now exists as a
  function with a parameter on both sides of the record contract,
  `ProvisionLocation.labelled(kept)` and `site_label(canonical, kept)`: an `ALN` directly before
  a point (`PO`, `PTA`, `PTI`, `TIRE`) is left out unless two or more alineas of the same parent
  hold points in that version, which in the pinned AI Act consolidation of 2026-07-27 is
  `AR 43 PA 1` alone. Its Article 5(1)(h) will read `Art. 5(1)(h)` although the act calls that
  alinea the first subparagraph, because the rule reads the structure, not the words. Each
  version's sets are derived from the text store by `emendrix texts labels` and committed as
  `labels/<corpus>-<key>.json`, coordinates only. No page, feed or search answer calls the new
  parameter yet, so every label published today is unchanged; given no set, both functions are
  byte for byte the old form. Prompts keep every level (`spelled`), so no recording changes
  key, and stored `Citation.label` values keep the old form and are corrected forward.
- **Search labels leave out an alinea the act does not print, since 2026-12-03.** A provision or
  change result's `label`, which the search page, the HTTP API and the MCP tools all carry, is
  now built with the alinea set of the result's own version, read from its unit's indexed tree in
  the search database's `trees` table, one query per page of results. Where no other alinea of
  the same parent holds a point in that version, MDR `AR 2 ALN 1 PO 42` reads `Art. 2(42)`, not
  `Art. 2(1)(42)`, while the AI Act's `AR 43 PA 1 ALN 2 PTA (a)`, under a paragraph whose two
  alineas both hold points, keeps `Art. 43(1)(2)(a)`. A unit whose tree is not indexed for
  that version keeps every level, as before, and nothing is guessed. A change's set is read from
  the version the change produced, so a deleted unit, absent from that version, keeps every level
  too. Site pages, mails and account pages keep their labels; nothing is stored, no schema moves
  and no measured figure moves.
- **`list_acts` answers a short row by default and lists every watched act, since 2026-12-03.**
  Its answer carried each act's long title, aliases, feed and whole index row, 61,475 characters
  for the hosted record's 72 acts as a client measures it (the structured copy, serialised
  compactly), which Claude Code refused to show its model. Each row now carries corpus, key,
  label, sector, page `url` (or why not), `recorded`, newest version, its in-force date,
  `updated_on` and the change and disputed counts; `detail=true` adds the rest, and the
  `emendrix://acts` resource keeps it on. The same measure over the hosted answer of 2026-12-03,
  cut to the new row and with 14 watched acts added, is 24,377 characters, and a test holds a
  synthetic 86-act roster with longer names under 30,000. The whole JSON-RPC result is about
  twice that, because the SDK also sends an indented text copy. An act the site catalogue names
  with no recorded change is listed as `recorded: false` with null versions and zero counts, so
  the roster counts the watched acts the site counts; without a catalogue only the recorded acts
  are listed, and `unavailable` says so. The server is `0.3.0`; the MCP Registry carries it only
  once the operator publishes it.
- **Site labels leave out an alinea the act does not print, since 2026-12-03.** Every label the
  static site prints for a coordinate at a known version, on pages, feeds, `search-index.json`,
  JSON-LD, twin pages, table captions and ask-card questions, is built with the alinea rule and
  the set of that version, read from the act's `labels/<corpus>-<key>.json` that
  `emendrix texts labels` commits. A change's label is read at the version the change produced,
  a provision history's at its newest step's, and each side of a twin pair at the version the
  twin map names for it. Where no other alinea of the same parent holds a point, MDR
  `AR 13 PA 2 ALN 1 PTA (a)` reads `Art. 13(2)(a)`, not `Art. 13(2)(1)(a)`. An act with no
  file, a version the file does not list and a file that does not validate (named by the build,
  never raised) all print every level, as before, so the hosted pages keep today's form until
  the record holds the files. Feed entry ids and every address are untouched. Labels the
  changelogs store, `Citation.label` in each committed change, keep the form they were written
  with and are corrected forward, never rewritten; a page that prints one prints it as stored.
  Prompts keep every level, so no recording changes key, and no measured figure moves.
- **A phone's first header row is the wordmark and the navigation alone, and the ask card adds
  only its own height, since 2026-12-03.** The navigation's phone basis now leaves less room than
  anything after it needs, so the row breaks after it whether or not the header's search box is
  shown; the search page, which hides that box, had let the pill and the account link join the
  row and squeezed the navigation to 68px at 390px. The account link moved to the second row,
  after the search box and the pill, so "All acts", "Amending acts" and "Dates ahead" show whole,
  clear of the end fade, at 390px, where "Dates ahead" had been cut; the bar stays 113px tall on
  every page, and the search page's bar, one row before, is now that tall too. At 360px a
  signed-out reader's search box is 117px wide rather than the 9rem a third row would have kept,
  because a third row would have left the account link on it alone. The inline ask card lost its
  bottom margin, so on a version and a provision page at 1280x800 it moves the next block 139px,
  its own height, where it moved it 155px; on a provision page the first change now starts
  directly under the card. Only the stylesheet changed; no page's markup moved.
- **The MCP server is `0.4.0`, and its result shapes are not those of `0.3.0`, since
  2026-12-04.** Every tool carries a title and read-only hints; a result that lists rows states
  each event once, in an `events` map keyed `corpus/key@to_version`, and each row names its event
  there by key instead of repeating the event's versions, dates, payload path, `sha256` and page;
  `changes_since`, `get_event` and `list_disputed` page by an opaque `cursor`; `list_acts` and
  `changes_since` carry `checked_through`, `waiting` and `freshness`; acts and provisions are read
  by any of their names, with `resolved` saying how; and `provision_history` answers a `state`
  when it has no row. A `0.3.0` client that reads an event's fields off each row finds them in
  the `events` map instead. The registry description now leads with what is measured. The MCP
  Registry carries `0.4.0` only once an image serving the card with that version is deployed and
  the operator publishes it.
- **The MCP server answers each client address up to 120 requests a minute, since
  2026-12-04.** The window slides and is held in memory, keyed by the first value of the
  client-address header the proxy in front sets, where one is configured, else the connection's
  peer; behind a proxy with no header configured every request shares the proxy's window. The
  121st request is answered HTTP `429` with `Retry-After` and a JSON-RPC error, code `-32029`,
  carrying `retry_after`. The server's `instructions`, `/api/`, `/llms.txt` and the new `/terms/`
  page state the budget in one sentence. The address is never logged, counted or written.
- **The MCP server counts its answers per day by tool and client name, and counts held in memory
  at a restart are lost, since 2026-12-04.** Each tool call is counted by tool name and outcome
  (`answered`, `empty`, `error`, `limited`) and each `initialize` by the client's normalised
  `clientInfo.name`; nothing else is counted: no address, argument, search text, act or provision,
  user agent, session or time finer than the day. The counts are posted to the search service
  every 60 seconds, kept 400 days and shown as stored at `/usage/`; a restart loses what was not
  yet posted, at most one interval's worth, and a server with no search service counts nothing.
  The counts are of requests, not of people, and a client that sends no name is `other`. The site
  gained `/privacy/` and `/terms/`, linked from every page's footer, and `/about/` no longer says
  the site counts no readers: it says what the MCP server counts and links both pages.
- **The MCP server is `0.5.0`, and its result shapes are not those of `0.4.0`, since
  2026-12-04.** It registers sixteen tools: `changes_to` checks up to 500 provisions or acts in
  one call, each answered with one status, its five newest rows and `rows_omitted`, and returns a
  `watermark` to pass back unchanged; `changes_since` takes and returns the same value, and its
  `since` is null when it was given a watermark; `resolve_citation`, `amending_act` and
  `text_dates` are new. Every row leads with `certainty`, `certainty_say` and `in_force_note`,
  and a result that lists rows carries an `amending` map naming each amending act it cites once.
  The `list_acts` default row described by the bullet of 2026-12-03 above no longer carries the
  sector, the newest in-force date or the reason a page address is missing; `detail` adds them.
  The server offers three prompts, `what_changed`, `dependency_check` and `omnibus_overview`,
  and the repository is a Claude Code plugin marketplace whose one plugin adds the server and a
  skill. The card and registry description reads "What changed in EU regulations, article by
  article: cross-checked three ways, error rate published.", where the error rate is the
  localisation and faithfulness figures `/methodology/` publishes, and the server's
  `instructions` open with when to call it. The MCP Registry carries `0.5.0` only once an image
  serving the card with that version is deployed and the operator publishes it.
- **`get_event` pages 20 rows by default and every text copy is compact JSON, since
  2026-12-04.** The text block beside `structuredContent` is the same object serialised with no
  indentation and no space after a separator, so a client that read or hashed the indented copy
  sees different bytes for the same answer; the structured copy and its schema are unchanged. A
  client that relied on `get_event`'s default of 100 rows now gets a page and `next_cursor`.
- **A certainty level is a label over stored statuses and never a probability, since
  2026-12-04.** `certainty` projects the three signals' stored statuses onto one of four named
  levels, `agreed`, `single_source`, `disputed` and `textless`; it carries no number and says
  nothing the statuses do not, and a row that is not `agreed` carries the sentence to repeat in
  `certainty_say`.
- **`amending_act` lists no consolidation still pending, since 2026-12-04.** The catalogue
  records an announced, not yet readable version by its version, state and first sighting only,
  and attributes it to no amending act, so the tool says in a sentence that none are listed
  rather than guessing which pending version an act made. It also lists only what the watched
  acts record; the amending act's own text is the complete list of what it amends.
- **`resolve_citation` candidates are the coordinates change rows name, not every node of a
  text, since 2026-12-04.** Where a citation's last group is left unread, `candidates` lists the
  stored coordinates the act's change rows name under the provision read, labelled as such; a
  node no change row ever named is not offered, even when the text has it.
- **`text_dates` lists the dates a text names and never says what a date does, since
  2026-12-04.** Its rows are set differences over the source's date markup, one date a row,
  with `applies_from` only where the pipeline read it from the act's own application provision.
  It pairs no removed date with an added one, and a date a text names is not, by itself, a date
  it applies from, a deadline or a postponement.
- **The MCP server also counts the requests its budget refused that were not tool calls, by day
  and method name, since 2026-12-04.** The bullet above that says nothing else is counted is
  corrected forward: a refused `initialize`, `ping`, `tools/list`, `resources/list`,
  `resources/read`, `prompts/list` or `prompts/get` counts as a `request` named by its method
  (`/` written `.`), any other method as `other`, always `limited`; still no address, argument
  or id. `/usage/` shows them in one weekly column and `/privacy/` says so. A search service
  without the schema revision that admits the kind refuses such a post, and the server keeps the
  counts for the next one, so the service is migrated before the server is deployed. The one
  line `/about/` gives the counting still names only tools and client names.
- **The MCP server is `0.6.0`, and "since a date" compares the date a consolidated version
  carries rather than when the record stored it, since 2026-12-05.** `changes_since` and
  `changes_to` read an omitted `basis` as `version_date` when given a `since` date: the
  consolidation date a version id ends in (`-YYYYMMDD`), else the row's `in_force`, else its
  event's `updated_on`, so a row whose version id carries no date is compared rather than
  dropped. That date is when the consolidated text was dated, not when a provision applies. With
  a watermark an omitted `basis` still means `updated_on`, because a watermark is a position in
  those dates, and any other basis given with one is refused as before. Up to `0.5.0` an omitted
  `basis` meant `updated_on` for both, which on the hosted record answered "changes since
  2026-01-01" mostly with historical law: measured on 2026-12-05, 2,935 of its 3,710 rows belong
  to consolidated versions dated before 2025 and stored in 2026 by the backfill, so a query for
  Article 10 of the Medical Devices Regulation since 2026-01-01 answered `changed` on the strength
  of its 2017 transition. A "since" answer or count read before `0.6.0` and one read after it
  are not comparable, and `basis: "updated_on"` gives the old reading where that is the question.
  Every answer names the date it compared in `basis`.
- **A `changed` item of `changes_to` names the newest version it lists, since 2026-12-05.** Its
  `sentence` ends with the listed row whose version id carries the latest date, and that date
  ("Newest listed: version 02024R1689-20260727 (2026-07-27)."), or the first listed version alone
  when no id carries one, so the date a "changed" rests on is said where the status is. Only the
  listed rows, at most five, are read for it, which is why the sentence says "listed".
- **A prompt the server cannot render is an invalid-params error that says why, since
  2026-12-05.** An unknown prompt, a missing required argument, a value a prompt cannot take or a
  `since` that is not a date as YYYY-MM-DD is answered with JSON-RPC `-32602`, its message naming
  the prompts there are, the arguments missing or the argument that is not a date, with the
  prompt's arguments, which `data` also lists. The SDK raised a bare error there, which the
  streamable-HTTP transport answered as `-32603` "Internal server error", saying nothing of what
  was wrong, and `what_changed` and `dependency_check` wrote any `since` text into their scripts
  unchecked.
- **The MCP server is `0.7.0`, and its tool descriptions say what a tool takes and returns,
  since 2026-12-05.** No tool description, parameter description or result-schema description
  tells the calling model what to do any more: "Give each act's `url` when you list them",
  "Store the returned `watermark` and pass it back", "the call to make next", "to repeat as it
  is", "the sentence to repeat with this row" and their like became statements of what a field
  holds, and no description ends with the pointer to the instructions it carried. The relay
  rules are said once, in the server's instructions, which now also ask that each act's `url` be
  given when acts are listed, that a read citation's `sentence` be repeated as it is, that a
  search result's `text_args` be handed to `provision_text` and that a `watermark` from
  `changes_to` or `changes_since` be passed back as `since_watermark`. A client that reads the
  tool list and never the instructions is no longer told those rules at all.
- **`tools/list` is 148,767 bytes where it was 175,873, since 2026-12-05.** Measured over the
  record package's test fixtures, serialised as the wire carries it. The published input and
  result schemas carry no pydantic `title` keywords, and the longest descriptions repeated across
  tools (a row's stored index row, an event's, the `resolved` notes, an act's names, the search
  marks and redline) are one clause each. Arguments and results are still validated against the
  server's models, so no answer moved; what a model reads of a field is shorter, and a test holds
  the list to 150,000 bytes. A property literally named `title` keeps its name.
- **`get_event` pages 15 rows by default and returns the corroboration on its first page only,
  since 2026-12-05.** On the largest hosted event, the Capital Requirements Regulation's, the
  default page of 20 rows measured 30,966 characters that day, the rows 17,371 of them and the
  corroboration 11,371, past the 30,000 the size test holds the default to, because the test's
  event carried no `disagreements` and no units named by only one signal. The test's event now
  carries both at the hosted size, on which the old default measured 33,166 and the new one
  28,296. A page reached by `cursor` answers `corroboration` null, so a client paging an event
  reads the corroboration once; it is the same on every page.
- **The MCP server posts its usage counts every minute and at a clean shutdown, since
  2026-12-05.** Up to `0.6.0` the counts were posted only by a request arriving a minute or more
  after the last post, so a refused burst followed by silence stayed in memory and a restart lost
  it. They are now posted every minute by a timer, from one task started with the server, and
  once at a clean shutdown, before the server stops; one task makes every post, so two never
  overlap, and a request no longer starts one. A crash still loses at most the last minute's
  counts, which `/privacy/` and the counts page now say in place of "lost at a restart".
- **`/about/` says what the MCP server counts, since 2026-12-05.** Its privacy paragraph names,
  beside the counts by tool and client name, the requests the budget refused that were not tool
  calls, counted by method name alone, which the server has counted since `0.5.0`; it said the
  server counted "nothing else".
- **Text a consolidation marks as deleted is no longer read as law, since 2026-12-24.** A
  consolidated document still prints what an amending act deleted, between two processing
  instructions that carry the deleting act's key. The parser dropped the instructions and kept the
  text, so repealed articles were stored, compared, explained and searched as if in force. Every
  passage marked `DELETED` is now cut before the tree is built, whatever its level and whether the
  act spelled the deletion out or it is marked as a consequence. An article or annex deleted whole
  is absent from the version that deletes it, so the diff reports it `DELETED` there with its last
  text as the before side, and `ProvisionTree.deleted_units` names it with its heading and the act
  that deleted it. A deleted part of a provision still in force leaves the text and is not listed.
  **The marks are not a fourth signal**: they come from the same file as the text comparison, so
  they never make a change agreed or `disputed`, and a test holds the diff, the corroboration, the
  explain stage and the gate to not reading them. A mark that cannot be read cuts nothing and is
  counted. Over the 541 versions the published changelogs name, 59 723 passages are cut, 180 of
  them marked as consequences, and no mark is unreadable. `docs/limitations.md` says what the rule
  leaves out, and no longer calls whole-provision deletion a case nothing had exercised.
- **No evaluation rate moved when deleted text left the parse on 2026-12-24, and the parser counts
  before and after are not comparable.** Over the committed corpus and the same 67 documents the
  parser reads 5 292 units where it read 5 382, 82 013 located nodes where it read 82 687 and 7 553
  flattened containers where it read 7 733, and nine REACH transitions count 5 fewer unchanged
  units each: Articles 112 to 116, deleted before both of their versions. 7 071 passages were cut
  and no mark was unreadable. The counts fell because less text is read. Localisation, both
  instruction pairings, classification, the disputed figure (2 of 98) and the flagship are what
  they were, so no committed floor moved. Four recorded prompts had shown the model deleted text as
  current (the AI Act's Article 10, Annex I and Annex VIII, and Article 122 of the Medical Devices
  Regulation), and those four explanations and the one judgement among them were recorded again,
  USD 0.098 by the provider's reported tokens at the published rates. Citation grounding 1.000 and
  quote fallback 0.000 are unchanged; citation validity is 1.000 over 186 keys where the recording
  before it offered 179, and the subset recording holds 9 schema repairs where it held 7, both
  counts of one recording. Judged faithfulness reads 15 of 20 (0.750) with the same five entries
  failing, the sample digest moved, and `human review` stays `pending`. The two reports are
  `reports/eval/2026-10-08-dfe620a.md` and `reports/eval/2026-12-24-4f90ed3.md`, and neither is
  adjusted for the other.
- **REACH 2008 to 2009 ships 45 changes, 37 of them disputed, since 2026-12-24**, where it shipped
  40 and 32. The pair is outside the labelled corpus. The CLP Regulation deleted REACH's Title XI,
  and its Articles 112 to 116 were read as unchanged living text. They are five `DELETED` changes
  now, all disputed, because the metadata names the title and not the articles under it. The
  structural diff against the metadata reads precision 0.178, recall 1.000 and F1 0.302 over that
  pair. The two readings are not comparable, because the text compared is a different text.
- **The published changelogs held deleted text as current until they were repaired on
  2026-12-24.** Rebuilt without writing over a clone of the public repository at `9a81a40` (72 acts,
  467 entries), each entry merged again with the signals it carries, 244 entries move. The changes
  read 3 882 where 3 723 were published, 1 118 disputed where 1 090 were, 238 `DELETED` where 59
  were, 647 `INSERTED` where 653 were, 2 956 `MODIFIED` where 2 970 were, 41 `DEFERRED` on both
  sides, and 81 rows with no text on either side where 210 were. 158 deletions are new rows, 120 of them
  disputed, and 21 rows change kind to `DELETED`. **Neither set is the other improved**: the text
  compared is a different text and the denominator moves with it. `emendrix repair evidence`
  corrects them forward, one new commit per entry, and asks the model again only where the evidence
  moved: 745 changes, of which 62 need no call because the character cap leaves their two texts
  identical. Its dry run prices all 745, so its figure is above the floor of what a pass would
  send. Those 62 were published with no explanation, so they take the corrected text and stay
  unexplained; before that rule, the same day, the repair put their old text back. The hosted
  record was repaired that day and published at `e95d54d`, and it reads the figures above. 683
  changes were explained again and none failed, over 762 requests, USD 20.00 at the published rates
  against a floor of USD 18.31, and a last dry run found nothing left to correct. The text store
  (599 versions), the search index and the substance registers were rebuilt the same day: the CLP
  Regulation's register reads 4 419 entries where it read 8 642, and REACH's 1 931 where it read
  2 086, because rows marked as deleted are no longer listed as current. A changelogs repository
  published before that date and not repaired still shows deleted articles as current.
- **The text store's layout is `1.1`, and a deleted provision is answered as deleted, since
  2026-12-24.** A stored version's header lists the articles and annexes its source marks as
  deleted, each with its heading and the deleting act and with no text. A file written before reads
  as "not known", never as "nothing deleted". The search service keeps the list in its index
  (migration `0006`), never returns a deleted provision as a result, and answers a lookup for one
  with a sentence naming the act that deleted it and the version holding its last text, or saying
  that no older version is held; where the version read carries no date it says
  neither. A `1.1` file is unreadable to a reader of the older release, so
  every reader is upgraded before the first build that writes one, and the store and the index are
  rebuilt with `--rebuild` afterwards, because neither rereads a version it already holds.
- **The MCP server is `0.8.0`, and it answers a deleted provision as deleted, since 2026-12-24.**
  `provision_history` with no row gains the `state` `deleted`; `changes_to` and `resolve_citation`
  keep `exists` at `no` and say in `sentence` that the provision was deleted; none of the three
  lists nearest locations for it; and `provision_text` returns a `deleted` field with the deleting
  act and the version holding the last text, where they are known. A search service that sends no
  such field is answered as `0.7.0` answered it. `provision_history` asks the search service only
  when it has no row, so an article with older rows whose deletion is not yet in the changelogs
  still reads `changed`. `tools/list` over the record package's test fixtures measures 149,548
  bytes. The MCP Registry carries `0.8.0` only once an image serving the card with that version is
  deployed and the operator publishes it.
- **A range, a chapter and a lettered article are read through the act's own structure, since
  2026-12-24.** The EU's metadata and the amending acts sometimes name a change by "Articles 495i to
  495v", "Chapter III" or "Article 22 bis", and until that date the articles meant were published as
  ones that source had not named, `disputed`. An article inside a longer metadata code is now that
  article. A range is a claim on every article the act holds between its two ends, in the metadata
  and in an amending act's prose. A Latin suffix is the lettered article when the text holds it. The
  metadata's role `A` means deleted, not added: over the watched acts it covers a whole article 73
  times and all 73 are deleted. **A part, title, chapter or section confirms and never adds**: it
  makes the metadata agree about a changed article it holds, and the articles in it whose text did
  not change are listed as `group_only_units` in the report and the act index, never as changes. An
  amending article that is one instruction now claims every provision it quotes, and a list under a
  numbered paragraph is read when that paragraph opens with "is amended as follows". The payload is
  schema `1.4`, whose signals carry `groups`; in an older document their absence means that a
  division, if one was named, was only counted. With the new list `tools/list` of the MCP server
  measures 149,951 bytes over the test fixtures, where it measured 149,548 earlier that day.
- **What those readings still leave out, as of 2026-12-24.** Counted in the signal's note: a code
  that names only a heading, a recital or a bare annex; a division the act prints twice or not at all
  under that name; a range whose ends are not both in the text; and a lettered article no compared
  version holds, which stays a claim on the article without the letter. An amending act's
  instruction that names a division and no article claims none of its articles. Not counted
  anywhere: a clause that names two ranges is read as its first article only, and an article number
  is read with one letter after it, so "Article 325az" is read as Article 325a.
  `docs/limitations.md` has the full list.
- **No evaluation figure moved when ranges and divisions began to be read on 2026-12-24.** The corpus
  names no range, division or lettered article in its 18 transitions, so it does not test these
  rules, and the pinned acts under `tests/fixtures/eu/places/` do. The report gains two counts,
  `group_confirmed_units` and `group_only_units`, both 0: a unit the metadata names only through a
  division is left out of both sides of every pairing and out of the classification, because a
  division agrees with whatever it holds. Two annotations of REACH's Annex XVII in the window ending
  2021-02-15 read `DELETED` where they read `INSERTED`, below a unit that is modified either way. No
  prompt changed, no recording was made, and `human review` stays `pending`. A re-score on the same
  date supersedes the earlier one, so `reports/eval/2026-12-24-e676b17.md` is replaced by
  `reports/eval/2026-12-24-4f90ed3.md` rather than joined by it, and the two carry the same figures.
  Its review sheet is the one already generated for that date, over the same twenty entries.
- **REACH 2008 to 2009 ships 32 disputed changes of 45 under these readings**, where it shipped 37
  earlier on 2026-12-24. The metadata's `TIT XI` confirms the deletion of Articles 112 to 116, and
  nothing else in the pair moved. The structural diff against the metadata leaves those five units
  out and reads precision 0.200, recall 1.000 and F1 0.333 over 40 units, where it read 0.178, 1.000
  and 0.302 over 45. The two are not comparable, because the denominator is a different one.
- **The published changelogs counted these gaps of our own reading as disputes until they were
  repaired on 2026-12-24.** `emendrix repair places` ran over the hosted record at `e95d54d` (72
  acts, 467 entries). It rewrote 82 entries, and in 46 of them the signals of at least one change
  moved. The record then held 3 878 changes where it had held 3 882, 621 disputed where 1 118 had
  been, and 77 rows with no text on either side where 81 had been; the Capital Requirements
  Regulation (`32013R0575`) read 223 disputed where it had read 446. **The two sets
  answer different questions and are not comparable.** No text was compared again and no change was
  judged again: a source that named a chapter or a range had been counted as naming nothing. 493
  changes stopped being disputed and none started. Nine rows went, all with no text and no prose: `AR
  495i-495v`, and eight for the plain article a Latin suffix had been read as. Five came, with no
  text and disputed: Article 220a of `32013R1308` and Articles 6a, 6b, 8a and 8d of `32009R1060`. 15
  articles are listed in `group_only_units`. Of the 621, the metadata alone is silent about 258,
  both other signals about 126 and the instruction parse alone about 116; 77 have no text on either
  side, and in 44 the signals name different kinds of change. The pass asks no model and carries
  every explanation over. It leaves two things as they are: `02008R1272-20270101`, because its
  notice has gained an annotation since it was published, and 14 entries whose amending act today's
  reader finds one article in (13 consolidations dated 2024-01-09 made by `32023R2869`, and
  `02012R0236-20240116` made by `32023R2845`), because the repair corrects a signal and does not add
  one that took no part. The repaired record was published at `7a190e0`, and a last dry run found
  nothing left to correct. A changelogs repository published before that date and not repaired
  still shows the earlier counts.
- **The CRR's Title IV of Part Three is read whole, since 2026-12-25.** Nine consolidations, from
  2021-06-29 to 2025-01-01, close that title after its second chapter and print Chapters 3 to 6
  beside it, so the metadata naming the title did not reach the 44 articles they hold (Articles
  428i to 428az), and those shipped `disputed`. A chapter standing directly in a part now joins the
  title before it when its number is the next one after that title's last chapter, and otherwise
  stays where it is printed. Over the 541 versions the record names, nothing else moved.
- **A change says when it is only a matter of marks, and when it is a correction, since
  2026-12-25.** `same_letters` holds when both texts have the same letters, digits and mathematical
  signs, so only capitals, spacing, punctuation or other symbols differ. `corrected_by` names the
  corrigenda when the consolidated text marks every new edit in the provision as theirs, and stays
  empty when one mark names an amendment or nothing readable. Neither says the edit has no effect,
  and neither moves `disputed`: the marks sit in the file the diff compares, so they explain a change
  and are no fourth signal. The site, the changelogs, the provision feeds, the API, the emails and
  the MCP server show both. The payload is schema `1.5`; an empty `corrected_by` means none found or
  none read. `emendrix repair corrections` labels entries published before. The service gains
  migration `0007`. The MCP server's row descriptions were shortened to make room: `tools/list`
  measures 149,919 bytes over the test fixtures.
- **No evaluation figure moved on 2026-12-25, so no new report was written.** The corpus run again
  with both changes gives `reports/eval/2026-12-24-4f90ed3` figure for figure. No title in the corpus
  is closed early, and neither label is a figure. No prompt changed, no recording was made, and
  `human review` stays `pending`.
- **The published record was repaired under both readings on 2026-12-25.** `emendrix repair places`
  and then `emendrix repair corrections` ran over the hosted record at `30fd58e` (72 acts, 467
  entries), and `emendrix index rebuild` after them. One entry of the CRR stopped disputing 44
  changes, and 48 entries gained 451 `corrected_by` labels. The record holds 3 878 changes, as before,
  and 577 disputed where it held 621; the CRR reads 179 where it read 223 and no other act moved. The
  two counts are not comparable, because a title had been read as shorter than it is. 88 of the
  corrected changes are disputed and stay so. 91 changes read `same_letters`, 32 of them disputed. No
  change started being disputed, no text or explanation moved, and no model was called.
  `02008R1272-20270101` was skipped again, because its notice has changed. The repaired record was
  published at `ecbe889`, and a last dry run of each repair found nothing left. A service database
  loaded before the index carried `same_letters` needs one `load --rebuild` to show it.
- **More of what an amending act's instruction names is read, since 2026-12-25.** Until that date part
  of what an act ordered was not read, and a changed provision left out that way could ship `disputed`,
  as one the instruction had not named. Every member of a list is a claim now ("Articles 30, 31 and
  32"); an article number keeps all its letters, so "Article 325az" is no longer read as Article 325a;
  "Annex I is amended in accordance with Annex I to this Regulation" modifies the first of those two
  annexes; a new annex is an insertion; and deleting something inside a provision modifies it. A
  clause that names only a part, title, chapter or section confirms the changed articles inside it
  and adds none. An article a replacement quotes and does not name is a claim with no kind.
  Paragraphs that each give an instruction are read apart. No text is compared differently and no
  model is asked. Counts of disputed changes before and after that date are not comparable, because a
  source that had been read in part had been counted as silent.
- **A deferral of dates is read in full or dates nothing, since 2026-12-25.** Points without brackets,
  letters listed under a point and ranges of points are read. A statement read only in part no longer
  gives a date to any part of it. That also withdraws dates that had been read rightly: no
  instruction of `32024R2865` or `32019R0876` carries one since. An instruction without a date is
  claimed in every window its act touches, so in the CLP Regulation's consolidation of 2024-12-10 the
  reading of 2026-12-25 names `32024R2865` for Article 1, Annex II and Annex VIII, although the act
  applies those instructions from 2027-01-01, 2026-07-01 and 2027-01-01. The three changes are
  `disputed` under either reading.
- **What an amending act's clauses still leave out, as of 2026-12-25.** Counted: orders written with
  "shall be replaced" or "shall be deleted"; clauses that name only the act; clauses about the
  heading of a division; ranges and divisions the act's structure does not resolve. Not counted
  anywhere: the detailed instructions inside an amending act's own annex; a list that cannot be
  followed to its end, which is read by its first member; and "Annex II and III" with the singular
  word, which is read as Annex II. `docs/limitations.md` has the full list.
- **Both instruction pairings are computed over 13 transitions since 2026-12-25, where they were over
  7, and the figures are not comparable.** Six REACH transitions have one clause each, which points at
  the amending act's own annex. It was unread, so the parse had no reading of them and they were left
  out of both pairings; each now claims one annex. `reports/eval/2026-12-25-cf88efb.md` reads 72 units
  on each side where `reports/eval/2026-12-24-4f90ed3.md` reads 66, 0 unread instructions where that
  reads 6, and precision, recall and F1 of 1.000 in both. Localisation, classification, the disputed
  figure (2 of 98), the parser counts, the flagship and the model layer did not move, so no floor
  moved. No prompt changed, no recording was made, and `human review` stays `pending`.
- **`emendrix repair places` was rehearsed on 2026-12-25 over a copy of the public record at
  `ecbe889`** (72 acts, 467 entries, 3 878 changes). Nothing was published, so these are figures of a
  rehearsal and not of the hosted record. It would rewrite 50 entries. Disputed changes would read
  457 where the record reads 577: 120 rows would stop being disputed and none would start, and 24
  more would change `dispute_reason` and stay disputed. The two counts answer different questions and
  are not comparable. The 77 rows with no text stay, no text or explanation moves, and no model is
  called. A second pass found nothing to do. `02008R1272-20270101` is skipped, because its notice has
  changed since it was published. Two things would stay as published. An entry is not rewritten when
  only a signal's note would change, so 22 entries would keep a coverage figure computed the older
  way, beside entries that carry the newer one. And an instruction signal that took no part is not
  added: of the 137 such entries that can be computed again, 121 would have one if they were
  published now, and a new consolidation of the same kind will carry one.
- **The hosted record was brought under that reading on 2026-12-25** with `emendrix repair places`,
  published at `4cb86d8` where the record stood at `ecbe889`. 50 of 467 entries were rewritten, one
  commit each. Disputed changes read 457 where they read 577: 120 rows stopped being disputed and none
  started. The two counts are not comparable, for the reason given above. Changes stay 3 878 and rows
  with no text stay 77, no text or explanation moved, and no model was called. A second pass found
  nothing to do. `02008R1272-20270101` was skipped, as in the rehearsal, and what the rehearsal said
  would stay as published did. A changelogs repository published before that date still shows the
  older reading until the same command is run over it.
- **A change with an edit past the character cap is not explained, since 2026-12-25.** The model is
  shown the first 40 000 characters of each text. Until that date only a prompt whose two shown parts
  were identical was refused, so a long annex was explained from whatever changed near its start. In
  REACH's consolidation of 2012-06-05 the one edit to Annex XVII adds entry 61, and the published
  sentences said the visible portions were "substantively identical". The stage now finds where the
  last edit to a letter, digit or mathematical sign ends and does not ask when that is past the cap on
  either side. **Fewer changes carry an explanation as a result, and no measured rate improved.** No
  prompt, recording or published figure moved: none of the 55 subset changes is refused.
- **`emendrix repair withdraw` was rehearsed on 2026-12-25 over a copy of the public record at
  `4cb86d8`** (72 acts, 467 entries, 3 878 changes). Nothing was published, so these are figures of a
  rehearsal. It would take back 116 explanations in 82 entries: 114 by the rule above, and two in the
  CLP Regulation named by hand because they contradict the texts beside them (Annex IV at 2015-01-01
  and Annex III at 2022-12-17). Some of what goes is true as far as it went. No text, signal or
  dispute moves, and no model is called.
- **The hosted record was brought under that rule on 2026-12-25** with `emendrix repair withdraw`,
  published at `19bcb75e` where the record stood at `4cb86d8`. 116 explanations were taken back in 82
  of 467 entries, one commit each, as rehearsed: 3 615 changes carry an explanation where 3 731 did.
  Changes stay 3 878 and disputed changes 457, no text or signal moved, and no model was called. A
  second pass found nothing to do. The withdrawn sentences stay readable in that repository's
  history. A changelogs repository published before that date keeps such explanations until the same
  command is run over it.
- **A change can name the table rows it moved in one computed sentence, since 2026-12-25.** It says
  which rows of a substance table are new, which read differently and which are gone, by number,
  name and one identifier, up to ten by name and the rest counted, then what was not compared. It is
  computed from the row diff and written by no model, and no judging stage reads it. It is left out
  where naming the rows could mislead: not shown when the later text still prints an identifier of a
  row that is gone, not when a row that differs holds the same letters and digits, not when a row
  differs only by cells that another moved row of its table took or gave, and not when ten or more
  changed words lie outside the listed rows. Read over the public record at `19bcb75e` on 2026-12-25
  (467 entries), 209 changes have moved rows and 100 of them get the sentence; the other 109 keep
  the plain count. That was a reading, and nothing was published by it. **No sentence means "not
  shown", not "no row moved", and none ever says that nothing else changed.** The site's pages, the
  provision feeds and new Markdown print it. The act index stores it as `row_note` on each row, with
  `""` where there is none, and the emails, the private feed and the MCP server read it from there.
  The index schema stays `1.0`, and the payload, which does not carry it, stays `1.5`. An index
  written before the field gains it from `emendrix index rebuild`, and a service database then needs
  one `load --rebuild`. The service gains migration `0008`; a service image older than that
  migration reports not ready once it has run. The MCP server is `0.9.0`, with `tools/list` at
  149,966 bytes over the test fixtures. It is not an explanation, so the number of explained changes
  is as it was. No prompt, recording or published figure moved, and no model was called.
  `docs/limitations.md` has what the sentence cannot see. The hosted record's index was rebuilt with
  it on 2026-12-25, published from `19bcb75e` to `02962b09`: one commit of 72 `index.json` files,
  100 rows with a sentence, and no entry rewritten. A second run found nothing to write, and no
  email went out because of it. The MCP Registry lists `0.9.0` since the same day.
- **A large provision's redline is made word by word since 2026-12-26.** Above 20 000 words the site
  compared two texts by their lines as printed, and a consolidation often breaks the same table into
  lines differently from the one before it, so lines that say the same thing were marked as changed.
  REACH's Annex XVII of 5 June 2012 gained one entry, and its page said the texts differed too much
  and printed both in full. Lines are matched by their words now, and the matcher runs only between
  them. Over the 119 published changes of that size that have an edit past the explain stage's
  character cap, measured on record `02962b09`, the characters marked fell from 16.6 to 6.1 million
  and none is shown as two full texts. **It is a fix to how the pages compare and no provision's
  change moved**: no entry, count of changes, evaluation figure or recording did, and no model was
  called. The character counts and the weight an index item carries are not comparable for these
  provisions before and after that date. The number on a folded run was short by the line breaks
  inside it, on every page, and is right now. The first build after the upgrade computes every
  comparison again.
- **The reason on an inserted provision's unknown application date says only what was read, since
  2026-12-26.** It said that "an inserted provision states its own application date only in prose".
  That is a claim about the law's text, and nobody had checked it. It now reads "no application date
  was read for this inserted provision", which does not say that no date exists or where one is.
  `applies_from` moved nowhere: every date that was `unknown` still is. The sentence is also in the
  explain prompt, so eight explanations and two judgements of the AI Act were recorded again. The
  explanations cost USD 0.077 by the provider's reported tokens at the published rates; a
  judgement's tokens are not stored, so its cost is not stated.
- **Judged faithfulness reads 14 of 20 (0.700) over the recording of 2026-12-26, and 15 of 20 over
  the one before it.** They are readings of two recordings, at n = 20 where one entry is worth 0.05,
  and neither is adjusted for the other. The entry that differs is the AI Act's Article 60a: the
  judge says the new explanation misstates its paragraph 6, which has nothing to do with dates.
  Article 75b, judged again too, passes as before. Citation validity is 1.000 over 184 keys where the
  earlier recording offered 186, and grounding 1.000 and fallback 0.000 read as they did. No
  deterministic figure moved, no committed floor was breached or changed, the sample digest moved,
  and `human review` stays `pending`. The reports are `reports/eval/2026-12-25-cf88efb.md` and
  `reports/eval/2026-12-26-787e18d.md`.
- **`emendrix repair reasons` was rehearsed on 2026-12-26 over a copy of the public record at
  `02962b09`** (72 acts, 467 entries, 3 878 changes). Nothing was published, so these are figures of
  a rehearsal. It would replace the old sentence on 643 changes in 96 entries, one commit each, and
  in 44 Markdown files. No date, verdict, text or explanation moves: disputed changes stay 457 and
  explained changes 3 615. The entries are written in today's format, so 59 payloads of an older
  schema become `1.5`, and 26 further Markdown lines in 8 entries take the words the current writer
  uses for a dispute, an edit of punctuation only, moved table rows and a summary. A second pass
  found nothing to do. Until the command is run over it, a changelogs repository published before
  that date keeps the old sentence.
