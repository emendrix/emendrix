"""The act's page tree at the size it actually ships, from generated input rather than a fixture.

The committed golden proves the tree is correct over one small transition, and it is read by
hand, so it stays small on purpose. What ships is not small, and for a while it was one page:
the heaviest act page served on 2026-08-12 was 484 kB of HTML, and by 2026-08-13 an act with a
backfilled history served 6.1 MB carrying 2,170 collapsed evidence blocks in one document. The
tree split on 2026-08-31, one page per event with the act page as its timeline, which bounds a
page by one consolidation instead of by an act's whole history.

So this builds one act's whole tree, the index, two hundred event pages and four hundred and
one provision pages, through `build.act_pages`, the slice the builder itself writes, and
asserts the properties that only have teeth at scale:

- every `id` is unique within its page, and the tree still mints its thousands of them;
- every link that carries a fragment resolves to a page in the tree that holds that `id`,
  which is where a depth or prefix mistake between the index and its event pages would land;
- one location appearing twice inside one event still mints the `-2` suffix, on the page that
  owns it, which is the only input the occurrence counter exists for;
- every coordinate link on an event page lands on a provision page the same tree wrote, which
  is the second cross-page edge and the one with no fragment to check it by;
- newest first survives two hundred events on the index;
- two renderings of one input are byte-identical, page for page.

Weight is pinned, not merely logged. The old rule here, that a byte count in an assertion is a
benchmark failing on a loaded machine, conflated bytes with stopwatches: the pages are
deterministic bytes over committed fixtures, so their sizes are exact numbers a reviewer can
hold still, and after the split the size of the heaviest page is the architectural property
this file exists to guard. Two literals carry it: the heaviest page, which is the client cost
of one event, and the tree's total, which catches weight quietly spreading back onto the
index. A moved figure is a finding to explain, never a number to adjust.

The input is the toy corpus with its coordinates moved. Its text is a flat's house rules and is
not legal content, so the tree fills with obviously synthetic events rather than invented law.
"""

from __future__ import annotations

import logging
import posixpath
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Final

from emendrix.core import Change, Delta, ProvisionLocation, ProvisionTree, VersionId
from emendrix.diff import compute_delta
from emendrix.eval_.readme_table import latest_report
from emendrix.eval_.runner import EvalRun
from emendrix.output import ChangelogEntry, diff_only_entry
from emendrix.site_.build import act_pages
from emendrix.site_.inputs import SiteInputs, collect_site
from emendrix.site_.urls import entry_anchors
from toy_corpus import HOUSE_RULES, V1, V2, ToyCorpusAdapter

REPO = Path(__file__).resolve().parents[2]
REPORTS = REPO / "reports" / "eval"

_FIRST_DETECTED: Final = date(2026, 1, 5)
"""Passed in, never read from a clock, and one day apart per event so ordering has work to do."""

_EVENTS: Final = 200
"""Enough events to put the generated tree well past any act the live site has served. A round
number rather than a tuned one: being over that mark is the point, tracking it is not."""

