"""`/connect/`'s check, its example questions and its "what your AI receives" panel.

Where the page can show the server's address, the questions open with a check: the home page's
roster question, what a working connection returns, and a closed disclosure of four remedies
that restate the panels' own last steps. The expectation names no count, because the acts the
record lists and the acts this build holds need not agree.

Every question is a fixed template filled with names the site already prints: an act's
`ActSite.label`, an amending instrument's `short` name, a provision's `human` form, a
substance's scheme word and value. Nothing is chosen for its meaning. The first "what changed"
question names the act of the newest entry and the second the instrument that made it, in the
words the instrument's own page asks; an entry with no known instrument gives way to the act of
the next entry with a different act. The provision pair names the newest entry's first change;
the "where the sources differ" question names the first act, in key order, holding a change
whose sources differ, because asking it of an act where they agree everywhere gets the answer
"nowhere"; the substance question names the first substance in sorted order. A question whose
data the build does not hold is left out, and a group left with none is not drawn.

Every question names Emendrix once, so an AI with the server connected looks there rather than
answering from memory, and its chip copies exactly the words it shows. No chip names a tool: a
reader asks in words, and the tools are listed on `/api/`, which "For developers" links.

The panel shows records, never an answer a model wrote: the three newest changes across the
record, each linked to its block on its version page by the anchor every other page uses.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Final

from emendrix.output import ChangelogEntry
from emendrix.site_.amending import amenders, by_words
from emendrix.site_.ask_questions import the
from emendrix.site_.clocks import version_name
from emendrix.site_.inputs import ActSite, SiteInputs
from emendrix.site_.markup import Html, escape, inline, join
from emendrix.site_.pages.connect_prose import (
    HELP,
    HELP_SUMMARY,
    RECEIVES_CALL,
    RECEIVES_CAPTION,
    RECEIVES_FOOT,
    RECEIVES_QUESTION,
    VERIFY_EXPECT,
    VERIFY_HEADING,
    VERIFY_QUESTION,
)
from emendrix.site_.substance_words import scheme_word
from emendrix.site_.tags import kind_tag
from emendrix.site_.urls import entry_anchors, event_href

__all__ = ["asks", "receives", "verify"]

_GROUPS: Final = (
    ("asks-changed", "What changed"),
    ("asks-one", "One provision"),
    ("asks-look", "Look things up"),
)

_AGREE: Final = {3: "three sources agree", 2: "two sources agree"}


def _q(question: str) -> str:
    return f'<q class="ask-q" data-copy>{escape(question)}</q>'


def _chip(question: str) -> Html:
    return Html(f"<li>{_q(question)}</li>")


def _since(act: ActSite) -> Html:
    return _chip(f"What changed in {the(act)} in the last three months, according to Emendrix?")


def _changed(site: SiteInputs) -> list[Html]:
    if not site.recent:
        return []
    act, entry = site.recent[0]
    made = amenders(site.amending, entry)
    if made:
        short = made[0].short
        return [
            _since(act),
            _chip(
                f"Which provisions did {short} change, and in which acts, according to Emendrix?"
            ),
        ]
    other = next((later for later, _ in site.recent if later.slug != act.slug), None)
    return [_since(act)] + ([_since(other)] if other is not None else [])


def _provision(site: SiteInputs) -> list[Html]:
    found = next(((act, entry) for act, entry in site.recent if entry.changes), None)
    if found is None:
        return []
    act, entry = found
    change = entry.changes[0].change
    unit = f"{act.label} {act.label_of(change.location, entry.to_version)}"
    chips = [_chip(f"Show me the history of {unit} on Emendrix.")]
    if change.after is not None:
        chips.append(_chip(f"Show me the current text of {unit} on Emendrix."))
    return chips


def _look(site: SiteInputs) -> list[Html]:
    chips: list[Html] = []
    held = sorted(site.acts, key=lambda act: act.act.key)
    differs = next(
        (
            act
            for act in held
            if any(emitted.change.disputed for entry in act.entries for emitted in entry.changes)
        ),
        None,
    )
    if differs is not None:
        chips.append(_chip(f"Where do Emendrix's sources differ on {the(differs)}?"))
    if site.substances.substances:
        first = site.substances.substances[0]
        number = f"{scheme_word(first.scheme)} {first.value}"
        chips.append(_chip(f"Where does EU law that Emendrix watches list {number}?"))
    return chips


def verify(endpoint: str) -> Html:
    """The check a reader runs first, and what to try when it comes back without the record."""
    tips = join((Html(f"<li>{inline(tip.format(endpoint=endpoint))}</li>") for tip in HELP), "")
    return Html(
        f'<section class="verify" aria-labelledby="verify">'
        f'<h3 id="verify">{escape(VERIFY_HEADING)}</h3>'
        f'<p class="verify-q">{_q(VERIFY_QUESTION)}</p>'
        f'<p class="verify-expect">{escape(VERIFY_EXPECT)}</p>'
        f'<details class="cx-help"><summary>{escape(HELP_SUMMARY)}</summary>'
        f"<ul>{tips}</ul></details></section>"
    )


def asks(site: SiteInputs, endpoint: str | None) -> list[Html]:
    """The heading, the check where the address is known, and up to three groups of two chips;
    a group with no question is dropped."""
    groups = zip(_GROUPS, (_changed(site), _provision(site), _look(site)), strict=True)
    sections = [
        Html(
            f'<section aria-labelledby="{anchor}"><h3 id="{anchor}">{escape(name)}</h3>'
            f"<ul>{join(chips, '')}</ul></section>"
        )
        for (anchor, name), chips in groups
        if chips
    ]
    return [
        Html('<h2 id="ask">Then ask it something</h2>'),
        *([verify(endpoint)] if endpoint else []),
        Html(f'<div class="asks">{join(sections, "")}</div>'),
    ]


def _newest(site: SiteInputs) -> Iterator[tuple[ActSite, ChangelogEntry, int, str]]:
    """Every change across the record, newest entry first, each with its version-page anchor."""
    for act, entry in site.recent:
        anchors = entry_anchors(entry.key, [e.change.location.canonical for e in entry.changes])
        for index, anchor in enumerate(anchors):
            yield act, entry, index, anchor


def _row(site: SiteInputs, root: str, found: tuple[ActSite, ChangelogEntry, int, str]) -> Html:
    act, entry, index, anchor = found
    change = entry.changes[index].change
    href = escape(f"{root}{event_href(act.slug, entry.key)}#{anchor}")
    made = by_words(amenders(site.amending, entry))
    sources = (
        "sources differ"
        if change.disputed
        else _AGREE.get(len(change.signals.observed_by), "one source names it")
    )
    facts = " · ".join(
        part for part in (version_name(entry), f"made {made}" if made else "", sources) if part
    )
    return Html(
        f'<li><a class="rx-what" href="{href}">{escape(act.label)} · '
        f"{escape(act.label_of(change.location, entry.to_version))}</a>"
        f'<span class="rx-facts">{escape(facts)}</span>'
        f"{kind_tag(change.change_type)}</li>"
    )


def receives(site: SiteInputs, root: str) -> list[Html]:
    """The figure of the three newest changes, or nothing where the record holds none."""
    rows = [_row(site, root, found) for _, found in zip(range(3), _newest(site), strict=False)]
    if not rows:
        return []
    return [
        Html('<h2 id="receives">What your AI receives</h2>'),
        Html('<figure class="receives">'),
        Html(f"<figcaption><b>Records, not an answer.</b> {escape(RECEIVES_CAPTION)}</figcaption>"),
        Html(f'<p class="rx-q"><span>{escape(RECEIVES_QUESTION)}</span></p>'),
        Html(f'<p class="rx-call">{inline(RECEIVES_CALL)}</p>'),
        Html(f'<ul class="rx-rows">{join(rows, "")}</ul>'),
        Html(f'<p class="rx-foot">{escape(RECEIVES_FOOT)}</p>'),
        Html("</figure>"),
    ]
