"""The dated record of every regeneration of the committed golden tree.

Each paragraph is one regeneration, in the house form: which files moved, by what, and
whether any measured figure moved with them. It is a record rather than documentation, so
nothing is ever trimmed from it, and it is a module of its own because it grew to half of
`test_golden.py` and pushed that module past its size cap on 2026-09-02; the properties and
the regeneration instructions stay there, beside the assertions they describe. The first
reading, on 2026-08-12, is described in that module's docstring, since it is the bar every
reading below was held to.

Read again the same day, when two files moved and nothing else did. The MDR act page carries a
new recording of its nine explanations and, in the collapsed before/after blocks, provision text
that keeps its words apart across block boundaries. The methodology page's provenance line and
its sampled-faithfulness cell follow the newest report, which is what the newest-report rule
in `test_golden.py` makes them do.

Read again on 2026-08-13, when the hand review of the 2026-08-12 recording was published. Two
files moved: the methodology page, whose spot-review cell names a reviewer and a date instead of
`pending` and whose provenance line follows the newest report, and that page's `lastmod` in the
sitemap. No measured figure moved with them.

Read again on 2026-08-14, when the footer grew the sentence naming the public changelog-data
repository. Nine files moved, the nine pages that carry the footer: `404.html`, `index.html`,
`acts/index.html`, `feeds/index.html`, `methodology/index.html`, and the four act pages under
`acts/`. Each moved by that one footer line, which now says the changelog data is public in the
changelog repository, in plain words because the golden build passes no `--changelogs-url`; the
linked form is asserted next to the shell itself. No feed, no `sitemap.xml` and no `style.css`
moved, and no measured figure moved with them.

Read again on 2026-08-14, later the same day, when the methodology page stopped claiming that
the only links leaving the site go to EUR-Lex. One file moved, `methodology/index.html`, by one
sentence: the closing claim now says no link leaves the site except to EUR-Lex and the
repositories the page names, which stays literally true here, where the golden build passes
neither repository URL and the how-built paragraph keeps its old wording, and on a deployment
that configures both links. The footer line of the earlier entry did not move again, no other
page moved, and no measured figure moved with it.

Read again on 2026-08-31, when every dated line on the site started naming its clock. Two
files moved. The acts index row and its meta description stopped saying "last amended": the
label had printed `event_dated`'s fallback, a detection date, as an amendment date, so an act
touched only by a backfill read as amended the day the backfill ran. The row now says
"in force" or "detected", the words the home page cards already used, and the MDR act page's
header says "newest amendment in force 2020-04-24" where it had claimed "reflects the
consolidated version of" over the same ambiguous value. No measured figure moved with them.

Read again on 2026-08-31, later the same day, when the site started counting events naming no
amending act apart from amendments. One file moved, `acts/index.html`, by one line: the lede
now reads "1 amendment event recorded, plus 0 events naming no amending act", both numbers
always printed so the split can never quietly collapse back into one figure. Nothing else
moved, because the golden's one event is the MDR postponement, whose window names `32020R0561`
and which is therefore not in the class: the front-page exclusion, the event label, the row
fallback and the feed lead are all asserted on toy entries in the unit suites instead. No
measured figure moved with it.

Read again on 2026-08-31, later again, when the act page split into a timeline and one page per
event. Ten files moved. The four act pages became indexes: a card per event keeps the versions,
the facts lines and the `id` every feed entry was published under, and links the event's own
page, which is new under `acts/<slug>/<key>/` and carries what the card used to hold, the
change blocks and the verbatim text, beneath a header naming the act. The MDR feed and the
global feed keep every `<id>` byte-identical and move only `<link rel="alternate">` to the
event page, so no subscriber is re-notified; the sitemap gains the event page under the event's
own date; the search index sends provisions to the event page at the same fragments; the home
card follows. The live site's heaviest act page was 6.1 MB in one document when this was
decided, and the split bounds a page by one consolidation instead of by an act's whole history.
No measured figure moved with it.

Read again on 2026-09-02, when every page started naming its act the way a person types it.
Seven files moved. The AI Act and REACH act pages, the two the example watchlist gives a
`long_name`, carry the long form as H1, in the title as `{long name} ({label}): every
amendment`, in the description and as the JSON-LD `Legislation`'s `name`, with the short label
on the facts line before the key and as `alternateName`; the MDR and DSA act pages, which carry
no long name, moved by `: every amendment` in the title alone. The MDR act page also renders
its official title whole, all 284 characters, where it had been cut at the changelog's cap with
`[…]`: the cut stays in the changelog and on the acts index, which is a list. The MDR event
page's title moved from the version pair to `9 provisions changed, in force 2020-04-24`, and
its description says the same in a sentence. `acts/index.html` links the long form on two rows
with the label beside it, and `search-index.json` gained one alias row, REACH's long form; the
AI Act's was already an alias and is indexed once. Every feed and `sitemap.xml` are
byte-identical, and so is `index.html`, whose card builds its dated words through the same
one helper the event title now uses. No measured figure moved with it.

Read again on 2026-09-02, later the same day, when every provision on an event page became a
heading. Two files moved. The MDR event page's nine change blocks each open with an `<h3>`
holding the pill, the coordinate and the title as three spans, where a paragraph had held
them with a dash between, and the applies line follows as a paragraph of its own; above the
first block the page gains a `nav.touched` listing the nine provisions in the page's own
order, each a fragment link to the anchor its block already carries, because nine is past the
six at which a list stops being a second copy of what is on screen. Every `id` on the page is
byte-identical and stays on the `div`, so the search index, both feeds and `sitemap.xml` did
not move. `style.css` gained seven lines, the minimum for the heading and the list to keep
the page's current look. No measured figure moved with it.

Read again on 2026-09-03, when the site gained a page saying who runs it. Twelve files moved.
`about/index.html` is new: what emendrix is in one paragraph, what it is not in the
disclaimer's own words, the two repositories in the footer's linked-or-plain form, and what
the site does on a reader's machine. It carries no "Who runs it" section, because that
section renders only from the three command-line values a deployment supplies and the golden
build passes none of them; the configured shapes are asserted on a rendered string in
`test_about.py` instead, since nothing personal is committed here. The ten pages that carry
the shell each moved by three edits and no others: the header bar gained a fourth link, the
footer gained a closing one, and the disclaimer paragraph stopped printing `Not legal advice`
twice, its lead now bolded inside the constant rather than prefixed to it. `sitemap.xml`
gained one `<url>` with no `<lastmod>`, the about page's content moving with the build rather
than with the corpus. Both feeds, `search-index.json`, `robots.txt`, `style.css` and the three
assets are byte-identical. No measured figure moved with it.

Read again on 2026-09-03, later the same day, when the stylesheet became a package and the
front door and the roster were rebuilt around it. Three files moved. `style.css` grew from
8111 to 11 504 bytes: a type scale and a spacing scale the rules now read instead of writing
their own sizes, a reading measure on prose, a visible focus ring on every interactive
element, a print block, and the rules for the two reshaped lists. It is one file the whole
tree shares, so those 3393 bytes are paid once per reader and never per page. `index.html`
gained 53 bytes: the credibility strip moved above the list it qualifies, and the card became
name first, its heading now the act and the link alone, with the counts on their own line and
the version pair below them in the mono face at reduced contrast. `acts/index.html` gained
273: 15 bytes for each of three lists that named themselves `roster`, and 57 for each of four
rows that gained the act's key beside its label, spans and the two literal spaces that keep
the row readable with no stylesheet at all. No palette value moved, which is why `og.png`
and the other two assets are byte-identical, and the fourteen contrast pairs the new
`test_style.py` measures pass in both schemes over the palette as it already stood. The nine
other pages, both feeds, `sitemap.xml`, `search-index.json` and `robots.txt` are
byte-identical, and no pinned size moved: the chrome markup did not change, and the heaviest
page in the tree is the MDR event page, which this pass did not touch. No measured figure
moved with it.

Read again on 2026-09-03, later again, when the act page and the event page were rebuilt around
what a reader arrives asking. Six files moved. Each of the four act pages split its header in
two: the identifying facts stay in `p.facts`, and the Atom feed and the EUR-Lex link move to a
`p.links` of their own, 18 bytes a page, because an action sitting in a chain between a domain
and a date read as another fact about the legislation. The MDR act page and the MDR event page
share the other change, 28 bytes each: an event now opens with its date as the `<h2>` and
carries the version pair below it in `p.ident`, one `<code>` where the heading had two, so the
heading answers when and the identifier stays on the page one step down. Every `id`, every
fragment link and every relative path is byte-identical, which is why both feeds, `sitemap.xml`
and `search-index.json` did not move, and neither did the home page, the roster, the about,
methodology, feeds and 404 pages or the three assets. `style.css` grew from 11 504 to 13 330
bytes, paid once per reader for the whole tree: the timeline is drawn as one, a rail with a node
per event in place of four rounded cards; a change block gained horizontal padding so the tint
on `.chg:target` has room and its title reads in the sans beside the coordinate; the touched
index became one wrapping row instead of two columns, so forty-five provisions cost a few lines
of height; the diff and the verbatim blocks gained line height, both tints state `--fg` rather
than inheriting it, and an elided run is a bordered chip that says what it stands for.
`.chg:target` is named again in the print block, a pseudo-class selector outranking the blanket
line whatever the order. No hex value moved, so the fourteen contrast pairs are unchanged in
both schemes and `og.png` is byte-identical. `_LARGEST_PAGE` moves by the 28 bytes above and
both at-scale pins by the same change over two hundred events. No measured figure moved with
it.

**2026-09-03, four fixes read off a measured build.** Every one of the twelve pages moved by
the same 82 bytes of chrome: a skip link, off-screen until it takes focus, as the first
focusable element on the page; `aria-label="Site"` on the header navigation, because an event
page whose provision index is also a `<nav>` announced two landmarks with one name between
them; and the `id` the skip link points at, on `<main>`. Three pages moved by more. The about
page no longer reprints the disclaimer under "What it is not", the footer carrying that
constant here as on every other page, and says what the tool is not in its own words instead;
a reader who met the same sentence twice on one screen read the second as a further claim to
compare against the first. The MDR act and event pages each gave back 23 bytes: the heading of
an event names one clock and its date, so the line under it carries only the clock the heading
did not, while an event with no in-force date says so and one carrying several lists them all.
Those two pages also gained 43 bytes for the class that keeps `EUR-Lex` off the line break it
took at 390px. Both feeds, `sitemap.xml`, `search-index.json`, `robots.txt` and the three
assets are byte-identical, and no `id`, fragment link or relative path moved. `style.css` grew
from 13 330 to 14 424 bytes, paid once per reader: the skip link's own rules, and a bound on
the act page's index, which `<details open>` had left unbounded below 60rem, where an act with
hundreds of provisions stood 20 510px tall on a 390px screen and pushed the timeline below all
of it. The index prints whole, a scroll box being unscrollable on paper. No hex value moved, so
the fourteen contrast pairs are unchanged in both schemes and `og.png` is byte-identical.
`_LARGEST_PAGE` moves by 102 bytes; `_HEAVIEST` falls 4518, the first downward move that pin
has made, and `_TOTAL_BYTES` rises 7282, 201 pages of chrome less 400 dates lines. No measured
figure moved with it.

**2026-09-03, five places where the site's own claim about itself was false.** One file moved,
`style.css`, from 14 424 to 14 976 bytes, paid once per reader for the whole tree. The palette
gained `--edge` in both schemes, the colour of a component boundary as distinct from the
hairline `--rule` draws: the pill and the tag border in it, at 3.20 to 3.75 light and 3.44 to
4.42 dark over the three surfaces they sit on, where `--rule` had drawn them at 1.31 and 1.46,
under the 3:1 WCAG 2.1 SC 1.4.11 asks of a boundary carrying no text. Inserted text inside a
diff is now underlined on screen as well as tinted, so neither mark depends on colour, and the
print block's `.diff ins` line is gone, having been compensating for exactly the gap the screen
rule now closes. `test_style.py` measures the three new pairs against a second, separate
minimum. Nothing else in the tree moved: no page carries a bare head code, the golden build
passes no `--repo-url`, so the methodology page's provenance line still prints its path as
text, and it passes no `--contact`, so the about page renders no address for the new opt-out
markers to wrap. Both feeds, `sitemap.xml`, `search-index.json`, `robots.txt` and the three
assets are byte-identical, `og.png` included, none of the four hexes it copies having moved,
and no pinned size moved: the two at-scale pins and `_LARGEST_PAGE` count pages, and this pass
changed one asset. No measured figure moved with it.

**2026-09-03, the amending act named on every surface.** Seven files moved and every one of
them says which instrument made an event. The MDR event page gained 618 bytes: a
`p.amending` line under the version pair, the number `Regulation (EU) 2020/561` linked to
EUR-Lex with `32020R0561` beside it, and under that the recorded official title of that
regulation, printed verbatim from the instruction signal's own claim, which is the one place
those words appear on the site. Its title and description name the instrument too, and each is
written three times in the head, so most of the rest of the growth is there; the description
also stopped repeating the version pair the page carries under its own heading and now names
the consolidated version the text was read from. The act page's timeline card gained the same
`p.amending` line and not the official title, thirty events being thirty titles. The front
page's card reads `9 provisions by Regulation (EU) 2020/561 · in force 2020-04-24`, the clause
riding with the count it is a count of, and the roster row's date fact gained the same clause.
Both feeds gained 63 bytes: the entry title is now the event page's own minus the site's name,
and the summary names the instrument by its number after the counts. Every feed `<id>` is
byte-identical, which is the promise that may never move; `sitemap.xml`, `search-index.json`,
`robots.txt` and the three assets are byte-identical too, `og.png` included, and no anchor or
relative path moved. `style.css` grew from 14 976 to 15 300 bytes for two rules and their
comment, and no hex value moved, so the contrast pairs are unchanged in both schemes. The name
shown is a label the watchlist declares, else the number rendered from the CELEX by the
convention of its year, else the key, and the CELEX stays beside it wherever a number is shown.
`_LARGEST_PAGE` moves by 618 bytes and `_TOTAL_BYTES` by 4508, about 23 bytes on each of two
hundred event pages whose titles and descriptions were reworded and which name no amending act
at all. No measured figure moved with it.

**2026-09-03, the amending instrument given a page.** Two files were added and fourteen moved.
`amendments/index.html` is the roster of every instrument a committed event names, one row per
instrument under the year of that instrument's newest event, and
`amendments/32020R0561/index.html` is the one instrument the golden corpus names: its number as
the heading, the recorded official title verbatim under it, its CELEX linked to EUR-Lex, and
then the Medical Devices Regulation with the timeline card of the one event it produced there
and, under the card, the nine coordinates that event's changes attribute to it, each linked to
its own block on the event page. Its `ld+json` declares a three-rung breadcrumb and a
`Legislation` whose `legislationChanges` names the act it moved; `legislationIdentifier`
carries the CELEX, and `legislationAmends`, which the technical review suggested, is not a
schema.org property and appears nowhere. Every page on the site gained the header bar's fifth
link, `Amendments`, between `All acts` and `Methodology`, which is the whole of the diff on ten
of the fourteen. The MDR event page gained 157 bytes: that link at three directories down, and
a line under the act's facts pointing at everything `Regulation (EU) 2020/561` amended. It is
the act's only event, so it carries no pager; an act with a history now closes each event page
with the events either side of it, older as `rel="prev"` because the timeline runs newest
first, each named by its own dated words. `sitemap.xml` gained the roster, dated by the newest
event on the site like the home page, and the instrument's page, dated by its newest event.
`search-index.json` gained two rows for that instrument, one of kind `amending` under the
number it is shown by and one of kind `celex` under its key. `style.css` grew from 15 300 to
16 201 bytes for the amended-act section, the event pager, their comments and one widened
selector, the timeline's rail now being drawn on both pages that carry a timeline, and no hex
value moved, so the contrast pairs are unchanged in both schemes. Both feeds,
`robots.txt` and the three assets are byte-identical, `og.png` included, every feed `<id>` with
them, and no anchor or relative path already published moved. `_LARGEST_PAGE` moves by 157
bytes, `_HEAVIEST` by 43 and `_TOTAL_BYTES` by 43 917, three quarters of that last being the
pager on two hundred generated event pages. No measured figure moved with it.

**2026-09-03, one page per provision.** Nine files were added and four moved. Each of the nine
is one coordinate the golden's single event touched, at `acts/32017R0745/<slug>/`, where the
slug is `location_slug` of the canonical string (`ar-113`, `an-ix`) and never a human reading
of it. A page carries the coordinate as its H1 in human form, the act and its identifier, the
provision's own title from the consolidated text where that says more than the H1 already does
(`Penalties` under `Art. 113`; `ANNEX IX` under `Annex IX` is skipped, case and whitespace
folded for the comparison and nothing stored rewritten), a count of the history, and then one
step per event that touched it. This act has one event, so each of the nine has one step: the
date with its clock, the change type, the instrument linked to its own page with the CELEX
beside it, the applies-from line, the sentences that survived the gate, and the verbatim text
open in a `<details>`. An older step would carry a link to the block on its event page instead
of the text, which is the weight rule these pages exist under and which no page in this golden
exercises. The step id is the anchor the event page already publishes, so nothing addressable
was minted. Each page's `ld+json` declares four breadcrumb rungs and a `WebPage` whose `about`
is the act's `Legislation` extended by one `hasPart` carrying the coordinate's name and nothing
else: a provision has no address at EUR-Lex that resolves and no identifier outside this
corpus's location vocabulary. The MDR event page gained 102 bytes, the nine coordinates in its
change headings now being links to those pages. The act page lost 360 bytes: each entry in its
touched-provisions index linked the newest change's fragment on the event page and now links
the coordinate's own history, which is the question that index has always been asking.
`sitemap.xml` gained the nine pages, each dated by the newest event that touched it, which for
this act is the only one. `search-index.json` lost 360 bytes for the same reason, its nine
provision rows moving off the event anchors and onto the pages; the labels are unchanged, and
the dedupe by canonical string now means one page rather than one arbitrary event.
`style.css` grew from 16 201 to 16 926 bytes for three
rules and their comments, the coordinate link and the two that set a step's margins and heading
level, and no hex value moved, so the contrast pairs are unchanged in both schemes. Both feeds,
`robots.txt` and the three assets are byte-identical, `og.png` included, every feed `<id>` with
them, and no anchor or relative path already published moved. `_LARGEST_PAGE` moves by 102
bytes and stays the MDR event page; the largest of the nine new pages is 11 225 bytes.
`_HEAVIEST` moves down by 3586, the at-scale act index having 401 shorter sidebar links, and
`_TOTAL_BYTES` by 1 036 140 over 401 new pages. No measured figure moved with it.

**2026-09-03, wayfinding on the pages that show a change.** Eleven files moved and none was
added. The MDR event page, which carries nine changes and so renders the index, now wraps that
index and the blocks in the act page's own two-column grid: at 60rem and wider the index is a
sticky column beside the changes, and below it the wrapping row is untouched, uncapped and
exactly as it was. The index opens with `9 changes in this event`, the label a column needs when it
stands on its own, counting the blocks it lists rather than the provisions those blocks touch,
because a coordinate one event touched twice is two blocks and the facts line above already
counts provisions; every change heading ends with a `§` permalink to its own block,
named for a screen reader because the mark is a symbol; and the page closes, inside the
section holding the blocks, with a link back to `#content`, the id the skip link already
targets. All three key off the one threshold the index does, so a short page gained none of
them. The nine provision pages gained the same permalink on each step heading, on the same
anchor, so one change is linkable from either view of it. The citations moved out of the
sentences: a change now ends with one `<p class="cites">Cited: ...</p>` of its distinct
citations in first-mention order, deduplicated by the rendered pair of address and label
rather than by address alone, each label held on one line. Eighteen inline pairs on the event
page became nine rows, and Art. 59, whose three sentences each cited the same single anchor,
prints it once. Nothing below the page moved: the committed Markdown and JSON keep every
citation on the sentence that carried it, which is the form the citation gate resolves and the
eval harness counts, and neither file in the changelog repository differs by a byte.
`style.css` grew from 16 926 to 18 701 bytes for the grid at one media query, the permalink,
the citation row, one margin on the index's new label, and their comments, plus three print
rules that un-cap the column and take the permalink and the back link off paper; no hex value
moved, so the contrast pairs are unchanged in both schemes and every colour used here is a
token already measured. Both feeds, `sitemap.xml`, `search-index.json`, `robots.txt` and the
three assets are byte-identical, `og.png` included, every feed `<id>` with them, and no anchor
or relative path already published moved. `_LARGEST_PAGE` moves by 491 bytes and stays the MDR
event page, about 1050 of wayfinding less about 559 the citation row gave back; `_HEAVIEST`
does not move, its page being a timeline of cards with no change block on it; `_TOTAL_BYTES`
moves by 133 304, which is 1600 permalinks over two hundred event pages and four hundred and
one provision pages of diff-only changes, where no citation row exists to pay any of it back.
No measured figure moved with it.

**2026-09-03, how much of each provision moved.** Twelve files moved and none was added: the
MDR event page, its nine provision pages, `methodology/index.html` and `style.css`. Every
change now prints the characters the comparison under it marked inserted and deleted, beside
the pill in the heading on both surfaces that show a change, with a `title` saying what the
characters are and, at line granularity, that a whole changed line is counted. The event
page's index carries the same figure per item, a weight class by decade of characters, and
the event's totals on its label, `9 changes in this event · +1,050 −248 characters`. The
reading of that page is the point of the pass: six of the nine changes are date moves of 4 to
50 characters and three are prose, +576 −15 on Art. 59, +236 −130 on Art. 123, +151 −16 on
Art. 122, which is the honest picture of a postponement and was previously visible only by
opening nine `<details>`. The count is the rendered comparison's own and no second comparison
is made. The methodology page gained one paragraph in the build section saying what a
character count is and what it is not, and the metrics table is untouched, because that table
is the eval harness's and this number evaluates nothing. `style.css` grew from 18 701 to
19 587 bytes for the figure's own rule and four weight classes; no hex value moved, so the
contrast pairs are unchanged in both schemes and the only colour used here is `--muted`,
already measured on every surface it sits on. Both feeds, `sitemap.xml`,
`search-index.json`, `robots.txt` and the three assets are byte-identical, `og.png` included,
every feed `<id>` with them, and no anchor or relative path already published moved.
`_LARGEST_PAGE` moves by 2310 bytes and stays the MDR event page, eighteen figures at about
128 bytes; `_HEAVIEST` does not move, its page being a timeline of cards; `_TOTAL_BYTES`
moves by 142 719 over 1201 figures. No measured figure moved with it.

**2026-09-03, the search box gets a keyboard and stops taking half the header.** Two files
moved and none was added: `search.js` and `style.css`. Every page is byte-identical, both
feeds, `sitemap.xml`, `search-index.json`, `robots.txt`, `icon.svg` and `og.png` with them,
every feed `<id>` included, because the control is built by the script and no page carries a
byte of it. The script now builds the combobox and listbox of the WAI-ARIA Authoring
Practices: `ArrowDown`, `ArrowUp`, `Home` and `End` move a highlight the input names through
`aria-activedescendant`, `Enter` opens the highlighted row, `Escape` empties the box, and an
off-screen `role="status"` region announces the count, which is what makes `Enter` on nothing
highlighted honest rather than a jump to a row nobody has seen. Each row stays a plain link,
so the pointer path is unchanged. `style.css` grew from 19 587 to 20 584 bytes for the
`.visually-hidden` class, the highlighted row sharing one declaration with the hovered one, and
the two width rules: `#search` is `flex: 0 1 20rem` instead of `flex: 1 1 14rem`, so it
measured 320 px at a 1440 px viewport where the old rule let it grow into whatever the header
had left, and under 40rem it takes its own row rather than the sliver beside the navigation. No
hex value moved, so both contrast tables are unchanged. None of the three pinned sizes moves:
they are computed over pages, and no page did. Measured in Chrome against the golden tree
served on `127.0.0.1` on 2026-09-03: eight tabs reach the input, typing `art` announces
`9 results`, two `ArrowDown` presses highlight the second row with the caret left at the end of
the query, `Enter` opens `acts/32017R0745/ar-113/`, and Lighthouse scores the home page 100 for
accessibility both at rest and with the list open. No measured figure moved with it.

**2026-09-03, the scope is stated, a quiet act is given its facts, and two lines are rewritten
for a reader.** Ten files moved and none was added. `acts/index.html` gained the clause saying
what the roster is made of, "4 acts watched, all of them Regulations", and under the lede the
paragraph saying every act is watched in its English text and no Directive is on the watchlist,
which is printed from `pitch.SCOPE` only while the roster's own kinds make it true; each domain
`<h2>` gained the id the act pages link to, and the row fact for an act with no events reads
"no amendment recorded" rather than "no amendments seen", a statement about the record instead
of about what anyone has looked for. `about/index.html` prints the same constant once, in "What
it is not", and the disclaimer still reaches that page exactly once. The three quiet act pages
say what an empty timeline means in three sentences with no date in them, because the site has
none: when an act was last checked lives in the poller's state file and reaches no committed
artifact. They also gained the act as published on EUR-Lex, under its own label because the
newest consolidation and the act as published are two documents, and their `Legislation`
payload names the same address in `sameAs`, so the page and the payload name one document or
neither does. The two Digital acts gained the neighbours line; the MDR act page did not, being
alone in Health, and an act alone in its domain gets no line rather than a heading over nothing.
The MDR act page, the MDR event page and `amendments/32020R0561/index.html` moved by the facts
line, which now reads "every change carries an explanation that passed its citation check" where
it read two zeros under the gate's own names: the same two fields, said as what they mean, and
the committed Markdown keeps the gate's names unchanged. `index.html` moved by its `<title>`,
which carries the category words once. `style.css` grew from 20 584 to 20 760 bytes for the
`.related` rule; no hex value moved, so both contrast tables are unchanged and the line uses
`--muted`, already measured on every surface it sits on. Both feeds, `sitemap.xml`,
`search-index.json`, `robots.txt`, `search.js`, `icon.svg` and `og.png` are byte-identical,
every feed `<id>` with them, and no anchor or relative path already published moved.
`_LARGEST_PAGE` falls 15 bytes on the facts line and stays the MDR event page; `_HEAVIEST` and
`_TOTAL_BYTES` do not move at all, that tree being built with no watchlist, so it has no
domains, no kinds and no published addresses. No measured figure moved with any of it.

**2026-09-04, the dates the amended text names are printed, per change and per act.** Twelve
files moved and none was added. Each of the MDR event page's nine change blocks gained one
`<p class="dates">` under its applies line, naming the machine-readable dates that change added
to the text and the ones it dropped, in the ISO form every date on the site is printed in; the
nine provision pages each gained the same line on their one step, the newest and only one they
have. The words are the whole of the care taken here: the line says which dates the text names
and says nothing about what any of them governs, because reading a date out of a provision as
the day an obligation begins is the inference the two clocks rule forbids, and the applies line
directly above it is the one line that answers that question at all. The six `DEFERRED` changes
are the useful check: each names exactly one added date and it is the date its applies line
already carried, which is what `DEFERRED` means. The MDR act page gained the section listing
all nineteen mentions, sorted by the date rather than by the event, each row linking the
provision's own page and the change block that moved it, and folded behind a `<details>` because
nineteen is above the twelve rows the section shows open; its index gained the link to it. The
lede over that list is two sentences of disclaimer and one of description, and no word in the
new markup calls a date a deadline, an application date or an obligation. `style.css` grew from
20 760 to 22 056 bytes for the two blocks of rules and the one grid line that keeps the section
in the timeline's column; no hex value moved, both new rules use `--muted`, already measured on
every surface it sits on, so both contrast tables are unchanged. Both feeds, `sitemap.xml`,
`search-index.json`, `robots.txt`, `search.js`, `icon.svg` and `og.png` are byte-identical,
every feed `<id>` with them, and no anchor or relative path already published moved.
`_LARGEST_PAGE` rises 769 bytes on the nine new lines and stays the MDR event page; `_HEAVIEST`
and `_TOTAL_BYTES` do not move at all, no change in that generated tree carrying a date. Nothing
under `diff/` moved, the dates being read off the committed documents exactly as they were
written, and no measured figure moved with any of it.

Regenerated on 2026-09-04, when the stylesheet and the script started carrying a digest of
their own bytes in their names. Every one of the twenty-two pages moved by exactly two lines,
its `<link rel="stylesheet">` and its `<script defer src>`, which is eighteen bytes a page at
any depth; the two files themselves are byte-identical to the ones they replace and are
committed under `style.031c3956.css` and `search.622da217.js`, the old fixed names being gone
from the tree. Nothing else on any page moved: not an `id`, an anchor, a relative path or a
word. Both feeds, `sitemap.xml`, `search-index.json`, `robots.txt`, `icon.svg` and `og.png` are
byte-identical, every feed `<id>` with them, and the icon, the card and the search index keep
fixed names on purpose, the first two because a moved `og:image` breaks the previews already
cached against it. The edge caches an asset for a day and served a stylesheet of 14 424 bytes
that day where the origin held 22 056, so a name that moves with the content is what makes a
page and its assets always come from one build. `_LARGEST_PAGE` rises 18 bytes and stays the
MDR event page; `_HEAVIEST` rises the same 18 and `_TOTAL_BYTES` 10 836, eighteen on each of
that tree's 602 pages. No measured figure moved with it.

**2026-09-04, the corpus re-scored after an amending article's heading stopped being read as a
provision.** Two files moved and none was added: `methodology/index.html`, whose metrics table
and provenance line follow the newest committed report, and that page's `lastmod` in
`sitemap.xml`. Measured figures moved with them, which is rare here and is the reason to read
this entry rather than skim it. The instruction-parse cross-check reads P 0.917 / R 0.985 /
F1 0.950 over 13 transitions where it read P 0.875 / R 0.940 / F1 0.906, and the disputed rate
reads 0.129 over 101 changes where it read 0.163 over 104. **Neither pair is one number
improved.** A prose-only amending article had its own heading read as the provision its
instruction pointed at, so the third signal was claiming the amending act's article numbers
rather than the amended act's; three of the 104 existed only because of that and were never
changes at all. The denominator differs and the right-hand side of the pairing is a different
set of claims, while the question each figure asks is unchanged, and neither reading is adjusted
for the other. The localisation row did not move in any component, which is why `index.html` is
byte-identical: it pairs the structural diff against the metadata and never reads the
instruction parse. The spot-review cell reads `pending` where it named a reviewer and a date,
because the sign-off of 2026-08-13 stopped matching its sample when four subset prompts were
re-recorded on 2026-09-01, and this is the first report published since. The judged rate beside
it is unchanged at 0.800, no sheet was ticked and no verdict was re-scored; twenty triples are
owed a reading before any hand-reviewed rate is published again. Every other page, both feeds,
`search-index.json`, `robots.txt`, `style.031c3956.css`, `search.622da217.js`, `icon.svg` and
`og.png` are byte-identical, every feed `<id>` with them, and no anchor or relative path moved.
None of the three pinned sizes moves: the two at-scale pins are measured over a generated tree of
act, event and provision pages that carries no methodology page at all, and `_LARGEST_PAGE` is
the MDR event page, which did not move.

**2026-09-05, the applies line is labelled, and a date it can name is set apart from the two
non-answers it can name instead.** Twenty-three files moved: twenty-two pages and the
stylesheet, which is committed under a new digest as `style.88e068bb.css`. The line reads
`applies from: <value>` where it read `applies from <value>`, because only one of the three
values that share it is a date: without the colon the label opens a sentence that `unchanged`
and `unknown` cannot finish, so two readings in three were broken English while the third read
fine. The colon is what the committed Markdown and the CLI have always printed, so the three
surfaces now say one thing, and no committed changelog moved, `output/markdown.py` being
untouched. A real date is now wrapped in a `<span class="date">` and nothing else is, which is
the whole of the visual change: the stylesheet lifts that span out of the muted colour and sets
it in tabular figures, and the two stated non-answers keep the muted colour and recede. No hue
is spent on the distinction, `--fg` on `--bg` being the body pair already measured in both
schemes, so both contrast tables are unchanged and no hex value moved. **The line is still on
every change block without exception**, which is the point of styling the difference rather
than hiding it: `ApplicabilityUnknown` is a value that reaches the output, and a block that
simply omitted the line would leave the question to the reader, whose own fill-in is the
inference the two clocks rule forbids. Ten pages moved by their applies lines, the MDR event
page and its nine provision pages; the other twelve moved by their `<link rel="stylesheet">`
alone, and nothing else on any page moved, not an `id`, an anchor, a relative path or a word.
`style.css` grew from 22 056 to 22 486 bytes for the one rule and the comment saying why the
distinction costs no colour. Both feeds, `sitemap.xml`, `search-index.json`, `robots.txt`,
`search.622da217.js`, `icon.svg` and `og.png` are byte-identical, every feed `<id>` with them.
`_LARGEST_PAGE` rises 165 bytes and stays the MDR event page, nine colons and six spans at 26
bytes each; `_HEAVIEST` does not move, its page being a timeline of cards with no change block
on it; `_TOTAL_BYTES` rises 1600, one byte on each of that generated tree's 1600 applies lines
and not a span among them, no change in it carrying a date. The golden tree holds no
`unchanged` line at all, every MDR change having either deferred or been left unknown, so that
third shape is pinned in `test_event_page.py` against the toy corpus instead, which writes no
date markup and so moves no date on any change. No measured figure moved with any of it.

**2026-09-05, later the same day: a touched unit carrying no text on either side is counted as
one.** Five files moved, three pages and both feeds, and every one of them by the same clause.
`substantive` stopped meaning "not date-only" and started meaning "not date-only and carrying
text", and the units the narrowing takes out are counted in a bucket of their own, `textless`,
printed on the count line and in the Atom summary as `with no text`. The MDR postponement
carries none of them, so the three counts on these five files read `3 substantive, 6 date-only,
0 with no text` where they read `3 substantive, 6 date-only`: **not one number on the golden
moved, only the split**. The clause prints unconditionally, zero included, because a line that
changed shape between two events is a line a reader has to read twice; the event that has
nothing but such units says so in a clause instead, and there is no such event in this tree.
No `<id>`, no permalink, no anchor and no relative path moved, so nothing renotifies. Every
other page, `sitemap.xml`, `search-index.json`, `robots.txt`, `style.88e068bb.css`,
`search.622da217.js`, `icon.svg` and `og.png` are byte-identical. `_LARGEST_PAGE` rises 16
bytes, the clause on the MDR event page, and stays that page. The two at-scale pins rise by the
same clause on every count line of a generated tree of 200 events: `_HEAVIEST` by 3200 bytes,
one clause per event card on the act index, and `_TOTAL_BYTES` by 6400, that index and each
event page. No published figure moved with any of it: nothing in `eval_` reads these counts, no
cassette and no faithfulness sign-off is touched, and the flagship AI Act event carries no
textless unit either. What did move is a stored field on every future document, which is why
`schema_version` is now `1.1`; the 446 documents already published say `1.0`, read back with
`textless` at 0 and their own `substantive`, and are corrected where they are stored.

**2026-09-05, later the same day: an amending act's instructions are claimed only in the window
they take effect in.** Two files moved, `methodology/index.html` and `sitemap.xml`, by three
lines and one. The methodology table's cross-check cell reads P 0.917 / R 1.000 / F1 0.957 where
it read P 0.917 / R 0.985 / F1 0.950, its disputed cell reads 0.120 over 100 changes where it
read 0.129 over 101, and its provenance line and the page's `lastmod` follow the newest report,
which is what the newest-report rule in `test_golden.py` makes them do. **Those two cells are
not one measurement improved**: the right-hand side of the pairing is a different set of claims
and the denominator is a different one, and `CHANGELOG.md` carries the reading under its own
date. Localisation did not move in any component, which is why `index.html`, every act page and
every event page are byte-identical, and so are both feeds, `search-index.json`, `robots.txt`,
the stylesheet, the script and both images. No `<id>`, no permalink and no anchor moved, so
nothing renotifies, and no size pin moved: the pages the three at-scale pins measure are built
from the toy corpus, whose events name no amending act at all.

**2026-09-05, later again: the act's own dates are read from its notice as well as its text.**
One file moved, `methodology/index.html`, by one line: the provenance line under the metrics
table follows the newest report, and the report is a re-score at a new revision. **Not one
measured figure on the page moved**, because not one moved in the report either: the disputed
cell, both cross-check cells, localisation, classification and every model-layer cell read
exactly what they read that morning. The new dating tier reaches 123 records across six of the
corpus's amending acts and every one of them falls inside the window that folded its act in, so
no claim is withdrawn and nothing downstream of a claim can move; what changed in the report is
six signal notes, which no page prints. `sitemap.xml` did not move either, its `lastmod` being
the report's date and the re-score carrying the same one. Every other page, both feeds,
`search-index.json`, `robots.txt`, the stylesheet, the script and both images are byte-identical,
no `<id>`, permalink or anchor moved, so nothing renotifies, and no size pin moved.

**2026-09-05, later again: an enumerated deferral is read to every point it names.** One file
moved, `methodology/index.html`, by one line, and it is the same line and the same reason as
the entry above: the provenance line under the metrics table follows the newest report, and the
report is a re-score at a new revision. **Not one measured figure on the page moved**, because
not one moved in the report: the disputed cell, both cross-check cells, localisation,
classification and every model-layer cell read exactly what they read before. Reading a
deferral in full dates 242 more instruction records across the cache, and inside the committed
corpus it reaches one act, `32024R1860`, whose thirteen claimed records now all carry a day and
all fall in the window that folded the act in; what changed in the report is that one act's
signal note, which no page prints. `sitemap.xml` did not move either, its `lastmod` being the
report's date and the re-score carrying the same one. Every other page, both feeds,
`search-index.json`, `robots.txt`, the stylesheet, the script and both images are byte-identical,
no `<id>`, permalink or anchor moved, so nothing renotifies, and no size pin moved.

**2026-09-05, later again: the page publishes rates about the corpus it renders, not only about
the labelled subset.** One file moved, `methodology/index.html`, by fifteen new lines and
two reworded ones: a section above the metrics table, and one sentence on either side of it.
The section counts the committed entries the build was handed, at the change rather than at the
touched unit, so one denominator carries every figure: the share the three sources disagree about,
broken into the three shapes a disagreement takes, the share carrying no text on either side,
and the share carrying an explanation, each with its own n and its own sentence saying what it
does not mean. The golden's corpus is the one event the fixture writes, nine changes, none
disputed and none textless, so the rates here read `0 (0.000)` and `9 (1.000)` and the three
shape rows read `0` over `0 disputed changes`. They print unconditionally, zeroes included, for
the reason the count line does: a table that changed shape between two builds is a table a
reader has to read twice. **Not one measured figure moved.** The metrics table, its provenance
line, every model-layer cell and `sitemap.xml`'s `lastmod` read exactly what they read before,
because nothing in the new section is read out of the report and nothing in the report is read
out of the entries. The two reworded sentences are the lede's "generated from a committed
report", now naming the changelog documents beside the dated report, and the caption's "every
transition in the committed corpus", now "the labelled evaluation corpus", "a pinned set of
transitions and not the corpus counted above": that was the sentence letting a rate over
eighteen scored transitions read as a rate about the corpus on screen. Over the published
corpus as it stood that day, 446 events and 4,948 changes, the same rollup reads 2,558 (0.517)
disputed, of which 1,034 the comparison read and another source did not list, 1,491 named
elsewhere with no difference in the text and 33 called different things by every source that
looked; 1,491 (0.301) carry no text on either side, and 3,389 (0.685) carry an explanation,
which is 3,389 of the 3,457 carrying text at all (0.980). None of those numbers is on the
golden, whose corpus is the fixture's one event. Every other page, both feeds,
`search-index.json`, `robots.txt`, the stylesheet, the script and both images are
byte-identical, no `<id>`, permalink or anchor moved, so nothing renotifies, and no size pin
moved: no page the three at-scale pins measure carries a methodology section.

**2026-09-05, later again: the page says which of three things `disputed` means.** Twenty-two
files moved, every HTML page in the tree, by one line each: the digest in their one stylesheet
link, `style.88e068bb.css` becoming `style.9481cdd6.css`. The sheet itself grew 1958 bytes,
22 486 to 24 444, in two parts. The first is a split with no effect on any page: `timeline` was
cut off `evidence`, which was at the module cap, so the four blocks that dress an act's dates
list, an instrument's rail, the event pager and the amending line now sit before the change
block's rules instead of after them. None of the four shares a property or a selector with
anything the change block declares, so the cascade reads the same either way, and the diff is
the same twenty-five lines deleted in one place and added in another. The second part is new:
two rules that grade the disputed badge by the shape of the disagreement, dashed for a row with
no text and filled and bold for the contradiction about kind, one that sets the source named on
such a row, and five that collapse the gathered rows to a line each and reopen one when a
permalink makes it the fragment target, and two more in the print block: one that opens all of
those rows on paper, where no link can be followed and both indexes already print whole, and
one that takes the filled badge's tint back off, the blanket print rule being a single class
deep and the badge's own selector three. No hue is spent
on any of it: the one custom property the two grading rules name between them is `--mark`, the
surface the plain pill already sits on, and `--warn` on it measures 6.52:1 light and 6.36:1
dark, a pair the contrast test already covers. **Not one page's markup moved**, because not
one event in this tree carries a change the sources disagree about or one with no text on
either side: no lead, no badge class, no clause
after the disputed count and no gathered list appears anywhere in the golden, and the count
lines still read `0 disputed` with nothing after them, which is the branch an event with
nothing disputed takes. No measured figure moved either; nothing here is read out of a report.
Both feeds, `search-index.json`, `sitemap.xml`, `robots.txt`, `search.622da217.js`, `icon.svg`
and `og.png` are byte-identical, no `<id>`, permalink or anchor moved, so nothing renotifies,
and no size pin moved: the digest is eight hex characters before and after, so every page in
this tree and in the generated one weighs exactly what it weighed.

**2026-09-05, later again: the site gains a cross-act list of the dates ahead.** Twenty-three
files moved and one is new. The twenty-two HTML pages of the tree each moved by exactly one
line, the header bar, which gained a sixth destination between `Amendments` and `Methodology`:
`<a href="{root}dates/">Dates ahead</a> `, 33 bytes at the root and three more for each
directory a page sits down. Nothing else on any of them moved, and the largest page in the tree
is 42 bytes heavier for that reason alone. `sitemap.xml` gained one `<url>` with no `<lastmod>`,
the answer `about/` already gives and for the same reason: the new page splits its own list at
the build date, so its content moves with the build rather than with the corpus, and dating it
by the newest event would tell a crawler it last changed when the corpus did. Both feeds,
`search-index.json`, `robots.txt`, `icon.svg`, `og.png`, `style.9481cdd6.css` and
`search.622da217.js` are byte-identical, no `<id>`, permalink or anchor moved, so nothing
renotifies, and no measured figure moved with any of it.

The new file is `dates/index.html`, 5642 bytes, and on this corpus it is almost entirely its
own empty states, which is the point of reading it here. The golden's corpus is the MDR
postponement, one event whose nineteen dates all fall in 2020 and 2021, so every one of them is
behind the build date of 2026-08-06 and none is inside the ninety days before it: the forward
list says so in one line, the applies-from block says that none of the six resolved dates falls
after that day and still prints its caption and its one stated reason, and the folded window of
what has recently passed is absent with its count stated instead. What is on the page is the
coverage panel, which is the part that must survive a thin corpus: 9 changes, 0 of them with no
machine-readable date, 19 mentions all behind, 1 act with a committed event and nothing ahead,
no hole in the record, and the two ends of the range the date markup produced, 2020-02-25 to
2021-05-26, shown as read. Every one of those numbers is counted at build time from the
committed entries; none is typed. The page carries no JSON-LD, which is the rule for a page no
schema.org type describes honestly, and its `<h1>`, its lede and its two headings hold none of
the vocabulary that would make a date something owed, which `test_dates_page.py` enforces word
by word.

**2026-09-05, later again: the feeds page says its ids moved once, and why.** One file moved,
`feeds/index.html`, by one line, and it is the lede. An entry id is the address the event is
published at under the site base, so changing that base reissues every entry in every feed, and
the page whose subject is the durability of those ids is where a reader is owed the date it
happened on. The lede is 183 bytes longer for it, the whole of the file's move. It names no
hostname, `test_architecture.py` refusing the string `emendrix.eu` anywhere under `site_/`, that
being the import path of the EU adapter, and a reader of this page is on the domain the sentence
is about. Nothing else in the tree moved: both feeds, `search-index.json`, `sitemap.xml`,
`robots.txt`, the stylesheet, the script, `icon.svg` and `og.png` are byte-identical, and **no
`<id>`, permalink or anchor in this tree moved at all**, because this build passes
`https://example.invalid/site` and that base did not move. The reissue is a fact about the
deployment's base and not about the golden, which is why a change that renotifies every
subscriber shows up here as one sentence. No size pin moved with it, the largest page in this
tree being an event page, and no measured figure is read out of a report onto this page.

Read again on 2026-09-16, when the site gained a sitemap index and stopped publishing a
`<lastmod>` the build cannot stand behind. Three files moved and no page or feed did.
`sitemap_index.xml` is new and names `sitemap.xml`; `robots.txt` points a crawler at the index
instead of the sitemap, so the address a search engine keeps no longer names the file that may
one day be split. `sitemap.xml` lost the methodology page's `<lastmod>`, because this tree is
built for 2026-08-06 from a report dated 2026-09-05, and a build cannot say a page moved on a
day that is ahead of it. That inversion is a property of the pinned build date rather than of
the rule: on a deployment, where the build date is the day the build ran, a committed report
always precedes it and the date is published as before. No measured figure moved with them.

Read again on 2026-09-18, when the site took its own typefaces and a redrawn palette. No page's
markup moved. Every one of the 23 HTML pages moved by exactly one line, the stylesheet link,
because the sheet's bytes changed and its name is their digest: `style.9481cdd6.css` is gone and
`style.26242efc.css` replaces it, carrying the new tokens in both schemes, the named type scale,
the 76rem shell, the legal-text measure, the `--edge` borders on the search box and the elision
chip, and a forced-colours block. Three files are new at the root, the self-hosted faces the
sheet loads by relative `url()`: `sans-400.424f1d2e.woff2`, `sans-600.e2b79ccd.woff2` and
`serif-400.de886d3d.woff2`, 66,268 bytes between them against a budget of 184,320. `icon.svg`
moved to the new ink, ground and link values, and `og.png` was redrawn in the new light palette
and the site's own sans. No feed, no `search-index.json`, no `sitemap.xml`, no `robots.txt` and
no script moved, no size pin moved because a digest name is the same length as the one it
replaces, and no measured figure moved with any of them.

Read again on 2026-09-18, later the same day, when every page below home began by saying what
it is and where it sits. All 23 HTML pages moved. Every one gained the stylesheet's new name,
`style.981166cb.css` replacing `style.26242efc.css`, which now carries the masthead, caption,
breadcrumb and current-section rules and their print and forced-colours overrides, and every
header bar says `Amending acts` where it said `Amendments`. The 22 pages below home open with a
masthead, `<header class="masthead masthead--{kind}">` holding a breadcrumb, a caption and the
H1, and all but the not-found page mark their section in the header bar with
`aria-current="page"`. The four act pages carry `Act · {domain}` and title themselves by every
version and what changed rather than every amendment; the version page's H1 is `Version in force
24 April 2020` where it was the act's name, its card opening no longer repeats the date as an
H2, and its JSON-LD breadcrumb names that version by the same words where it named the pair of
version codes; each of the nine provision pages joins its stored heading to the coordinate in
the H1 where the heading says more, and counts versions where it counted events. The amending
act's roster is headed and titled `Amending acts` and its JSON-LD rung on the amending act's
page moved with it. The not-found page has a masthead and no breadcrumb. **No `id=`, anchor,
feed or feed id moved**: both feeds, `search-index.json`, `sitemap.xml`, `sitemap_index.xml`,
`robots.txt`, the script, the fonts, `icon.svg` and `og.png` are byte-identical. The largest
page grew by 464 bytes and `_LARGEST_PAGE` moved with it, and no measured figure moved.

Read again on 2026-09-18, later still, when a version's own page stopped opening with the card
its act's timeline prints. All 23 HTML pages moved, every one for the stylesheet's new name,
`style.85cf7e26.css` replacing `style.981166cb.css`, which now carries the tag styles, the
version masthead, the version card on a rail drawn per card, the pager, the outbound-link cue and
the glossary. The version page opens with a masthead: `Made by` linking the amending act's page
on this site, with EUR-Lex after it marked as leaving the site, the official title as a lede, a
status sentence, the first-seen line in words, the tally `9 changes in this version` with its
tags and a link to the glossary, and the two identifiers with `v1` and `v2` named once; a `What
changed` heading follows, the index is labelled as changes in this version, and the closing
sentence only says where the entry is committed. The MDR act page, the one with a history, heads
its timeline `Versions, newest first`, links the glossary once, and prints its version as a card
headed by its name in words as one link, where it was headed by the ISO date and closed with a
link to the evidence; the six-part count line gave way to a tally and tags that print only the
categories present, and "disputed" is no longer printed in any count. The amending act's page
sets each card as an H3 under its act's H2, drops `Made by` the act the page is about, calls
the coordinate list `Changes this amending act made:`, says `Changed 1 watched act in 1
version`, and marks its EUR-Lex link as external. The nine provision pages say `Amended by`
linking the amending act's page with EUR-Lex after it, and their descriptions count versions
where they counted events. The methodology page gives every section heading an `id` and closes
with the glossary, `Words this site uses`, one `id` per term. **No `id=` moved or went**: the act
page's `<article class="event" id="{key}">`, the change anchors and the version page's key all
stand, and the only new ids are the methodology page's. Both feeds, `search-index.json`,
`sitemap.xml`, `sitemap_index.xml`, `robots.txt`, the script, the fonts, `icon.svg` and `og.png`
are byte-identical. The largest page grew by 332 bytes and `_LARGEST_PAGE` moved with it, and no
measured figure moved.

Read again on 2026-09-18, later again, when the word "disputed" left every page and one change
started reading as the law's words and the machine's in two registers. All 23 HTML pages moved,
every one for the stylesheet's new name, `style.58a4dd0c.css` replacing `style.85cf7e26.css`,
which now carries the change block in a module of its own, the register label, the named sides
of a diff, the definition link beside a tag and the kind tags in place of the pills. The version
page's nine blocks lead their headings with the coordinate and the title, then the kind as a
sentence-case tag, `Deferred` or `Modified`, with a comma read aloud before it; the characters
moved out of the heading to a facts line reading `Applies from:`; the sentences sit under
`Explanation, written by a model and checked against the cited text`; each citation is marked as
leaving the site and followed by the line saying what `v1` and `v2` are; the evidence's summary
reads `Text from EUR-Lex, before and after`, and its strip names `Previous version` and `this
version, in force 24 April 2020` with each code beside it. The index names each provision's
title after its coordinate, except Annex IX, whose title says only `ANNEX IX`. The nine provision
pages head each step with the version's name in words linking that version's page, then the
kind as a tag, and state the change in the same words. The methodology page's corpus rows say
`Changes where sources differ` and name the three shapes by their tags, the loop note and the
glossary drop the stored word, and the glossary says the applies line's two non-answers in the
site's words. Both feeds moved in their summaries alone, `0 where sources differ` where they
said `0 disputed`; **every feed `<id>` is unchanged**. The about page says anything the three
sources differ on is shown as such. **No `id=` moved or went** on any page, checked file by file
against the tree before it. `search-index.json`, `sitemap.xml`, `sitemap_index.xml`,
`robots.txt`, the script, the fonts, `icon.svg` and `og.png` are byte-identical. The largest
page grew by 5292 bytes and `_LARGEST_PAGE` moved with it. **No measured figure moved**: the
methodology page reads its numbers from the same report as before, and only the words around
them changed.

Read again on 2026-09-18, later again, when every list started naming its items the way the
pages they lead to do. All 23 HTML pages moved for the stylesheet's new name,
`style.f2708177.css` replacing `style.58a4dd0c.css`, and the script's, `search.e4a10d8f.js`
replacing `search.622da217.js`: search now shows `No results` in its panel as well as in the
live region, and names each result's kind as a word. Five pages moved in their markup. The home
page says `Latest versions`; its one card is led by a caption linking the Medical Devices
Regulation's page and headed `Version in force 24 April 2020` linking the version's page, with
`Made by Regulation (EU) 2020/561`, the tally and tags every version card prints, one glossary
link above the list, and the version pair as two identifiers; the measured claim follows the
list as `<aside class="stat">`, its sentence, number and caveat unchanged, linking
`methodology/#measured`. The acts roster opens with a jump list of its three sectors, each link
the id its heading already carried, and each row's dated words sit in a line of their own,
`Newest amendment in force 24 April 2020 by Regulation (EU) 2020/561`, or `No amendment
recorded`. The act page's index gives each touched article its title, except Annex IX, whose
title says only `ANNEX IX`, and lists `Versions` by date and amending act where it listed
`Amendments` by version pair. The amending-acts roster says `1 amending act` and gives its row
the official title, cut visibly, and `Changed` with a link to the act. The feeds page lists the
act feeds under the roster's sector headings, says in one sentence what Atom is, and moves the
note about the 2026-09-05 reissue below the list, in the same words. **No `id=` moved or went**
on any page, checked file by file against the tree before it. Both feeds, `search-index.json`,
`sitemap.xml`, `sitemap_index.xml`, `robots.txt`, the fonts, `icon.svg` and `og.png` are
byte-identical, and every version and provision page moved in its two asset names alone.
`_LARGEST_PAGE` did not move, and no measured figure moved.

Read again on 2026-09-18, later still, when Dates ahead began gathering its list by sector. All
23 HTML pages moved for the stylesheet's new name, `style.b628d73d.css` replacing
`style.f2708177.css`, which adds the sector and year headings of that list and a gap between a
caveat list and the paragraph after it, and nothing else.
One page moved in its markup, `dates/index.html`, and only in order: the sentence naming the
build date left the top of the page and now opens `What this is a view of`, the one line of
reasons no applies-from date could be read (`3 · the text changed beyond its dates, …`) left
the applies-from block and sits in the panel after the sentence counting those changes, and the
panel's range sentence gained `id="date-range"`, which a far year's heading links. No row's
words and no count changed, and every sentence that moved kept its words. The fixture names no
date after its build date, so its list is still the one `No date the committed texts name falls
after 2026-08-06.` line and shows neither the sector jump list nor a sector heading; the
grouping is asserted over the toy corpus in `test_dates_page.py`. **No `id=` moved or went.**
Both feeds, `search-index.json`, `sitemap.xml`, `sitemap_index.xml`, `robots.txt`, the script,
the fonts, `icon.svg` and `og.png` are byte-identical. `_LARGEST_PAGE` did not move, and no
measured figure moved.

Read again on 2026-09-18, later still, when long pages learned to keep their place and small
screens their order. All 23 HTML pages moved for the stylesheet's new name, `style.881d1c06.css`
replacing `style.b628d73d.css`, which adds the pinned context bar, the `↑ Index` links, the
version index's grid of marked coordinates below 60rem, the act grid's named areas, a two-row
phone header and the print and forced-colours rules for the bar. Two pages moved in their
markup. The MDR version page, whose nine changes pass the index threshold, gains the context
bar under its masthead, `id="changes-index"` on its index and `↑ Index` closing each of the nine
change blocks. The MDR act page dates its newest amendment as `in force <time
datetime="2020-04-24">24 April 2020</time>` where it printed the ISO date bare, and its timeline
now precedes its index in the markup, the same lines in another order. **No `id=` moved or
went**, and every fragment the new links name resolves on its own page. Both feeds,
`search-index.json`, `sitemap.xml`, `sitemap_index.xml`, `robots.txt`, the script, the fonts,
`icon.svg` and `og.png` are byte-identical, and every other page moved in its stylesheet name
alone. `_LARGEST_PAGE` moves by 794 bytes, all of it on the MDR version page, and no measured
figure moved.

Read again on 2026-09-18, later still, after the whole site was checked in a browser against
production-shaped content. All 23 HTML pages moved, each for two reasons: the stylesheet's new
name, `style.b6443cfb.css` replacing `style.881d1c06.css`, and the disclaimer's EUR-Lex link,
which now carries the outbound cue every citation already had (`class="ext"`, the drawn arrow
and ` (external, EUR-Lex)` for a screen reader) and reads `on EUR-Lex` as its words. The sheet
gives its four drawn glyphs, the context bar's up arrow, the outbound arrow, the trail's
separator and a phone trail's left arrow, empty alternative text so they are not read out,
spaces a home card's act link from its version link to a 24px target, lets a phone's header row
end at full contrast with room for a focus ring, and draws only the current section's underline
under forced colours. Fifteen pages moved in their markup besides. The four act pages and the
nine MDR provision pages route their own `on EUR-Lex` link through the same cue, where it was a
plain anchor. The acts roster's lede counts versions, `Versions recorded: 1 naming an amending
act, 0 naming none.`, where it counted amendment events, and the amending-acts roster's says `1
amending act named by a recorded version, between them 1 version of the watched acts. Newest
first, by the newest version each one made.` **No `id=` moved or went.** Both feeds,
`search-index.json`, `sitemap.xml`, `sitemap_index.xml`, `robots.txt`, the script, the fonts,
`icon.svg` and `og.png` are byte-identical. `_LARGEST_PAGE` moves by 69 bytes, the footer's, and
no measured figure moved.

Read again on 2026-09-19, when a provision's title came to be decided in one place and an annex
whose stored heading is only its coordinate started taking its subject from its own text. All 23
HTML pages moved in the stylesheet's name, `style.aa8f9db5.css` replacing `style.b6443cfb.css`:
the sheet gained `.ttl--caps`, which sets a title printed in capitals in small capitals and lets
that one synthesis through the base rules' `font-synthesis: none`. Eleven pages moved in their
markup besides. MDR Annex IX, stored as `ANNEX IX`, is now titled `CONFORMITY ASSESSMENT BASED
ON A QUALITY MANAGEMENT SYSTEM AND ON ASSESSMENT OF TECHNICAL DOCUMENTATION`, the second line of
its text, in each of the four places its coordinate is printed with a title: the change heading
and the index on the MDR version page, the H1 of its provision page and the MDR act page's
`Touched provisions`, each in `<span class="ttl ttl--caps">`. The eight other MDR provision
pages set their stored title in the H1 inside `<span class="ttl">`, where it was bare text, with
its words unchanged. **No `id=` moved or went.** Both feeds, `search-index.json`, `sitemap.xml`,
`sitemap_index.xml`, `robots.txt`, the script, the fonts, `icon.svg` and `og.png` are
byte-identical, every `<title>` and description is unchanged, and no measured figure moved.
`_LARGEST_PAGE` moves by 278 bytes, the subject printed twice on the MDR version page.

Read again on 2026-09-19, later the same day, when a version with one to five changes started
opening its masthead with a line naming them, `<nav class="changes-line">`. All 23 HTML pages
moved in the stylesheet's name and in nothing else, `style.13f57002.css` replacing
`style.aa8f9db5.css`: the sheet gained the `.changes-line` rules. The golden's one version page,
the MDR postponement, has nine changes and so opens with the in-page index, and the line stays
silent there, which is the case the golden can show; the line itself is asserted on toy pages in
`test_version_changes.py` and on the two hundred event pages of the act-at-scale tree. **No
`id=` moved or went.** Both feeds, `search-index.json`, `sitemap.xml`, `sitemap_index.xml`,
`robots.txt`, the script, the fonts, `icon.svg` and `og.png` are byte-identical, every `<title>`
and description is unchanged, `_LARGEST_PAGE` does not move, and no measured figure moved.

Read again on 2026-09-19, later again, when "event" left every page and the arrows left every
link's words. All 23 HTML pages moved in the stylesheet's name, `style.4bd174c6.css` replacing
`style.13f57002.css`: the sheet gained `.go`, `.back`, `.up` and `.up-after`, each drawing its
arrow and a no-break space with empty alternative text, declared twice as `.ext` is. Twenty-two
pages moved in their markup besides; only `acts/index.html` did not. Every sentence and
description that called a recorded transition an event now calls it a version: the three quiet
act pages, the 404 page, the about page, the feeds page's lede and list, the dates page, the MDR
act page's dates lede, the methodology page's corpus count and the four act pages' descriptions,
and the amending-acts roster's description names amending acts where it named instruments. `What
these mean`, `What the tags on these versions mean`, `or browse all acts`, the home page's
`Measured, not asserted`, the MDR version page's nine `Index` links and its `Back to top` carry
a class where they carried a glyph, and every `§` permalink, nine on the version page and one on
each of the nine MDR provision pages, gained a `title` equal to its `aria-label`. **No `id=`
moved or went.** Both feeds, `search-index.json`, `sitemap.xml`, `sitemap_index.xml`,
`robots.txt`, the script, the fonts, `icon.svg` and `og.png` are byte-identical, and so is every
`<title>`; the feeds' summaries still say event, which is the feeds' own word. `_LARGEST_PAGE`
moves by 335 bytes and no measured figure moved.

Read again on 2026-09-19, later still, when a roster row's official title started keeping its
subject and the methodology tables started stacking on a phone. All 23 HTML pages moved in the
stylesheet's name, `style.84c56560.css` replacing `style.4bd174c6.css`: the sheet gained one
`@media (max-width: 40rem)` block that sets each table row out as a block, with every cell under
its column's words from `data-label`. Three pages moved in their markup besides.
`amendments/index.html` subtitles Regulation (EU) 2020/561 `[…] as regards the dates of
application of certain of its provisions (Text with EEA relevance)` where the cut from the start
stopped at `amending Regulation (EU) […]`; `acts/index.html` subtitles the MDR `[…] on medical
devices, amending Directive 2001/83/EC, Regulation (EC) No 178/2002 and Regulation (EC) No
1223/2009 […]` where its first 87 characters repeated the act's number and date; and both
tables of
`methodology/index.html` carry explicit table roles and a `data-label` on every cell, their
words unchanged. **No `id=` moved or went.** Both feeds, `search-index.json`, `sitemap.xml`,
`sitemap_index.xml`, `robots.txt`, the script, the fonts, `icon.svg` and `og.png` are
byte-identical, every `<title>` and description is unchanged, `_LARGEST_PAGE` does not move,
and no measured figure moved.

Read again on 2026-09-19, last, when the amending-acts roster gained a jump list of its years and
folded every year but the two newest. All 23 HTML pages moved in the stylesheet's name,
`style.c1aeab9d.css` replacing `style.84c56560.css`: the sheet gained the `details.year` rules,
which keep a year's summary looking like the heading it holds, hide the browser's marker and draw
a `\25B8` mark with empty alternative text, turned when open. One page moved in its markup
besides: `amendments/index.html` carries a `Years` jump list with one link, `#y2020`, and its one
year is a `<details id="y2020" open>` whose summary is `<h2>2020 <span class="count">1 amending
act</span></h2>`, the row under it unchanged. `y2020` is a new id and an address from now on;
**no `id=` moved or went.** Both feeds, `search-index.json`, `sitemap.xml`, `sitemap_index.xml`,
`robots.txt`, the script, the fonts, `icon.svg` and `og.png` are byte-identical, every `<title>`
and description is unchanged, `_LARGEST_PAGE` does not move, and no measured figure moved.

Read again on 2026-09-19, after that, when a provision's row in the search index started carrying
the title its page prints and the script started matching and showing it. All 23 HTML pages
moved in two names and nothing else: `search.d80bbdfb.js` replacing `search.e4a10d8f.js`, and
`style.4c53fc3a.css` replacing `style.c1aeab9d.css`, whose result row became a two-column grid
with the title on a muted line of its own, cut to one line with an ellipsis. `search-index.json`
grew from 1911 to 2332 bytes: each of its nine provision rows gained a `title`, eight articles'
stored headings, such as `Subject matter and scope` for Art. 1, and Annex IX's `CONFORMITY
ASSESSMENT BASED ON A QUALITY MANAGEMENT SYSTEM AND ON ASSESSMENT OF TECHNICAL DOCUMENTATION`.
With the titles taken out it is byte-identical to the file before, so no act, alias, identifier
or amending-act row moved. **No `id=` moved or went.** Both feeds, `sitemap.xml`,
`sitemap_index.xml`, `robots.txt`, the fonts, `icon.svg` and `og.png` are byte-identical, every
`<title>` and description is unchanged, `_LARGEST_PAGE` does not move, and no measured figure
moved.

Read again on 2026-09-19, after that, when the not-found page started writing its references
from the site URL's path and the phone header row started fading at its start once scrolled.
All 23 HTML pages moved in the stylesheet's name, `style.9e4c1091.css` replacing
`style.4c53fc3a.css`: the sheet gained a registered `--fade-start` length, a start stop in the
phone nav row's mask, and a scroll-timeline animation behind `@supports`, 800 bytes in all. One
page moved in its markup besides: `404.html`, built with the site URL
`https://example.invalid/site`, now writes every root-bound reference from `/site/`, the icon,
the stylesheet, the script, the feed `rel="alternate"`, the wordmark, the six header links,
`data-root`, the three body links and the footer's about link, so it grew from 3063 to 3157
bytes. Its canonical address is unchanged. No other page gained a reference starting `/`.
**No `id=` moved or went.** Both feeds, `search-index.json`, `sitemap.xml`, `sitemap_index.xml`,
`robots.txt`, the script, the fonts, `icon.svg` and `og.png` are byte-identical, every `<title>`
and description is unchanged, `_LARGEST_PAGE` does not move, and no measured figure moved.

Read again on 2026-09-19, after that, when the parser started storing the title of the one group
wrapping an annex's whole content as the annex's heading. Three pages moved. Two moved in one
explanation, the MDR event page and `acts/32017R0745/an-ix/`, and the methodology page moved
because a measured figure did. Annex IX's heading is now stored as `CONFORMITY
ASSESSMENT BASED ON A QUALITY MANAGEMENT SYSTEM AND ON ASSESSMENT OF TECHNICAL DOCUMENTATION`
rather than `ANNEX IX`, and that line is in the explain prompt, so its one change was asked again.
The new recording says the same deadline moved, in three more bytes of prose, and cites the new
version alone where the old one cited both, which is the whole of the 186 bytes the event page
lost. The printed title did not move: the site already read the same words from the stored
text's second line, and now finds them in the heading instead. **No `id=` moved or went.** Both
feeds, `search-index.json`, the sitemaps, `robots.txt`, the script, the stylesheet, the fonts,
`icon.svg` and `og.png` are byte-identical, and every `<title>` and description is unchanged.
`_LARGEST_PAGE` moves by those 186 bytes, with its own paragraph. The methodology page now reads
the report of 2026-09-19 at revision `20d3761`, where judged faithfulness is 0.750 over the new
recording in place of 0.800 over the one it replaced: the judge fails the re-recorded MDR Annex I
explanation. That is one entry at n = 20 and a verdict on new prose, not a decline. The page's
size did not change, since `0.750` and `0.800` are the same width and so are the two dates and
revisions.

Read again on 2026-10-08, when the signal rules changed and the newest report moved with them.
Two files moved, and only because a measured figure did: the home page's localisation stat and
the methodology page's lede, table and provenance line, which read the report of 2026-10-08 at
revision `dfe620a` in place of the one of 2026-09-19 at `20d3761`. Localisation reads
P 0.976 / R 1.000 / F1 0.988 where it read P 0.952 / R 0.975 / F1 0.963, over the same 17
transitions, because the metadata's legacy `AN 4` and `AN 5` are read as the `AN IV` and `AN V`
the markup names; the instruction pairing reads 1.000 over 7 transitions where it read F1 0.957
over 13, because a parse that claims nothing in a window is unavailable there; the disputed rate
reads 0.020 over 98 changes where it read 0.120 over 100; classification is over 81 units where
it was 79. None of those is the pipeline getting better: the keys, the rows and the denominators
differ, and both reports stay in the tree. The home page kept its size, and the methodology page
lost two bytes, `100` and `13` becoming `98` and `7`. No changelog in the golden build carries a
disputed change, so no act or event page moved. **No `id=` moved or went.** Both feeds,
`search-index.json`, the sitemaps, `robots.txt`, the script, the stylesheet, the fonts,
`icon.svg` and `og.png` are byte-identical, every `<title>` and description is unchanged, and
`_LARGEST_PAGE` does not move.

Read again on 2026-10-08, later that day, when the site began writing the half of the JSON API
that is not the record. Seven files are new: `api/index.html`, the page about the API, which
closes with the example CI workflow at `#watch-in-ci` pointed at the golden's own site URL;
`api/v1/catalogue.json`, the four watched acts sorted by key, three of them quiet, with the MDR's
nine provision pages and its one event page; and the five schemas under `api/v1/schema/`, the
bytes of `docs/schema/`. Two files moved: `sitemap.xml` gained one `<url>` for `api/`, with no
`<lastmod>` because the page moves with the build, and the feeds page gained one 108-byte line
after its lede linking `api/`. Nothing of the record is written under `api/v1/`. **No `id=` moved
or went.** Both feeds, `search-index.json`, `sitemap_index.xml`, `robots.txt`, the script, the
stylesheet, the fonts, `icon.svg`, `og.png` and every other page are byte-identical, every
`<title>` and description is unchanged, and `_LARGEST_PAGE` does not move.

Read again on 2026-10-08, later again, when a reader could follow one provision. Ten files are
new: one Atom feed per touched provision under `feeds/acts/32017R0745/`, nine in all, 1196 to
1315 bytes each and 11 126 together, each entry's `<id>` the change's own block on the version
page, `acts/32017R0745/02017R0745-20200424/#<anchor>`, which no act-feed id can equal; and
`feeds/acts/32017R0745/provisions.opml`, 2867 bytes, listing the nine in the order the act page
indexes them, the disclaimer as its comment and its first outline. The three quiet acts get
neither. Ten files moved: each of the nine provision pages gained its own feed as the first
`rel="alternate"` in the head and one line under the header linking that feed and
`api/#watch-in-ci`, 317 to 321 bytes a page; the feeds page gained one sentence in its lede and
one line under the MDR linking its OPML file with `9 provision feeds`, 356 bytes. **No `id=`
moved or went.** All five existing feeds, `search-index.json`, the sitemaps, `robots.txt`, the
script, the stylesheet, the fonts, `icon.svg`, `og.png`, everything under `api/` and every other
page are byte-identical, every `<title>` and description is unchanged, and `_LARGEST_PAGE` does
not move. `_TOTAL_BYTES` in `test_act_page_at_scale.py` does not move either: that tree is built
without a site URL, so its provision pages carry neither the feed nor the line.

Read again on 2026-10-08, later still, when the page about the API began naming its MCP server.
One file moved: `api/index.html` gained a section between the `curl` examples and the CI
workflow, 1508 bytes, headed `id="mcp"`, which names the seven tools and four resources, says
what the server will not do, and gives the install line for Claude Code and a client's JSON
configuration, both at `https://example.invalid/site/mcp`, the golden's own site URL with `/mcp`
after it. **No `id=` moved or went**; the one new id is `mcp`. Every feed, `search-index.json`,
the sitemaps, `robots.txt`, the script, the stylesheet, the fonts, `icon.svg`, `og.png`, the
catalogue and schemas under `api/v1/` and every other page are byte-identical, the page's
`<title>` and description are unchanged, and `_LARGEST_PAGE` does not move.

Read again on 2026-10-08, later still, when every page began pointing at the API. All 24 pages
moved, and the stylesheet with them. Every page gained the header bar's seventh link, `API`,
last after `Feeds`, which carries `aria-current="page"` on `api/index.html` alone, and one
sentence in the footer's paragraph before `About this site`, `The record is also served as JSON
and to model clients over MCP`, its link to `api/`; on `404.html` both are rooted at `/site/`
like the rest of that page. Three pages gained a block: `index.html` a section headed `Take the
record with you` between the stat strip and the end of the page, `about/index.html` a section
headed `Use the record in your own tools` after `The code and the data`, with one sentence of
its own, and `api/index.html` a section headed `Three ways in` between the lede and `#layout`,
whose three links are fragments on that page; each section is the same three doors, the JSON
API, the MCP server and watching a provision from CI, linking `api/`, `api/#mcp` and
`api/#watch-in-ci`. `404.html` gained a fourth item, `The JSON API`. Home grew 613 bytes, About
713, the API page 623, the not-found page 200, and every other page 113 to 125 by the header and
the footer alone. The stylesheet gained the `.doors` rules, so its fingerprinted name moved from
`style.9e4c1091.css` to `style.c8f27896.css` in every page's head, at the same length. **No
existing `id=` moved or went**; the one new id is `take-away`, once on each of the three pages
carrying a block. Every feed, `search-index.json`, the sitemaps, `robots.txt`, the script, the
fonts, `icon.svg`, `og.png`, the catalogue and the schemas under `api/v1/` are byte-identical,
every `<title>` and description is unchanged, and `_LARGEST_PAGE` moved by the 125 bytes of
chrome its docstring states.

Read again on 2026-10-08, last of the day, when the site began telling a model how to use the
record. One file is new, `llms.txt` at the root, 3031 bytes of ASCII: `# emendrix`, the pitch as
a blockquote, the disclaimer, then four sections, `The JSON API`, `The MCP server`, `Watch from
CI` and `Optional`, every link absolute under `https://example.invalid/site/`, and the install
line at `https://example.invalid/site/mcp`, the line `api/index.html` prints. Nothing else moved:
every page, every feed, `search-index.json`, the sitemaps, `robots.txt`, the script, the
stylesheet, the fonts, `icon.svg`, `og.png`, the catalogue and the schemas under `api/v1/` are
byte-identical, **no `id=` moved or went**, and `_LARGEST_PAGE` does not move.

Read again on 2026-10-09, when the golden began to be built with `--accounts`, the flag that
says an account service answers under `/account/` on the same host. All 24 pages moved, the
stylesheet with them, and one file is new. Every page gained `Sign in` as the header bar's last
link, to `account/` under its own climb, 31 to 40 bytes by depth, and on `404.html` rooted at
`/site/` like the rest of that page. The four act pages gained `Watch this act` between the Atom
feed and EUR-Lex, linking `account/watch?act=<key>`, 104 bytes with the header; the nine
provision pages gained `Watch this provision` at the end of the line that follows the provision,
linking `account/watch?act=32017R0745&loc=<canonical, percent-encoded>`, 131 to 133 bytes with
the header; About gained one sentence after `Nothing about a reader is stored anywhere.` naming
the account service, its one cookie and `/account/privacy`, 277 bytes with the header. The
stylesheet gained the form rules, 2526 bytes, and its fingerprinted name moved from
`style.c8f27896.css` to `style.6e57efe3.css` in every page's head, at the same length. The new
file is `account-shell.html` at the root, 1670 bytes: the shell with every reference rooted at
`/site/`, `noindex`, no canonical and no preview, `<!--emendrix:title-->` as its title, an empty
description, `<!--emendrix:content-->` as the whole of `main` and `<!--emendrix:footer-note-->`
in the footer where every page says it sets no cookies. The catalogue is `1.1`: a root
`checked_through` of `null` and an empty `waiting` on each of the four acts, because the golden
build is handed no poller record, and `api/v1/schema/catalogue.schema.json` follows. A build
without the flag differs from this tree by exactly the links, the sentence and the shell, which
`test_accounts.py` holds. No CHANGELOG bullet was written with it, since no deployment sets the
flag yet. **No `id=` moved or went**, every `<title>` and description is unchanged, and
`_LARGEST_PAGE` moved by the 40 bytes of `Sign in` its docstring states. Every feed,
`search-index.json`, the sitemaps, `robots.txt`, `llms.txt`, the script, the fonts, `icon.svg`,
`og.png` and every other schema are byte-identical.

Read again on 2026-10-09, later the same day, when the header's account link took a slot of its
own. All 24 pages moved, the stylesheet with them, and the account shell. On every page the link
left the end of the `<nav>` for the end of the header bar, after `<div id="search">`, and reads
`Account` with `class="account"`, so every page is 15 bytes heavier, the 55 bytes of the new link
at the deepest pages against the 40 of the old one with the space before it, and the same 15 at
every other depth and on `404.html`, where it is rooted at `/site/`. `account-shell.html` holds
`<!--emendrix:account-->` in that slot instead of any link and is 14 bytes lighter, 1656 bytes;
its four markers are, in file order, the title, the account, the content and the footer note. The
stylesheet gained the account pages' rules, the header link and its signed-in form, tabs, panels,
banners, the list switcher, settings sections, choice cards, option and row lines, the danger
zone, the first steps and the state words, with their forced-colour and print lines: it grew from
59 095 to 72 574 bytes, and its fingerprinted name moved from `style.6e57efe3.css` to
`style.5cc19b83.css` in every page's head, at the same length. **No `id=` moved or went**, since
the link carries none, every `<title>` and description is unchanged, and `_LARGEST_PAGE` moved by
the 15 bytes its docstring states. Every feed, `search-index.json`, the sitemaps, `robots.txt`,
`llms.txt`, the script, the fonts, `icon.svg`, `og.png`, the catalogue and the schemas under
`api/` are byte-identical.

Read again on 2026-10-16, when the change payload moved to schema `1.3` and every change gained
`table_entries`, the keyed diff of a profiled table's rows, `null` where no table was read. Only
the site's served copies of the two schemas that describe a change moved:
`api/v1/schema/change.schema.json` grew from 15 055 to 27 035 bytes and
`api/v1/schema/entry.schema.json` from 39 721 to 51 716, each byte-identical to its source under
`docs/schema/`. No toy act holds a profiled table, so no page, payload copy or figure moved.
**No `id=` moved or went**, every `<title>` and description is unchanged, and `_LARGEST_PAGE`
did not move. Every page, feed, `search-index.json`, the sitemaps, `robots.txt`, `llms.txt`, the
stylesheet, the script, the fonts, `icon.svg`, `og.png`, the catalogue and every other schema are
byte-identical.

Read again on 2026-10-16, later the same day, when a change block began showing the entries of a
profiled table its change moved, as a table under the table's own header rows, after the
block's sentences and before its text. The golden's one transition, the MDR's, reads no
profiled table, so no page gained a table and nothing in any page's body moved. The stylesheet
gained the entry table's rules, their print line and their forced-colour lines: it grew from
72 574 to 75 340 bytes, and its fingerprinted name moved from `style.5cc19b83.css` to
`style.01dbaca0.css` in the head of all 24 pages and of `account-shell.html`, at the same
length. **No `id=` moved or went**, every
`<title>` and description is unchanged, and `_LARGEST_PAGE` did not move. Every feed,
`search-index.json`, the sitemaps, `robots.txt`, `llms.txt`, the script, the fonts, `icon.svg`,
`og.png`, the catalogue and the schemas under `api/v1/` are byte-identical.

Read again on 2026-10-17, when every CAS and EC number an entry of a profiled table prints gained
a page under `substances/`, with a second search file, a second sitemap and two API files. The
golden's acts hold no register and no change reads a profiled table, so it shows the empty case
and no number page. New files: `substances/index.html` (3 724 bytes), which says no act in this
build has a register; `substance-index.json`, `{"entries":[]}`; `sitemap-substances.xml`, an
empty `<urlset>` of 110 bytes; `api/v1/substances.json`, the disclaimer, the provenance and no
row (321 bytes); and `api/v1/schema/substance.schema.json` (12 167 bytes), byte-identical to its
source under `docs/schema/`. `sitemap_index.xml` names the second sitemap after the first, with no
`<lastmod>`, and `sitemap.xml` lists `substances/`, undated. The script gained the second file's
fetch, the check-digit reading of a number typed without hyphens and the `Substance` kind: it
grew from 8 370 to 12 799 bytes and its fingerprinted name moved from `search.d80bbdfb.js` to
`search.9ab649e2.js` in the head of all 24 pages and of `account-shell.html`, at the same length.
Home gained the lookup door after the stat strip, `404.html` the sentence that a missing
substance page is not a statement about the law, `/api/` two layout rows, the line under
"Three ways in" and `substance` among its schemas, and `llms.txt` the `Substances` line under
the JSON API. No act page gained a door, because no act has a register, and only
`substances/index.html` asks the script for the substance index. **No `id=` moved or
went**, every `<title>` and description is unchanged, and `_LARGEST_PAGE` did not move. Every
feed, `search-index.json`, `robots.txt`, the stylesheet, the fonts, `icon.svg`, `og.png`, the
catalogue and every other schema are byte-identical.

Read again on 2026-10-17, later the same day, when the MCP server gained an eighth tool,
`find_substance`, which says where a CAS or EC number appears. The MCP section of `/api/` and of
`llms.txt` now reads "Its eight tools are" and ends its list "`list_disputed` and
`find_substance`": `api/index.html` grew from 15 735 to 15 764 bytes and `llms.txt` from 3 263
to 3 281. **No `id=` moved or went**, every `<title>` and description is unchanged, and
`_LARGEST_PAGE` did not move. Every other page, every feed, both search files, the sitemaps,
`robots.txt`, the stylesheet, the script, the fonts, `icon.svg`, `og.png`, the catalogue, the
substance list and every schema are byte-identical.

Read again on 2026-10-19, when the site began to read the committed twin maps and the golden
began to be built over a copy of the repository holding the MDR/IVDR map, computed from the
pinned 20250110 consolidations of both, with the IVDR on `watchlist.example.toml` beside the
MDR. Of the MDR event's nine changes one has a unit with a twin, Article 113, and its block
gained one line after its facts: `Twin in IVDR: Art. 106(1), textually similar (0.958), paired
on both acts' texts of 10 January 2025. The record holds no IVDR version made by the same
amending act.`, the coordinate linking EUR-Lex because the IVDR has no provision page. The event
page grew from 49 636 to 50 024 bytes, which moved `_LARGEST_PAGE` by the same 388, and
`acts/32017R0745/ar-113/` from 8 509 to 8 824 with the header line naming IVDR Article 106 at
0.946. New files: `acts/32017R0746/index.html` (5 566 bytes), the IVDR's page with no amendment
recorded, and `feeds/32017R0746.xml` (414 bytes). The IVDR joined the roster wherever the roster
is listed: `acts/index.html` from 4 932 to 5 141 (5 acts, Health 2, one more row),
`feeds/index.html` from 4 358 to 4 448, `api/v1/catalogue.json` from 2 912 to 3 330,
`search-index.json` from 2 332 to 2 549 and `sitemap.xml` from 2 270 to 2 340; the MDR's act
page gained `Also watched in Health: IVDR` (13 250 to 13 339). Home's lede, description and
JSON-LD now say 5 watched acts, at the same 5 360 bytes; it is the one existing page whose
description moved, and no `<title>` did. **No `id=` moved or went.** Every other page, every
other feed, the provision feeds, `llms.txt`, `robots.txt`, both other sitemaps, the substance
files, the stylesheet, the script, the fonts, `icon.svg`, `og.png` and every schema are
byte-identical.

Read again on 2026-10-19, later the same day, when each textual twin of the MDR and the IVDR
gained a page showing only where the two texts differ. New files: `twins/index.html` (3 764
bytes), the one pair listed; `twins/eu-32017R0745--eu-32017R0746/index.html` (17 430), its 85
pairs in the MDR's document order, Article 12 marked identical and unlinked, then the 56 MDR and
44 IVDR provisions with no twin; 84 twin pages under it, one per non-identical pair, 6 959 to
20 542 bytes and 764 223 together, of which 32 say the two differ too widely to excerpt and 52
show at most 12 passages side by side; `sitemap-twins.xml` (10 829), 86 locations all dated
2025-01-10, the paired versions' date; and `api/v1/twins/eu-32017R0745--eu-32017R0746.json`
(219 416), the committed map's bytes. The map itself moved with the rule that withholds a pair:
only the passages a page would show now count towards the 30% share, so 32 of the 84 are
withheld where every passage counted withheld 42. Pages that moved: the MDR event page from
50 024 to 50 122 and `acts/32017R0745/ar-113/` from 8 824 to 8 922, each by the sentence
linking the pair's page after the twin line, which moved `_LARGEST_PAGE` by the same 98; the MDR
act page from 13 339 to 13 438 and the IVDR's from 5 566 to 5 687, each by one line linking the
pair index; and `sitemap_index.xml` from 309 to 418, naming the third sitemap. **No `id=` moved
or went**, and no `<title>` or description of an existing page did. Every other page, every
feed, both search files, `sitemap.xml`, `sitemap-substances.xml`, `llms.txt`, `robots.txt`, the
catalogue, the substance files, the stylesheet, the script, the fonts, `icon.svg`, `og.png` and
every schema are byte-identical.

Read again on 2026-10-19, later again, when a pair whose texts differ in numbering alone began to
be treated as an identical pair is: the map marks it `numbering_only`, and the site writes no
page for it. 19 of the 84 non-identical MDR/IVDR pairs are such pairs, so 19 twin pages went,
`ar-23`, `ar-24`, `ar-25`, `ar-37`, `ar-38`, `ar-41`, `ar-50`, `ar-53`, `ar-58`, `ar-90`,
`ar-91`, `ar-93`, `ar-96`, `ar-99`, `ar-101`, `ar-110`, `ar-111`, `ar-112` and `ar-116`, 154 528
bytes together, three of them pages that said the two differ too widely to excerpt; 65 remain,
6 959 to 20 542 bytes and 609 695 together. The pair index fell from 17 430 to 16 856 bytes:
those 19 lines lost their links and say `identical text apart from numbering`, and its facts
line and description now read `85 pairs of provisions, 1 with identical text, 19 with identical
text apart from numbering`, the count `twins/index.html` also gained (3 764 to 3 809).
`sitemap-twins.xml` fell from 10 829 to 8 449 bytes, 67 locations where it listed 86, and
`api/v1/twins/eu-32017R0745--eu-32017R0746.json` grew from 219 416 to 222 032, the committed
map's bytes with the new field on each of its 85 pairs. The MDR event page and
`acts/32017R0745/ar-113/` did not move, because Article 113 and IVDR Article 106 differ in a
year besides their numbers, and `_LARGEST_PAGE` did not move. **No `id=` moved or went**, and
the one description that moved is the pair index's; no `<title>` did. Every other page, every
feed, both search files, `sitemap.xml`, `sitemap-substances.xml`, `sitemap_index.xml`,
`llms.txt`, `robots.txt`, the catalogue, the substance files, the stylesheet, the script, the
fonts, `icon.svg`, `og.png` and every served schema are byte-identical.

Read again on 2026-10-19, last, when the register's and the twin map's schemas joined the ones
the site serves: `api/v1/schema/register.schema.json` (9 925 bytes) and
`api/v1/schema/twins.schema.json` (8 628) are new, byte-identical to the files committed under
`docs/schema/`, and `api/index.html` moved only in the sentence listing the schemas, which now
links both. **No `id=` moved or went**, and no `<title>` or description did. Every other file is
byte-identical.

Read again on 2026-10-19, once more, when the site began to say where its machine-readable doors
are: `.well-known/api-catalog` (972 bytes), an RFC 9727 linkset naming the MCP endpoint, with its
server card as the description, and the JSON API, and `.well-known/ai-catalog.json` (337), an AI
Catalog whose one entry is the server card, are new. `index.html` grew from 5 360 to 5 651 bytes
by a `<link rel="api-catalog">` in its head and one sentence under the doors naming `llms.txt` and
the MCP endpoint; `api/index.html` grew from 15 960 to 16 125 by one paragraph in its MCP section
naming the card and the catalog, and `llms.txt` from 3 281 to 3 803 by that paragraph, a link to
the card and links to both catalogs. **No `id=` moved or went**, no `<title>` or description did,
and no measured figure moved. Every other file is byte-identical.

Read again on 2026-11-14, when the MCP server gained its four search tools: `api/index.html`
grew from 16 125 to 16 731 bytes and `llms.txt` from 3 803 to 4 322, both by the MCP section
alone, whose tool sentence now names twelve tools ending with `search_provisions`,
`search_changes`, `provision_text` and `provision_twins`, and whose second paragraph now says
the server searches the stored texts and the change records, returns one provision's text per
call and names a textually similar twin, where it said the server cannot search law text.
**No `id=` moved or went**, no `<title>` or description did, and no measured figure moved.
Every other file is byte-identical.

Read again on 2026-11-14, later the same day, when the golden began to be built with `--search`,
which says a text search answers under `/search` on the same host. Every one of the 94 HTML files
moved by its header: the search mount, an empty `<div id="search">`, is now a `GET` form to
`<root>search` with `role="search"`, `data-text-search`, a visually hidden label and a field
`id="search-q"` named `q`, 208 bytes plus the page's root written once more, so 208 at the root,
211, 214 and 217 one, two and three directories down, and 214 on `404.html` and
`account-shell.html`, whose root is the site URL's path `/site/`. Beyond the header,
`404.html` grew from 3 632 to 4 112 bytes by a second form after its links, under the sentence
`Or search the text of the watched acts.`; `api/index.html` from 16 731 to 17 621 by the Search
paragraph, `id="search-api"`, before the MCP section, naming `/search/v1/provisions`,
`/search/v1/changes` and `/search/v1/text`; `llms.txt` from 4 322 to 4 887 by that paragraph as
its own section after the MCP server's; and `account-shell.html` from 1 656 to 1 870. The script
moved from `search.9ab649e2.js` to `search.29fae36d.js`, adopting the form's field and ending its
list with a row to the text search, and the stylesheet from `style.01dbaca0.css` to
`style.051d8e2e.css`, styling a search field inside a stacked form; `_LARGEST_PAGE` moved by 217.
**No `id=` moved or went**: three are new, `search-q`, `not-found-q` and `search-api`. No
`<title>` or description moved, no static file links a search URL, and no measured figure
moved. Every feed, every sitemap, `robots.txt`, both search files, the catalogue, the substance
files, the schemas, the fonts, `icon.svg` and `og.png` are byte-identical.

Read again on 2026-11-29, when the sheet grew the search page's components: the search box, its
scope and filters, the chips, the answer card, the result rows, the highlighted match, a
textually similar line, and real rules for `fieldset`, `legend` and a date field. The stylesheet
moved from `style.051d8e2e.css` to `style.fdd981fb.css`, from 75 420 to 81 694 bytes. 94 files
moved, every HTML file of the tree, each by its stylesheet link alone, and since the fingerprint
keeps its length no page changed size and `_LARGEST_PAGE` did not move. **No `id=` moved or
went**, no `<title>` or description did, no page carries a class the new rules style, and no
measured figure moved. Every feed, every sitemap, `robots.txt`, both search files, the script,
the catalogue, the substance files, the schemas, the fonts, `icon.svg` and `og.png` are
byte-identical.

Read again on 2026-11-30, when the site gained `/connect/`, the page that takes a person from an
AI client they already use to a connected one and a first question. One file is new,
`connect/index.html`, 13 113 bytes: a `prose` masthead captioned `Connect your AI` over the
heading `Ask your AI what changed in EU law`, the endpoint in a copyable box, six tiles over six
panels of dated steps, the example questions, the three newest changes as records, the scope
lists and a line for developers. Its title is `Connect your AI to Emendrix — emendrix`. Every
`id=` on it is new to the tree: `pick`, `chatgpt`, `chatgpt-h`, `claude`, `claude-h`,
`claude-code`, `claude-code-h`, `cursor`, `cursor-h`, `vscode`, `vscode-h`, `other`, `other-h`,
`ask`, `asks-changed`, `asks-one`, `receives`, `scope`, `will`, `wont` and `developers`. The
script moved from `search.9cc99d50.js` to `search.7cef7bf1.js`, from 14 638 to 22 031 bytes, by
two blocks after the search: copy buttons for every `data-copy` element and the picker's tabs.
The stylesheet moved from `style.fdd981fb.css` to `style.b36fc74c.css`, from 81 694 to 91 440
bytes, by the page's components, the question chip, `--mono` and `--radius-pill`, and their
forced-colours and print rules. Every one of the 94 HTML files already in the tree moved by
those two links, and since both fingerprints keep their length, 91 of them by nothing else and
at no change of size. Three moved further: `index.html` from 5 859 to 5 917 bytes, its sentence
for model clients now ending `People can follow Connect your AI.`; `api/index.html` from 17 621
to 17 727, by one paragraph after the MCP section's two blocks linking the page; and
`methodology/index.html` from 21 196 to 21 213, where the script now adds search and copy
buttons. `llms.txt` grew from 4 887 to 5 020 by a `Connect a client` link after the server
card's, and `sitemap.xml` from 2 340 to 2 402 by `connect/`, after `api/` and with no
`<lastmod>`. **No other `id=` moved or went**, no other `<title>` or description moved, the
footer did not, `_LARGEST_PAGE` did not, and no measured figure moved. Every feed, the other
sitemaps, `robots.txt`, both search files, the catalogue, the substance files, the schemas, the
fonts, `icon.svg` and `og.png` are byte-identical.

Read again on 2026-11-30, later the same day, when every page's header gained a "Connect your
AI" pill and every content page an ask card. The pill sits after the search mount and before
the account link, outside `<nav>`: `<a class="connect">` holding the shared glyph and two labels,
374 bytes plus three for each directory a page sits below the root, and `aria-current="page"`
on `connect/index.html` alone. The footer's sentence about the reader's machine now reads `One
small script for search and copy buttons`, 17 bytes more on every page but the account shell,
whose sentence is the service's marker. So the 14 pages that carry no card grew by the pill and
the footer alone: `404.html` by 397, its links starting `/site/`; the nine prose and roster
pages one directory down by 394; `connect/index.html` by 414, marked current; the twin roster
two down by 397; and the account shell by 380, the pill under its `/site/` root. The 81 that
carry a card grew by the pill, the footer and the card: `index.html` from 5 917 to 7 140 bytes,
the card after the hero section;
`acts/32017R0745/index.html` from 13 652 to 14 974 and `amendments/32020R0561/index.html` from
7 180 to 8 539, each title block's lines wrapped in `div.intro` with the card beside them
(`ask--aside`); the version page from 50 339 to 51 610, the card after its masthead, which moves
`_LARGEST_PAGE`; the ten provision pages by about 1 240 each, the card after the follow line;
and the 65 twin pages by about 1 255 each, the card after the lede. Every card is
`<aside class="ask">` named by `<h2 id="ask-h">`, the one new `id=` and new on each of the 81
pages, with an outlined button to `connect/`, one to three questions as `q.ask-q` chips and the
not-legal-advice note. The script moved from `search.7cef7bf1.js` to `search.07811a7b.js`, from
22 031 to 22 182 bytes, by its placeholder alone, now `Find an act or provision…` everywhere.
The stylesheet moved from `style.b36fc74c.css` to `style.feaf5c24.css`, from 91 440 to 95 316
bytes, by the pill, the card, the narrower bar and their forced-colours and print rules. **No
other `id=` moved or went**, no `<title>` or description moved, and no measured figure moved.
Every feed, every sitemap, `robots.txt`, both search files, `llms.txt`, the catalogue, the
substance files, the schemas, the fonts, `icon.svg` and `og.png` are byte-identical.

Read again on 2026-11-30, a third time, when the search page's first heading came to sit close
under its controls and the account shell gained a marker for its description. The stylesheet
moved from `style.feaf5c24.css` to `style.ae0a41f1.css`, from 95 316 to 95 557 bytes, by three
rules after `.refine`, each scoped to the search masthead: its foot padded by `--space-3`, the
Refine control's bottom margin taken away and the top margin of an `h2` that follows it as a
sibling set to `--space-3`. No page in the tree carries that masthead, so no page's spacing
moved. Every one of the 95 HTML files moved by its stylesheet link, and since the fingerprint
keeps its length, 94 of them by nothing else and at no change of size. The account shell moved
further, from 2 250 to 2 277 bytes, by one line: its description, empty since the shell was
first written, is now `<meta name="description" content="<!--emendrix:description-->">`, the
whole value a marker the account service fills with a page's own sentence or with nothing. It
reaches no other tag, because the shell still carries no link preview. **No `id=` moved or
went**, no `<title>` moved, no other description did, `_LARGEST_PAGE` did not, and no measured
figure moved. Every feed, every sitemap, `robots.txt`, both search files, the script,
`llms.txt`, the catalogue, the substance files, the schemas, the fonts, `icon.svg` and `og.png`
are byte-identical.

Read again on 2026-11-30, a fourth time, when an inline ask card began keeping its leading
questions only while they fit one chip row at 1280px (128 characters together), the version
page's card moved from under its masthead to after its list of changes, an act's label took
"the" only when it has more than one word, and the phone header's first row narrowed its gaps
and fade. Every one of the 95 HTML files moved by its stylesheet and script links, both
fingerprints keeping their length, and 17 of them by nothing else. Seventy-six inline cards
dropped their second question with its `li`: `index.html` from 7 140 to 7 035 bytes, the roster
question gone; the version page from 51 610 to 51 488, its card now after the changes, which
moves `_LARGEST_PAGE`; the nine provision pages by 114 to 116 bytes each, the current-text
question gone; and the 65 twin pages by 114 to 117 each, the current-text question gone. The
REACH and IVDR act pages lost 8 bytes each, `the ` before the label in the card's heading and
its first question. The stylesheet moved from `style.ae0a41f1.css` to `style.7bdfae58.css`,
from 95 557 to 95 817 bytes, by the card's margin and the phone header's narrower gaps, fade
and account padding; the script moved from `search.07811a7b.js` to `search.ff02e2cc.js`, from
22 182 to 22 650 bytes, by the copy chip's `Copy: ` label, the tablist's name and the second
scroll to the picker after load. **No `id=` moved or went**, no `<title>` or description
moved, and no measured figure moved. Every feed, every sitemap, `robots.txt`, both search files,
`llms.txt`, the catalogue, the substance files, the schemas, the fonts, `icon.svg` and `og.png`
are byte-identical.

Read again on 2026-12-01, when a nested provision label began naming each level once: a
section whose number extends its parent's, `4.5` under `4`, now stands for both, so
`Annex VII section 1 section 1.1` reads `Annex VII section 1.1`. One file moved,
`twins/eu-32017R0745--eu-32017R0746/an-vii/index.html`, from 21 902 to 19 278 bytes, by 164
of the labels in its list of paired units, all on one line. **No `id=` moved or went**, no
`<title>` or description moved, the stylesheet and the script did not move, `_LARGEST_PAGE`
did not, and no measured figure moved. Every other file in the tree is byte-identical.

Read again on 2026-12-01, a second time that day, when the search page's sheet took the rows
the redesigned page renders: an act-coloured caption, a redline excerpt drawn as the site's
diff draws one, one left-aligned meta line with a small history strip, the grouped `.also`
line, the scope tabs and the filters on one row, a smaller results heading and the example
searches' wrapping row. The result rows moved into their own module, `style/search_rows.py`,
concatenated after `style/search.py`. No page in the tree renders the search page, so every one
of the 95 HTML files moved by its stylesheet link and by nothing else, at no change of size,
the fingerprint keeping its length. The stylesheet moved from `style.7bdfae58.css` to
`style.8c6c10a1.css`, from 95 817 to 98 122 bytes. **No `id=` moved or went**, no `<title>` or
description moved, the script did not move, `_LARGEST_PAGE` did not, and no measured figure
moved. Every feed, every sitemap, `robots.txt`, both search files, `llms.txt`, the catalogue,
the substance files, the schemas, the fonts, `icon.svg` and `og.png` are byte-identical.

Read again on 2026-12-01, a third time that day, when the search boxes stopped offering the
browser's history of earlier entries. The header bar's input and the not-found page's input
each gained `autocomplete="off"`, and nothing else changed. Every one of the 95 HTML files moved
by the header bar's attribute, 19 bytes each, and `404.html` by the second one as well, 96
lines in all. `_LARGEST_PAGE` moved by the same 19 bytes. **No `id=` moved or went**, no
`<title>` or description moved, the stylesheet and the script did not move, and no measured
figure moved.

Read again on 2026-12-01, a fourth time that day, when `/connect/` turned its address box into
a one-row line and its picker and chosen panel into one instrument. The hero's box became a
line of a `Server address` label, an `install install--line` box and the note, and every box
whose value is the endpoint, the hero and three panel steps, now carries `install--line`. The
ChatGPT and Claude plan notes now open with a bold `Plans:` and state the same facts at the
same date. `connect/index.html` moved from 13 546 to 13 578 bytes over those seven lines and
its stylesheet link. The stylesheet moved from `style.8c6c10a1.css` to `style.c952041e.css`,
from 98 122 to 99 226 bytes: the address line, the selected tile's 2px edge and drawn check,
the chosen panel boxed only under the tablist roles, one 52rem column, the plain plan note, the
one-line box's phone layout and the receives foot's full-width rule. Every other one of the 95
HTML files moved by its stylesheet link and by nothing else, at no change of size. **No `id=`
moved or went**, no `<title>` or description moved, the script did not move, `_LARGEST_PAGE`
did not, and no measured figure moved.

Read again on 2026-12-01, a fifth time that day, when `/connect/` gained a check that the
connection works and a better set of questions. Under "Then ask it something" a `verify` section
now comes first: the home card's roster question as a copyable chip, a sentence saying a working
answer lists the acts each with a link to its page here, and a closed `cx-help` disclosure of
four remedies naming the site's endpoint. The "What changed" group gained a second chip asking
what Regulation (EU) 2020/561, the newest entry's instrument, changed, and no chip prints a
`leads to` tool line any more. `connect/index.html` moved from 13 578 to 14 514 bytes over those
lines and its stylesheet link. The stylesheet moved from `style.c952041e.css` to
`style.a46dd1ba.css`, from 99 226 to 99 950 bytes: the bubble corner on this page's chips, the
check's and disclosure's rules, the summary's phone touch target and its forced-colours link
colour, and the tool line's two rules gone. Every other one of the 95 HTML files moved by its
stylesheet link and by nothing else, at no change of size. **One `id=` is new, `verify`**; `ask`,
`asks-changed`, `asks-one`, `receives` and every other id are unchanged and none went. No
`<title>` or description moved, the script did not move, `_LARGEST_PAGE` did not, and no measured
figure moved.

Read again on 2026-12-01, a sixth time that day, when `/connect/` was read in a browser at desktop
and phone widths and three things it showed were corrected. The endpoint boxes under the ChatGPT
and Claude panels' numbered steps lost `install--line`, because at 360 and 390px the step's indent
left the address too little room beside its button and it broke mid-word; the hero's line and the
"Other" panel's unindented box keep it. The help summary's phone rule became a list item with the
same 44px height, because the flex box it was drew no disclosure triangle and the label read as a
link. A box that ends a step now leaves the step's own padding as the only space below it.
`connect/index.html` moved from 14 514 to 14 486 bytes over those two lines and its stylesheet
link. The stylesheet moved from `style.a46dd1ba.css` to `style.dc9b89fb.css`, from 99 950 to
100 142 bytes. Every other one of the 95 HTML files moved by its stylesheet link and by nothing
else, at no change of size.
**No `id=` is new or gone**, no `<title>` or description moved, the script did not move,
`_LARGEST_PAGE` did not, and no measured figure moved.

Read again on 2026-12-03, when a point's label stopped printing an alinea the act does not print.
The golden build now commits both acts' `labels/` files, built from the pinned fixture trees by
the shipped `build_label_file`, and every site label of a coordinate at a version the file lists
follows the alinea rule: an `ALN` directly before a point is left out unless another alinea of
the same parent also holds points. 28 files moved, all of them twin pages under
`twins/eu-32017R0745--eu-32017R0746/`, each on its one "Aligned sub-provisions" line: 304 labels
lost one parenthesised number and nothing else, 912 bytes in all, `(1)` 260 times, `(3)` 24 times
and `(2)` 20 times. In `ar-13`, `Art. 13(2)(1)(a) and Art. 13(2)(1)(a)` now reads `Art. 13(2)(a)
and Art. 13(2)(a)`; in `ar-11`, `Art. 11(3)(2)(h)` reads `Art. 11(3)(h)`, because the second
alinea is the only one of that paragraph that holds points; in `ar-10`, `Art. 10(9)(3)(a) and
Art. 10(8)(3)(a)` reads `Art. 10(9)(a) and Art. 10(8)(a)`. An alinea that holds no point, such
as `Art. 13(1)(1)`, keeps its number. No other page moved: no act, version, provision or feed
page, and no row of `search-index.json`, carries a label of that shape at a version the files
list. **No `id=` moved or went**, no `<title>` or description moved, the
stylesheet stayed `style.dc9b89fb.css`, the script did not move, `_LARGEST_PAGE` did not, and no
measured figure moved.

Read again on 2026-12-03, when a phone's first header row became the wordmark and the navigation
alone and the ask card lost its bottom margin. Only the stylesheet changed: it moved from
`style.dc9b89fb.css` to `style.9fde4bac.css`, from 100 142 to 100 324 bytes, and every one of
the 95 HTML files moved by its stylesheet link and by nothing else, at no change of size. The
phone navigation's basis became `calc(100% - 8rem)`, the account link took `order: 3` after
the pill, the pill `margin-left: auto`, the search box a `4.5rem` basis it grows from, and the
inline card `margin: var(--space-3) 0 0`. Measured on this tree in a 390x844 and a 360x800
phone viewport, light and dark, over the provision page `acts/32017R0745/ar-1/`, the act page,
home, `/connect/`, a version page and `account-shell.html`, each signed out and with the
account link given `account--in`, each with and without a search masthead: the bar is 113.4px
tall in all of them, where it was 113.4px on every page but the search page's 61.4px; the
navigation is 295px wide at 390px and 265px at 360px, where it was 199px signed out, 234px
signed in and 68px or 102px on the search page; "All acts", "Amending acts" and "Dates ahead"
end at 148.5, 249.9 and 336.1px against a fade from 374px at 390px and 344px at 360px, so all
three show whole at both widths, where "Dates ahead" was cut at 390px; the search box is 147px
wide at 390px and 117px at 360px signed out, 182px and 152px signed in. At 1280x800 the inline
card is 139.2px tall and moves the next block 139.2px on a version and a provision page, where
it moved it 155.2px; a twin page's card moves it 143.2px, the next paragraph's own 4px margin.
**No `id=` is new or gone**, no `<title>` or description moved, the script did not move,
`_LARGEST_PAGE` did not, and no measured figure moved.

Read again on 2026-12-04, when the site gained a privacy page and a terms page and every footer
links both. Two pages are new, `privacy/index.html` (5 946 bytes) and `terms/index.html` (5 562
bytes), both prose pages one rung below home with their own `<title>` and description, and the tree
holds 97 HTML files where it held 95. Every one of the 95 moved by the footer's `, <a
href="privacy/">privacy</a> and <a href="terms/">terms of use</a>` after "About this site" and by
nothing else, 70 bytes at the root and six more for each directory down (the account shell and the
not-found page, whose links climb from `/site/`, by 82), except two: the about page moved by 451
bytes, its privacy paragraph saying what the MCP server counts in place of the claim that the site
"counts no readers", and a new paragraph linking the two pages and `/usage/` (this build has
`--search`); and the API page by 909 bytes, its MCP section gaining the sentence on when to use the
server, the budget sentence, "No bulk text", the provision forms the server reads and the two new
pages' addresses, all in words and code spans with no new link. `llms.txt` carries the same MCP
section and two more lines under `## Optional`; `sitemap.xml` lists `privacy/` and `terms/` after
`connect/`, undated. **No `id=` is new or gone**, no other `<title>` or description moved, the
stylesheet and the script did not move, `_LARGEST_PAGE` moved by the footer's 88 bytes, and no
measured figure moved.

Read again on 2026-12-04, when the site build began writing `api/v1/amending.json`, every
amending act a committed change names with its official number, title, label, EUR-Lex link, page
and the watched acts it changed, beside the catalogue. Two files are new, `api/v1/amending.json`
(1 058 bytes, one row: `32020R0561`, `Regulation (EU) 2020/561`, its recorded title, no label,
its page and `eu/32017R0745`) and `api/v1/schema/amending.schema.json` (3 000 bytes, the bytes
committed under `docs/schema/`). One page moved: the API page, by 407 bytes, its layout table
gaining the `/api/v1/amending.json` row after the catalogue's, linked under the site URL, and its
schemas sentence an `amending` link between `catalogue` and `substance`. **No `id=` is new or
gone**, no `<title>` or description moved, the tree holds 97 HTML files as before, the
stylesheet and the script did not move, `_LARGEST_PAGE` did not, and no measured figure moved.

Read again on 2026-12-04, when the MCP server registered four more tools, `changes_to`,
`resolve_citation`, `amending_act` and `text_dates`, after `provision_twins`. Two files moved
and none was added: the API page, by 960 bytes (19 456 to 20 416), and `llms.txt`, by 789 (5 942
to 6 731), both carrying the MCP section, whose tool sentence now names sixteen tools ending with
`changes_to`, `resolve_citation`, `amending_act` and `text_dates`, and which gains one paragraph
on what those four answer and the `watermark` that `changes_to` and `changes_since` return, all
in words and code spans with no new link. **No `id=` is new or gone**, no `<title>` or
description moved, the tree holds 97 HTML files as before, the stylesheet and the script did not
move, and no measured figure moved.

Read again on 2026-12-04, when the MCP server became `0.5.0` and the site's words about it moved
with it. Four files moved and none was added. The API page, by 478 bytes (20 416 to 20 894), and
`llms.txt`, by 387 (6 731 to 7 118), both carrying the MCP section, which now opens with the
line "A verified change record for EU law, for people and their AI." and gains, after the
resources sentence, one paragraph naming the three prompts, the Claude Code plugin's two install
commands and a "Cite as" sentence, all in words and code spans with no new link; the tool
sentence is untouched. The connect page, by 281 bytes (14 562 to 14 843): the Claude Code panel
offers the plugin in one line before the sentence for any agent, and "It won't" gains "Know
about directives (NIS2, CSRD) or national law". The privacy page, by 163 bytes (5 946 to 6 109):
the counting paragraph says the server also counts, by day and method name only, the requests
the budget refused that were not tool calls. **No `id=` is new or gone**, no `<title>` or
description moved, the tree holds 97 HTML files as before, the stylesheet and the script did not
move, and no measured figure moved.

Read again on 2026-12-05, when the MCP server began posting its usage counts once a minute from a
task of its own and once more at a clean shutdown, and the about page caught up with what the
server has counted since `0.5.0`. Two files moved and none was added. The about page, by 91 bytes
(7 337 to 7 428): its privacy paragraph says the server also counts, by method name alone, the
requests its budget refused that were not tool calls, and that it counts nothing else, where it
said it counted by tool and client name "and nothing else". The privacy page, by 37 bytes (6 109
to 6 146): the counts are posted once a minute and when the server shuts down cleanly, and a
crash loses at most the last minute's counts, where it said counts not yet posted at a restart
are lost. **No `id=` is new or gone**, no `<title>` or description moved, the tree holds 97 HTML
files as before, the stylesheet and the script did not move, and no measured figure moved.

Read again on 2026-12-24, when the evaluation was run again after the parser began cutting the text
a consolidation marks as deleted. One file moved and none was added: the methodology page, still
21 702 bytes, whose provenance line names the report of 2026-12-24 at revision `e676b17` where it
named the one of 2026-10-08 at `dfe620a`. Every figure on it reads as before, because no rate moved,
and the parser counts that did move are printed in the report and not on the site. **No `id=` is
new or gone**, no `<title>` or description moved, the tree holds 97 HTML files as before, and the
stylesheet and the script did not move.

Read again on 2026-12-24, later the same day, when a signal became able to name a division of an
act rather than its units. Three files moved and none was added. The API page, by 266 bytes
(20 894 to 21 160): `observed` says the signal names the unit or a division it sits in, `absent`
that it names neither, and the list of units no change carries gains `group_only_units`. The
`entry` and `act-index` schemas gain that list, `entry` also a signal's `groups`, an agreement's
`group_confirmed` and `1.4` among its versions. No signal names a division yet, so no page's
verdict, count or agreement figure moved. **No `id=` is new or gone**, no `<title>` or description
moved, the tree holds 97 HTML files as before, and the stylesheet and the script did not move.

Read again on 2026-12-24, a third time, when the evaluation was run again after ranges, divisions
and lettered articles began to be read through the act's own structure. One file moved and none was
added: the methodology page (21 702 to 21 752 bytes), whose provenance line names the report of that
date at revision `4f90ed3` where it named the one at `e676b17`, which the later report supersedes,
and whose row on the instruction parse no longer says that a range cannot be read.
Every figure on it reads as before. **No `id=` is new or gone**, no `<title>` or description moved,
the tree holds 97 HTML files as before, and the stylesheet and the script did not move.

Read again on 2026-12-25, when a change began to say what kind of edit it is. Four files moved and
none was added. The API page, by 276 bytes (21 160 to 21 436): it names `same_letters` and
`corrected_by` and says that neither moves a verdict. The `change`, `entry` and `act-index` schemas
gain both fields, `entry` also `1.5` among its versions. No change in the golden is an edit of
either kind, so no page shows the sentences; `test_edit_notes.py` does. **No `id=` is new or gone**,
no `<title>` or description moved, the tree holds 97 HTML files as before, and the stylesheet and
the script did not move.

Read again on 2026-12-25, later the same day, when the evaluation was run again after more of an
amending act's clauses began to be read. One file moved and none was added: the methodology page
(21 752 to 21 980 bytes). Its row on the instruction parse reads 13 transitions where it read 7,
says what is still not read, and says that the row is not comparable with a report dated before that
day. Its provenance line names the report of that date at revision `cf88efb` where it named the one
of 2026-12-24 at `4f90ed3`. Precision, recall and F1 in that row read 1.000 over both sets, and
every other figure reads as before. **No `id=` is new or gone**, no `<title>` or description moved,
the tree holds 97 HTML files as before, and the stylesheet and the script did not move.

Read again on 2026-12-25, a third time, when a row of an act's index gained `row_note`, the finished
sentence naming the table rows a change moved. One file moved and none was added: the `act-index`
schema, by 305 bytes (14 510 to 14 815), which gains that one field. The `change` and `entry`
schemas did not move, because no payload carries the sentence. **No `id=` is new or gone**, no page
moved, the tree holds 97 HTML files as before, no measured figure moved, and the stylesheet and the
script did not move.

Read again on 2026-12-25, a fourth time, when the API page began to say what `row_note` is. One
file moved and none was added: that page, by 334 bytes (21 436 to 21 770). It says that the
sentence names the table rows a change moved, that an empty one is not evidence that no row
moved, and that it never says that nothing else changed. The line introducing the seven dispute
reasons is a paragraph of its own now, in the same words. **No `id=` is new or gone**, no
`<title>` or description moved, the tree holds 97 HTML files as before, no measured figure moved,
and the stylesheet and the script did not move.

Read again on 2026-12-26, when a large text began to be compared word by word like any other,
where it had been compared line by line. Five files moved and none was added: the MDR event page,
three of its provision pages and the methodology page (21 980 to 21 877 bytes), which drops its
clause on a comparison by lines. `_LARGEST_PAGE` moves down by 81 bytes. On the other four only
the folded runs moved: the count of unchanged words left out was taken between spaces, so two
words either side of a line break counted as one, and Article 1 said 1,204 where 1,234 words are
left out. **No inserted or deleted span moved**, no `id=` is new or gone, no `<title>` or
description moved, the tree holds 97 HTML files as before, no measured figure moved, and the
stylesheet and the script did not move.

Read again on 2026-12-26, later the same day, when the evaluation was run again over ten new
recordings, made because the reason for an inserted provision's unknown application date had changed
in their prompts. One file moved and none was added: the methodology page, which weighs 21 877 bytes
as before. Its faithfulness row reads 0.700 where it read 0.750, which is a reading of another
recording and not the old one moving, and its provenance line names the report of 2026-12-26 at
revision `787e18d` where it named the one of 2026-12-25 at `cf88efb`. Every other figure reads as
before. **No `id=` is new or gone**, no `<title>` or description moved, the tree holds 97 HTML files
as before, and the stylesheet and the script did not move.
"""