_HEAVIEST: Final = ("acts/house-rules/index.html", 178745)
"""The heaviest page in the generated tree, path and exact bytes, measured 2026-08-31 the day
the tree split. It is the index, because two hundred toy events of four small changes each make
light event pages and a long timeline; on the live site, where one event can carry hundreds of
provisions, the heaviest page is an event's. Either way the number moves only on purpose.

17 bytes heavier on 2026-09-02, when the act page's title started saying what the page holds:
`: every amendment` between the act's name and the site's, in the one `<title>` this build
writes, since it passes no site URL and so carries no Open Graph copy of it. Unmoved later
that day, when every change block grew a heading: the index carries cards, not blocks.

59 bytes heavier on 2026-09-03, when the site gained an about page: the header bar gained a
fourth link to it (33 bytes at this depth) and the footer a closing one (44), and the
disclaimer paragraph stopped printing `Not legal advice` twice, which gave 18 back. Every
page on the site moved by the same three edits, at whatever its own depth costs.

5600 bytes heavier on 2026-09-03, when each event's opening became its date: 28 bytes a card
over two hundred cards. The heading was the version pair inside two `<code>` elements and is
now the dated words, which is what a reader scanning a timeline is looking for; the pair moved
to a paragraph of its own below it, in one `<code>` rather than two, so a card pays a new
paragraph and saves a tag pair. The header itself did not move here, this build passing no
site URL and this corpus resolving no official page, so it renders no line of links.

4518 bytes lighter on 2026-09-03, the first move of this pin that has ever been downward. The
page gained 82 bytes of chrome, a skip link, the header navigation's name and the id it skips
to, and gave back 23 on each of the two hundred cards: the heading of a card already names one
clock and its date, so the line under it no longer prints that clause a second time. It still
carries the clock the heading did not, and an event with no in-force date or with several says
so there.

3586 bytes lighter on 2026-09-03, later again, the second downward move and the only page in
this tree that got smaller when the provisions gained pages of their own. The index still
weighs most, and it is the sidebar that did it: each of the 401 coordinates in the touched-
provisions list linked `../../acts/house-rules/<entry key>/#<anchor>`, the newest change of
that coordinate on the event page holding it, and now links `../../acts/house-rules/<slug>/`,
that coordinate's whole history. About 9 bytes a link over 401 links. The heaviest page in
this tree is not a provision page: the annex every one of the two hundred events touches is
53 782 bytes over two hundred steps, a third of the index, because 199 of those steps carry a
link where the newest carries the diff.

18 bytes heavier on 2026-09-04, when the stylesheet and the script gained a digest of their own
bytes in their names: nine characters in each of the two asset links, which every page in this
tree and on the site pays once. It is the fixed cost of a cache that cannot serve an asset from
before the deploy that changed it.

3200 bytes heavier on 2026-09-05, when the count line started printing the touched units
carrying no text on either side as their own bucket: sixteen bytes of `0 with no text, ` on
each of the two hundred event cards this index holds. None of these events carries such a
unit, so the clause reads zero on every one of them. The split moved, no number did.

39 bytes heavier on 2026-09-05, later the same day, when the header bar gained a sixth link, to
the cross-act list of dates the amended texts name that have not arrived yet. That is the whole
of it on this page: `<a href="../../dates/">Dates ahead</a> ` at this depth, paid once, with
nothing below the header moving. Every page on the site pays the same link at whatever its own
depth costs.

305 bytes heavier on 2026-09-18, when every page below home began by saying what it is. The act
page opens with a masthead: a breadcrumb of three rungs, the last this act unlinked, a caption
naming the page an act, and the H1 it already had, now inside a sectioning header. The header
bar marks `All acts` as the current section and says `Amending acts` where it said
`Amendments`, and the title says the page holds every version and what changed rather than every
amendment. Nothing on the two hundred cards moved, and no anchor or id did.

17 082 bytes lighter on 2026-09-18, when a version in a list became a card of its own rather
than the opening the version page shared. Each of the two hundred cards is about 85 bytes
lighter: it is headed by the version's name in words as its one link, where it was headed by
the ISO date and closed with a separate link to the evidence; its detection line and its six
count run-on give way to a tally sentence and one tag, `No explanations for this version`;
and its version pair is two small identifiers. The page gains a `Versions, newest first`
heading and one link to the glossary above the cards. The card keeps `id="{entry.key}"`, and no
anchor or id moved.

9818 bytes heavier on 2026-09-18, later again, when a change's kind became a tag rather than
an uppercase pill. The whole of it is the sidebar's touched-provisions list: each of its 401
coordinates carries its kind as `<span class="tag tag--kind-modified">Modified</span>` where it
carried `<span class="pill">MODIFIED</span>`, about 24 bytes a coordinate. Nothing on the cards
moved, and no anchor or id did.

12 630 bytes heavier on 2026-09-18, later again, when the index started naming things the way
their pages do. 12 439 of it is the touched-provisions list: each of the 401 coordinates now
carries its newest change's title after its kind tags, `<span class="ttl">…</span>`, about 31
bytes a coordinate, which the sheet cuts to one line. The other 191 are the versions list, which
the index calls `Versions` where it said `Amendments`: each of the two hundred rows names its
version by the date in words inside `<time>`, with `detected` written out because none of these
events carries an in-force date, where it named the version pair and the ISO date beside it.
No row names an amending act, these events being diff-only. Nothing on the cards moved, and no
anchor or id did.

37 bytes heavier on 2026-09-18, later again, when the header's facts line started dating the
newest amendment in words inside `<time>`, `detected <time datetime="…">…</time>`, where it
printed the ISO date bare. Moving the index after the timeline in the markup, so a phone reads
the versions first, is byte-neutral: the same lines in another order. None of these events has
the six changes a version page needs before it carries an index, a context bar or a way back to
the index from each change, so no event page moved.

69 bytes heavier on 2026-09-18, later again, when the disclaimer's EUR-Lex link started
carrying the outbound cue every citation already had: `class="ext"` and a visually hidden
` (external, EUR-Lex)`. It is the footer's cost on every page and nothing else; this act has no
EUR-Lex address of its own, so its facts line did not move.

9 bytes heavier on 2026-09-19, later again: the link to what the tags mean lost its drawn arrow
from its words and gained `class="go"`, so the sheet draws the arrow with empty alternative
text (7 bytes), and the description says a version's page where it said an event's (2).

119 bytes heavier on 2026-10-08, when every page started pointing at the API: the header bar's
seventh link (29 bytes at this depth with its space) and the footer's sentence naming the JSON
and the MCP server (90). Nothing on the cards moved.

1271 bytes heavier on 2026-11-30, when every page's header gained the link to connect an AI
client (380 bytes at this depth, the shared glyph and two labels), the act's title block gained
the card offering a reader questions to ask it, set beside the block in a wrapper (874 with the
wrapper), and the footer's sentence about the script grew by 17 to say it also copies. Nothing
on the cards moved.

82 bytes heavier on 2026-12-04, when every footer gained the links to the privacy and terms
pages. Nothing on the cards moved."""

