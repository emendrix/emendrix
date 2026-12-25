"""One provision, whole: every event that touched it, newest first, with what each one did.

The reader's fourth object, and the one the pipeline's own shape hides. An event page answers
"what did this consolidation change?", which is the question the loop is built around; a reader
arrives instead with "what has Annex XVII done over time?", and until this page existed the
site could only answer that by reading every event of the act and looking for one coordinate in
each. The history is `site_.history`'s inversion of the same committed changes; nothing on this
page is knowledge the event pages do not already hold.

**The newest step's verbatim text is here in full, and every older step links to the block that
holds its own.** That is the whole shape of the page and it is a weight decision, measured
rather than assumed: one committed change carries 4.1 million characters of before-and-after
text, and one coordinate is touched by as many as 47 events (counted 2026-09-03 over the 369
committed events). A page that repeated the evidence per step would multiply the largest page
on the site by its own history. A reader who arrived from a search for the provision wants the
current text, which is the newest step's, so that one is open; the rest are one link away, on
the event page that has always held them, at the anchor that page already publishes.

The step ids **are** those anchors. Nothing new is minted, so a link that worked on the event
page works here, a coordinate an event touched twice is two steps with two distinct ids, and
the pages can be read against each other without either side running its own counter.

The provision's own title is the newest step's, printed verbatim beside the coordinate in the
page's heading where one says more than the coordinate already does: the stored `heading`, or
for an annex titled only by its number, the subject its own newest text opens with. A heading
can change with the text, and the earlier ones are visible in the diffs on the event pages;
showing one title here and saying which step it belongs to is the honest reading, where a list
of every title a provision has ever had would be a second history nobody asked for.
"""

from __future__ import annotations

from emendrix.output.json_out import payload_for
from emendrix.site_.amending import amenders, made_by
from emendrix.site_.api_files import API_ROOT
from emendrix.site_.ask import ask_card
from emendrix.site_.ask_questions import provision_ask
from emendrix.site_.attribution import UNATTRIBUTED_LABEL, unattributed
from emendrix.site_.chrome import page
from emendrix.site_.clocks import version_heading
from emendrix.site_.diffview import summary_words
from emendrix.site_.dispute import SHAPE_CLASS, dispute_shape
from emendrix.site_.entry_table import entry_table, moved_rows
from emendrix.site_.feeds import feed_path, feed_title
from emendrix.site_.history import ProvisionHistory, ProvisionStep
from emendrix.site_.identity import masthead
from emendrix.site_.inputs import ActSite, SiteInputs
from emendrix.site_.magnitude import magnitude_html
from emendrix.site_.markup import Html, count, escape, join
from emendrix.site_.outbound import external
from emendrix.site_.pages.prose import (
    applies_line,
    dates_line,
    differ_note,
    edit_lines,
    permalink,
    prose,
)
from emendrix.site_.pages.texts import RenderedText
from emendrix.site_.provision_feeds import provision_feed_path, provision_feed_title
from emendrix.site_.seo import provision_json_ld
from emendrix.site_.subject import is_capitals, provision_title
from emendrix.site_.tags import SPOKEN_COMMA, kind_tag
from emendrix.site_.titles import SUFFIX
from emendrix.site_.trail import provision_trail
from emendrix.site_.twin_note import twin_line
from emendrix.site_.urls import provision_href, up
from emendrix.site_.watch_links import watch_href

__all__ = ["render_provision_page"]

_DEPTH = 3
"""`acts/<slug>/<provision>/index.html`: every internal link on this page climbs three levels.

A literal for the reason `pages/event.py` carries one: the page's own path needs an act and a
location to exist, and it is the same number as `depth_of(provision_href(slug, canonical))` for
any pair, which `test_urls.py` pins.
"""

_OLDER = "Text from EUR-Lex, on this version's page"
"""The older step's one link. It promises the block, not a page, because that is where it lands."""