_TOTAL_BYTES: Final = 4173818
"""The whole tree's exact bytes over 201 pages, measured 2026-08-31: the number that catches
weight quietly spreading back onto the index without any one page growing past the heaviest.
Before the split this input rendered as one page, which is the shape 6.1 MB arrived in.

11 231 bytes heavier on 2026-09-02: the 17 above, and each of the two hundred event pages
moved its `<title>` from the version pair to the count and the dated clock, and its
description from "What changed in" to the same count and clock in a sentence. That is the
intended cost of a title that says what a reader learns by opening the page; no page
gained markup below the head.

17 600 bytes heavier on 2026-09-02, later the same day, when every change block opened with
an `<h3>` of three spans, pill, coordinate and title, and moved its applies line into a
paragraph of its own: 22 bytes a block, 88 an event page, over two hundred pages. That is the
cost of a heading a crawler can rank a passage under. No page here carries the in-page
provision index, since four changes is under the six it starts at.

13 059 bytes heavier on 2026-09-03, the about page's two new links less the eighteen bytes the
disclaimer stopped repeating: 59 on the index and 65 on each of the two hundred event pages,
which sit a directory deeper and so pay three bytes more for each of the two relative paths.
That is the whole cost of giving a reader somewhere to learn who runs the site.

11 200 bytes heavier on 2026-09-03, later the same day, when an event's opening became its
date: 28 bytes for each of the two hundred cards on the index and 28 for the same header on
each of the two hundred event pages. It is the one markup change of that pass, and it is paid
once per event rather than once per change, which is why a page carrying hundreds of blocks
pays it no more than this one does.

7282 bytes heavier on 2026-09-03, later again: 82 bytes of chrome on each of 201 pages, a
skip link, the header navigation's name and the id it skips to, less 23 bytes on each of the
400 dates lines, the two
hundred cards and the two hundred event pages, which no longer restate the clock their own
heading names. The chrome is the intended cost: an event page carries hundreds of focusable
provision links, and without a skip link every one of them sits between the top of the page
and the first word a reader came for.

4508 bytes heavier on 2026-09-03, later again, when an event page's title started naming the
instrument that made it and its description started saying the same under the act's long form:
about 23 bytes on each of the two hundred event pages, in the one `<title>` this build writes
and the description beside it. None of these events names an amending act, so no page gained a
line of markup and the index did not move at all; what grew is the description, which now names
the consolidated version the text was read from instead of repeating the version pair the page
already carries under its heading.

43 917 bytes heavier on 2026-09-03, later again, and 34 674 of that is the pager: every event
page but the two at the ends of the history now closes with the two events either side of it,
each named by its own dated words, which is about 58 bytes a link over some 398 links plus 56
bytes of `<nav>` on each of the two hundred pages. The other 9 243 is the header bar's fifth
link on all 201 pages, 43 bytes on the index and 46 on each event page, which sits one
directory deeper. None of these generated events names an amending act, so no page gained a
link to an instrument; on the live site an event that names one gains that line too.

133 304 bytes heavier on 2026-09-03, later again, when every change heading gained a permalink
to its own block: 800 of them on the two hundred event pages and 800 more on the steps of the
four hundred and one provision pages, at 69 bytes plus the anchor each one repeats. It is the
whole of the move here. These events are diff-only, so no change carries a sentence and none
gained the citation row that pays part of this cost back on a page with prose, and four
changes is under the six an index starts at, so no page here carries the column wrapper, the
count line or the link back to the top. `_HEAVIEST` does not move at all: the index is a
timeline of cards and holds no change block.

142 719 bytes heavier on 2026-09-03, later again, when every change started saying how much of
its provision moved: 800 figures on the two hundred event pages and 401 more on the newest step
of each provision page, at about 119 bytes each. Most of that is the `title` sentence saying
what the characters are, 76 of the 120, and it is repeated per figure because a title is where
a reader asks the question. It is the largest single move this pin has recorded and the
cheapest place to have paid it would be a legend, which a page carrying four changes has no
room for and a reader arriving at one block would never see. Nothing else moved: these events
are diff-only and under the index threshold, so no page here carries the totals line or the
weighted list, and `_HEAVIEST` does not move again, its page being a timeline of cards.

10 836 bytes heavier on 2026-09-04, when the stylesheet and the script gained a digest of their
own bytes in their names: eighteen bytes on each of the 602 pages of this tree, nine in each of
the two asset links, and nothing else. It is the whole cost of the change, it is flat in the
number of pages rather than in what is on them, and it buys the property that a page and the
assets it names are always from one build.

6400 bytes heavier on 2026-09-05, when the count line started printing the touched units
carrying no text on either side as their own bucket: sixteen bytes on each of the two hundred
event cards on the index and on each of the two hundred event pages. The provision pages carry
no count line and did not move. Every event here reads zero in the new bucket, so what grew is
the sentence and not any count it states.

25 281 bytes heavier on 2026-09-05, later the same day, when the header bar gained its sixth
link, to the cross-act list of dates ahead: 39 bytes on the index, two directories down, and 42
on each of the two hundred event pages and the four hundred and one provision pages, which sit
one deeper and so pay three more for the relative path. It is flat in the number of pages rather
than in what is on them, no page gained anything below its header, and no measured figure moved
with it.

249 799 bytes heavier on 2026-09-18, when every page below home gained a masthead: a breadcrumb,
a caption naming the kind of page, and a heading of the page's own, with the header bar marking
the current section and renamed `Amending acts`. The index pays the 305 above. Each of the two
hundred version pages pays 458 to 470: a four-rung trail ending on the version's name, a caption
linking the act, and an H1 that is the version by its date in words inside `<time>` where it
was the act's name, less the date heading the card opening no longer repeats under it; the
spread is the length of a month's name. Each of the 401 provision pages pays 385 to 396: a
four-rung trail and a caption linking the act; a title the source gives joins the coordinate
in the H1 rather than taking a line of its own. No anchor or id moved and no measured figure
moved with it.

113 809 bytes heavier on 2026-09-18, when a version page gained a masthead of its own and a
version in a list became a card. The index gives back the 17 082 above. Each of the two hundred
version pages pays 429 to 654: the masthead holding `Made by` and the amending act's page, a
status sentence placing the version among the two hundred, a dates line in words, the tally and
its glossary link, the two identifiers with `v1` and `v2` named once, the pager at the top as
well as at the foot, each direction dated in words, and a `What changed` heading, less the
facts line, the count run-on and the mapping sentence at the foot, which now only says where the
entry is committed; the spread is where a version sits, the two ends of the history printing one
pager link and not two. Each of the 401 provision pages pays 2, its description counting
versions where it counted events. No anchor or id moved and no measured figure moved with it.

380 126 bytes heavier on 2026-09-18, later again, when one change started reading as the law's
words and the machine's in two registers and its kind became a tag. The index pays the 9 818
above. Each of the two hundred version pages pays 897 to 945, about 236 a change over four: the
heading leads with the coordinate and closes on the kind as a sentence-case tag with a comma
read aloud before it, where it opened on an uppercase pill; the characters moved out of it to a
facts line that says `characters` and `Applies from:`; the evidence's summary says it is text
from EUR-Lex, and its strip names both sides by role, this one dated, each code a small
identifier; and a version of four changes opens its text. Each of the 401 provision pages pays
264 or more, 181 506 between them: every step's heading is the version's name in words inside a
link to that version's page, where it was the clock and the ISO date, with its kind as a tag,
and the older steps' link out names EUR-Lex's text; the annex every event touches is two hundred
such steps, 27 237 of the total. These events are diff-only, so no register label, citation row
or key to `v1` and `v2` is printed here, and no change carries a difference between its sources.
No anchor or id moved and no measured figure moved with it.

12 630 bytes heavier on 2026-09-18, later again, when lists started naming things the way their
pages do. It is the index's 12 630 above and nothing else: the act page's index gained each
provision's title and names its versions by date, and no version page or provision page moved.
No anchor or id moved and no measured figure moved with it.

37 bytes heavier on 2026-09-18, later again: the index's 37 above and nothing else. The act
page's facts line dates the newest amendment inside `<time>`, and its index moved after the
timeline in the markup at no cost in bytes. No version here reaches the six changes that give
a version page its index, context bar and `↑ Index` links, so no version page moved. No anchor or
id moved and no measured figure moved with it.

41 538 bytes heavier on 2026-09-18, later again: 69 bytes on each of the 602 pages, the
disclaimer's EUR-Lex link gaining the outbound cue's class and its spoken words, and nothing
else. No anchor or id moved and no measured figure moved with it.

10 025 bytes heavier on 2026-09-19: 25 bytes on each of the 401 provision pages, whose H1 now
sets the provision's title in the same `<span class="ttl">` a change heading gives it, so the
sheet can set a title printed in capitals in small capitals wherever it appears. No title here
is in capitals and none of this corpus's annexes is titled only by its number, so no subject
was read from a text and no index, version page or measured figure moved.

83 928 bytes heavier on 2026-09-19, later the same day, when a version under the index threshold
started opening its masthead with a line naming its changes. The whole of it is that line on the
two hundred event pages, about 420 bytes each: `Changes:` and its four coordinates, each linked
to the block it names and followed by its title, inside `<nav class="changes-line">`. Every one
of its links lands on an id of its own page. `_HEAVIEST` does not move, its page being the
act's, and no anchor or id moved.

55 370 bytes heavier on 2026-09-19, later again, when every link arrow moved from a link's words
to the sheet: 28 bytes on each of the 1600 permalinks, which gained a `title` naming them as
their `aria-label` does; 9 on each of the 398 `Previous version` pager links and 7 on each of
the 398 `Next version` ones; 7 on each of the 399 older-step links on provision pages and the
201 links to what the tags mean; and the index's 2 from its description. No anchor or id moved
and no measured figure moved with it.

Unmoved on 2026-10-08, when every provision page gained its own feed in the head and a line
linking that feed and the CI example: this tree is built with no site URL, so no feed exists for
either to name and the page renders neither. It is a size pin over the act's pages, not a
published figure, and a build with a base pays about 320 bytes a provision page for the two.

75 244 bytes heavier on 2026-10-08, later the same day, when every page started pointing at the
API: 119 bytes on the index and 125 on each of the six hundred and one event and provision
pages, which sit a directory deeper and pay three bytes more for each of the two relative paths.
Each is the header bar's seventh link and the footer's one sentence; no page gained anything
else, since the doors themselves are printed only on home, About and `/api/`, none of which
this tree holds. No anchor or id moved and no measured figure moved with it.

710 746 bytes heavier on 2026-11-30, when every page's header gained the link to connect an AI
client and every page of this tree gained the card offering a reader questions to ask it: about
1180 bytes on each of the 602 pages, the link, the card, and the footer's sentence about the
script, which grew by 17 to say it also copies. No anchor moved, `ask-h` is the one new id, and
no measured figure moved with it.

16 420 bytes lighter on 2026-11-30, later the same day, when an inline card began keeping its
leading questions only while they fit one chip row (128 characters together) and the version
page's card moved after its list of changes: 151 of the 200 version pages dropped their second
question, 107 to 111 bytes each with its `li`; the other 49, whose two questions fit, and the
401 provision pages and the act page did not move. No anchor or id moved and no measured
figure moved with it.


52 970 bytes heavier on 2026-12-04, when every footer gained the links to the privacy and terms
pages: 88 bytes on each of 601 pages and 82 on the act's, at its depth. No anchor or id moved.

4400 bytes lighter on 2026-12-26, when an inserted provision's unknown application date began
saying that none was read: 11 bytes on each of the 400 lines that print the reason. No anchor or
id moved."""

_IDS: Final = re.compile(r'\sid="([^"]*)"')
_LINKS: Final = re.compile(r'href="([^"]*)"')

_logger = logging.getLogger(__name__)


def _run() -> EvalRun:
    return EvalRun.model_validate_json(latest_report(REPORTS).read_bytes())


def _template() -> Delta:
    """The toy corpus's one transition, parsed once and reshaped per event below."""
    adapter = ToyCorpusAdapter(observed_on=_FIRST_DETECTED)
    before = adapter.fetch_version(HOUSE_RULES, V1)
    after = adapter.fetch_version(HOUSE_RULES, V2)
    assert isinstance(before, ProvisionTree) and isinstance(after, ProvisionTree)
    return compute_delta(before, after)


def _relocate(change: Change, canonical: str) -> Change:
    """The same change at another coordinate. Only the location moves; the text stays the toy's."""
    provision = change.provision.model_copy(update={"location": ProvisionLocation.parse(canonical)})
    return change.model_copy(update={"provision": provision})


def _placed(changes: tuple[Change, ...], index: int) -> tuple[Change, ...]:
    """One event's changes, laid out to stress every way two anchors could come out equal.

    The first and third share one coordinate inside one event, which is the only input that
    makes `entry_anchors` emit its `-2` suffix. The second is a sub-provision coordinate, whose
    canonical string carries the spaces and the parentheses `location_slug` rewrites. The fourth
    keeps the toy's own annex, so one location is touched by every event and the index has to
    settle on a single target for it.
    """
    article = f"AR {index}"
    return (
        _relocate(changes[0], article),
        _relocate(changes[1], f"{article} PA 1 ALN 1 PTA (b)"),
        _relocate(changes[2], article),
        changes[3],
    )