def _header(act: ActSite, history: ProvisionHistory) -> list[Html]:
    """The coordinate and its subject, the act it belongs to, and how much history there is.

    The H1 is the coordinate in its human form, `Annex XVII` rather than `AN XVII`, because
    that is what a reader types and what the act's own text calls it; the canonical string is
    in the address. The caption names the page a provision history and links the act, since
    the page below is entirely about one of that act's parts.

    The provision's own title joins the H1, `Annex II · SUBSTANCES OR PRODUCTS CAUSING
    ALLERGIES OR INTOLERANCES`, only where `subject.provision_title` finds one that says more
    than the coordinate: the Formex title of an annex is often the words `ANNEX IX`, and
    `Annex IX · ANNEX IX` reads as a rendering accident. An annex so titled may take its
    subject from its own text. The title is printed character for character, and one with no
    lower-case letter is marked for the sheet to set in small capitals.
    """
    events = len({step.entry.key for step in history.steps})
    facts = [
        escape(act.headline),
        Html(f"<code>{escape(act.act.key)}</code>"),
        Html('<a href="../">every version of this act</a>'),
    ]
    if act.eurlex_url:
        facts.append(external(act.eurlex_url, "on EUR-Lex"))
    named = act.label_of(history.location, history.version)
    title = provision_title(history.steps[0].change)
    subject = escape(named)
    if title is not None:
        caps = " ttl--caps" if is_capitals(title) else ""
        subject = Html(f'{subject} · <span class="ttl{caps}">{escape(title)}</span>')
    caption = Html(f'Provision history · <a href="../">{escape(act.label)}</a>')
    trail = provision_trail(act, history.location, history.version)
    return [
        *masthead("provision", trail, _DEPTH, caption, subject),
        Html(f'<p class="facts">{join(facts, " · ")}</p>'),
        Html(
            f'<p class="facts">{escape(count(len(history.steps), "change"))} recorded across '
            f"{escape(count(events, 'version'))}, newest first.</p>"
        ),
    ]


def _follow(site: SiteInputs, act: ActSite, history: ProvisionHistory) -> list[Html]:
    """The provision's feed and the CI example that watches it, or nothing without a site URL,
    since no feed is written then and the example has no address to fetch. A build that links
    an account service adds the way to watch it by email."""
    if not site.site_url:
        return []
    root = up(_DEPTH)
    canonical = history.location.canonical
    feed = escape(root + provision_feed_path(act, canonical))
    watch = (
        f' · <a href="{escape(watch_href(root, act, canonical))}">Watch this provision</a>'
        if site.accounts
        else ""
    )
    return [
        Html(
            f'<p class="facts"><a href="{feed}">Follow this provision (Atom)</a> · '
            f'<a href="{escape(root)}api/#watch-in-ci">Watch it from CI</a>{watch}</p>'
        )
    ]