def _entries() -> tuple[ChangelogEntry, ...]:
    """`_EVENTS` events on one act, each on its own version pair and its own detection date."""
    template = _template()
    return tuple(
        diff_only_entry(
            template.model_copy(
                update={
                    "from_version": VersionId(f"v{index}"),
                    "to_version": VersionId(f"v{index + 1}"),
                    "changes": _placed(template.changes, index),
                }
            ),
            detected_on=_FIRST_DETECTED + timedelta(days=index),
        )
        for index in range(1, _EVENTS + 1)
    )


def _pages(entries: tuple[ChangelogEntry, ...]) -> dict[str, str]:
    """The act's whole tree as the builder writes it: the index, the events, the provisions.

    Four hundred and one provision pages over these two hundred events: one per article, one
    per sub-coordinate, and the toy's own annex, which every event touches and which is
    therefore a two-hundred-step history.
    """
    site: SiteInputs = collect_site(
        generated_on=_FIRST_DETECTED, run=_run(), report=Path("r.json"), entries=entries
    )
    assert len(site.acts) == 1
    return act_pages(site, site.acts[0])


def _index_path(pages: dict[str, str]) -> str:
    (path,) = [name for name in pages if name.count("/") == 2]
    return path


def test_every_id_within_a_page_is_unique_and_the_tree_keeps_its_thousands() -> None:
    """The assertion the tree exists to carry: no fragment on any page is ambiguous.

    Two ids that match send one link to whichever the browser reaches first, and on these
    pages the links are the navigation. The total floor keeps the split honest: spreading the
    evidence over two hundred pages must not quietly shed the anchors it existed to hold.
    """
    pages = _pages(_entries())
    total = 0
    for path, rendered in pages.items():
        ids = _IDS.findall(rendered)
        duplicated = sorted({value for value in ids if ids.count(value) > 1})
        assert duplicated == [], path
        total += len(ids)
    assert total > 1000


def test_every_fragment_link_across_the_act_tree_resolves() -> None:
    """A link carrying a fragment lands on a page in this tree that holds that id.

    This is where a depth or prefix mistake between the index and two hundred event pages
    shows first: the sidebar's provision links and the cards' event links are cross-page now,
    and a counter or a climb computed differently on either side is a link into nothing.
    """
    pages = _pages(_entries())
    checked = 0
    for path, rendered in pages.items():
        base = posixpath.dirname(path)
        for href in _LINKS.findall(rendered):
            if "#" not in href or href.startswith("https://"):
                continue
            target, _, fragment = href.partition("#")
            landing = (
                path
                if not target
                else f"{posixpath.normpath(posixpath.join(base, target))}/index.html"
            )
            if not landing.startswith("acts/"):
                # The glossary link leaves the act's tree; `test_methodology.py` resolves it.
                continue
            assert landing in pages, f"{path}: {href}"
            assert f'id="{fragment}"' in pages[landing], f"{path}: {href}"
            checked += 1
    assert checked > _EVENTS, "the older steps of the provision histories outnumber the events"


def test_every_coordinate_link_on_an_event_page_lands_on_a_provision_page() -> None:
    """The one cross-page edge with no fragment to check it by, so it is checked by itself.

    A change heading's coordinate links `../<slug>/`, a sibling directory of the event page
    under the act. It is the same climb the older steps of a provision page make in the other
    direction, and a depth or slug mistake in either would be a link into nothing that no
    fragment check would see.
    """
    pages = _pages(_entries())
    checked = 0
    for path, rendered in pages.items():
        base = posixpath.dirname(path)
        for href in re.findall(r'<a class="loc" href="([^"]*)"', rendered):
            landing = f"{posixpath.normpath(posixpath.join(base, href))}/index.html"
            assert landing in pages, f"{path}: {href}"
            checked += 1
    assert checked == _EVENTS * 4, "one link per change block over two hundred event pages"