def _step(site: SiteInputs, step: ProvisionStep, text: RenderedText | None) -> list[Html]:
    """One event's change to this provision: when, by what, what it says, and the evidence.

    The heading is the version, named by its date and clock and linked to its own page, then
    the change type as a tag; the instrument follows, linked to its own page, because the reader
    scanning a provision's history is asking which instrument did each thing. An event that
    names none says so with the label the rest of the site uses for that class, in place of the
    instrument line, rather than with the sentence behind it: on a page of many steps that
    sentence would be repeated per step, and it is one link away on each event's own page.

    `text` is the evidence for the newest step and `None` for every other one. The newest opens
    its `<details>`, because a reader arriving from a search for this provision wants the
    current text visible; an older step links the block on the event page that holds its own.
    The newest step also carries the entry table its event page shows, above the text, for the
    same reason; an older step's table is on its event page.

    The heading carries how much moved only where the evidence is on this page, for the same
    reason: the count is measured on a rendered comparison, and an older step's comparison is
    rendered on the event page, which is where that step's count is printed.

    Where the sources differ, the step carries the shape as a class and states it with the same
    tag and note a version page gives the same change, so the two pages grade it alike. The
    dates line sits under the applies line, in the order and for the reason a change block on
    the event page carries the two.

    The heading closes with the same permalink a change block carries on its event page, and
    on the same anchor, so one change can be handed to somebody from either view of it.
    """
    entry = step.entry
    change = step.change
    magnitude = Html(f" {magnitude_html(text)}") if text is not None else Html("")
    graded = f" {SHAPE_CLASS[dispute_shape(change.signals)]}" if change.disputed else ""
    lines = [
        Html(f'<article class="chg step{graded}" id="{escape(step.anchor)}">'),
        Html(
            f'<h2><a href="../{escape(entry.key)}/">{version_heading(entry)}</a>{SPOKEN_COMMA} '
            f"{kind_tag(change.change_type)}{magnitude}{permalink(step.anchor)}</h2>"
        ),
    ]
    acts = amenders(site.amending, entry)
    lines.extend(made_by(acts, up(_DEPTH), verb="Amended by"))
    if not acts and unattributed(entry):
        lines.append(Html(f'<p class="amending">{escape(UNATTRIBUTED_LABEL)}</p>'))
    lines.append(applies_line(change, up(_DEPTH)))
    dates = dates_line(change)
    if dates is not None:
        lines.append(dates)
    if change.disputed:
        lines.extend(differ_note(change.signals, up(_DEPTH)))
    lines.extend(edit_lines(change))
    lines.extend(prose(entry.changes[step.index], entry))
    if text is None:
        lines.append(
            Html(
                f'<p class="small"><a class="go" '
                f'href="../{escape(entry.key)}/#{escape(step.anchor)}">'
                f"{escape(_OLDER)}</a></p>"
            )
        )
    else:
        rows = f"{up(_DEPTH)}{API_ROOT}{payload_for(entry.act, entry.to_version)}"
        links = site.substances.links(up(_DEPTH))
        lines.extend(entry_table(change.table_entries, rows, links, counted=not moved_rows(change)))
        lines.extend(
            (
                Html(f"<details open><summary>{escape(summary_words(change))}</summary>"),
                text.html,
                Html("</details>"),
            )
        )
    lines.append(Html("</article>"))
    return lines


def render_provision_page(
    site: SiteInputs, act: ActSite, history: ProvisionHistory, texts: tuple[RenderedText, ...]
) -> Html:
    """One provision's complete page. Deterministic: same inputs, same bytes, no clock.

    `texts` is the evidence blocks of the newest step's own entry, the tuple the builder
    computed for that event's page, and the newest step's position in it says which one to
    show. No other step's block is rendered here, which is what keeps this page's weight a
    function of one change rather than of the whole history.
    """
    newest = history.steps[0]
    steps: list[Html] = []
    for position, step in enumerate(history.steps):
        steps.extend(_step(site, step, texts[newest.index] if position == 0 else None))
    twins = twin_line(site, act, history.location.canonical, up(_DEPTH))
    card = ask_card(up(_DEPTH), *provision_ask(act, history, twinned=bool(twins)))
    body = join((*_header(act, history), *twins, *_follow(site, act, history), card, *steps), "\n")
    named = act.label_of(history.location, history.version)
    events = len({step.entry.key for step in history.steps})
    title = f"{act.label} {named}: every consolidated version and what changed{SUFFIX}"
    description = (
        f"{named} of {act.headline}: {count(len(history.steps), 'change')} across "
        f"{count(events, 'version')}, newest first, with the verbatim text of the newest change "
        "and a link to every earlier one."
    )
    return page(
        title=title,
        description=description,
        body=body,
        path=provision_href(act.slug, history.location.canonical),
        chrome=site.chrome,
        section="acts/",
        # The provision's own feed leads: it is what a reader on this page subscribes to, and a
        # feed reader offered several takes the first. The act's and the global feed follow.
        feeds=(
            (
                provision_feed_path(act, history.location.canonical),
                provision_feed_title(act, history),
            ),
            (feed_path(act), feed_title(act)),
            (feed_path(None), feed_title(None)),
        ),
        structured=(
            provision_json_ld(
                site, act, history.location, history.version, title=title, description=description
            )
            if site.site_url
            else None
        ),
    )