def test_the_repeated_coordinate_is_what_makes_the_suffix_appear() -> None:
    """Without this the uniqueness test could pass on input that never repeats a location, and
    the counter it is meant to cover would go unexercised.

    The repeat is read back positionally rather than by looking for a `-2` ending, because a
    first occurrence at `AR 2` ends that way too. That near miss is the anchor scheme's one
    documented soft spot, and it is why the suffix is never matched by shape here. Each anchor
    is asserted on the page that owns it, since no other page holds change anchors any more.
    """
    entries = _entries()
    pages = _pages(entries)
    seen: set[str] = set()
    for entry in entries:
        repeat = entry_anchors(
            entry.key, [emitted.change.location.canonical for emitted in entry.changes]
        )[2]
        assert repeat.endswith("-2")
        seen.add(repeat)
        (page,) = [rendered for path, rendered in pages.items() if f"/{entry.key}/" in path]
        assert f'id="{repeat}"' in page
    assert len(seen) == _EVENTS


def test_two_hundred_events_still_arrive_newest_first() -> None:
    """Dates differ by a day across the whole run, so a sort that fell back to insertion order
    or to the version string would show up here rather than on a three-entry page."""
    entries = _entries()
    pages = _pages(entries)
    index = pages[_index_path(pages)]
    newest = max(entries, key=lambda entry: entry.detected_on)
    oldest = min(entries, key=lambda entry: entry.detected_on)
    assert index.index(f'id="{newest.key}"') < index.index(f'id="{oldest.key}"')


def test_the_whole_act_tree_is_still_byte_stable() -> None:
    """Byte stability is a property of the whole tree, and a tree this size is where a set
    iteration or a dictionary order would be most likely to leak into the output."""
    entries = _entries()
    assert _pages(entries) == _pages(entries)


def test_the_tree_weight_is_a_reviewed_number() -> None:
    """The heaviest page and the total, both exact, both updated only on purpose.

    The heaviest page is the client cost of one event, which is what the split bought; the
    total is what catches that cost quietly migrating back onto the index. Regenerate both
    literals from the failure this test prints, and say why in a dated line here: the act page
    weighed 6.1 MB on the live site before the split, and nobody measured it growing.
    """
    pages = _pages(_entries())
    heaviest = max(pages.items(), key=lambda item: (len(item[1].encode()), item[0]))
    total = sum(len(rendered.encode()) for rendered in pages.values())
    _logger.info(
        "act tree: %d pages, %d bytes total, heaviest %s at %d bytes",
        len(pages),
        total,
        heaviest[0],
        len(heaviest[1].encode()),
    )
    assert (heaviest[0], len(heaviest[1].encode())) == _HEAVIEST, (
        f"the heaviest page is now {heaviest[0]} at {len(heaviest[1].encode())} bytes; "
        "if that is intended, update _HEAVIEST and say why"
    )
    assert total == _TOTAL_BYTES, (
        f"the tree now totals {total} bytes; if that is intended, update _TOTAL_BYTES and say why"
    )


_TABLE_EVENT: Final = 296_433
"""The event page carrying a change with 2,000 amended entries of eleven cells, in bytes.

Measured 2026-10-16, when event pages began showing a change's table entries, at 198 173. The
figure is what the 200-entry cap holds still: the first 50 entries open, the next 150 behind
one fold, both sides of each with its marked cell, and the remaining 1,800 as keys with their
identifiers. Without the cap the same page would carry ten times the rows.

Measured again 2026-10-17, when every number an entry carries began linking to its substance
page: each of the 2,000 entries' one CAS number is now a link, about 48 bytes each, and the
page gained the sentence above its first table and the search mount's `data-substances`.

1224 bytes heavier on 2026-11-30: the header's link to connect an AI client, the card under the
version's masthead offering a reader questions to ask it, and the footer's sentence about the
script, which grew by 17 to say it also copies. No row of the table moved.

108 bytes lighter on 2026-11-30, later the same day, when the card moved after the list of
changes and dropped its second question, which would have wrapped to a second chip row. No row
of the table moved.


88 bytes heavier on 2026-12-04, when every footer gained the links to the privacy and terms
pages. The cap's share of the page did not move.

11 bytes lighter on 2026-12-26: the one inserted provision's reason for its unknown application
date is a shorter sentence. No row of the table moved."""


def test_an_event_with_two_thousand_amended_entries_is_held_by_the_cap() -> None:
    """Rows stop at `LISTED` per kind and the rest are keys pointing at the change's file."""
    from toy_table_entries import amended, delta

    from emendrix.site_.entry_table import LISTED

    def row(key: str, last: str) -> tuple[str | None, ...]:
        return (key, *(f"{key} cell {column}" for column in range(1, 10)), last)

    changes = tuple(
        amended(f"k{index}", row(f"k{index}", "old value"), row(f"k{index}", "new value"))
        for index in range(1, 2001)
    )
    first, *rest = _entries()[:1]
    lead = first.changes[0]
    tabled = lead.change.model_copy(update={"table_entries": delta(*changes)})
    entry = first.model_copy(
        update={"changes": (lead.model_copy(update={"change": tabled}), *first.changes[1:])}
    )
    pages = _pages((entry, *rest))
    (path,) = [name for name in pages if f"/{entry.key}/" in name]
    page = pages[path]
    assert page.count("<tbody>") == LISTED
    assert "1800 more amended entries, by key only:" in page
    assert f'href="../../../api/v1/{entry.act_dir}/changes/{entry.key}.json"' in page
    assert len(page.encode()) == _TABLE_EVENT, f"the page weighs {len(page.encode())} bytes"
