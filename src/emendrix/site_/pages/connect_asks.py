"""`/connect/`'s example questions and its "what your AI receives" panel, from the build.

Every question is a fixed template filled with names the site already prints: an act's
`ActSite.label`, a provision's `human` form, a substance's scheme word and value. Nothing is
chosen for its meaning. The two "what changed" questions name the acts of the two newest
entries with different acts; the provision pair names the newest entry's first change; the
"where the sources differ" question names the first act, in key order, holding a change whose
sources differ, because asking it of an act where they agree everywhere gets the answer
"nowhere"; the substance question names the first substance in sorted order. A question whose
data the build does not hold is left out, and a group left with none is not drawn.

Every question names Emendrix once, so an AI with the server connected looks there rather than
answering from memory, and its chip copies exactly the words it shows. Each chip names the tool
it leads to, except the question about where sources differ: that tool's name carries a word
the site's own text never uses, and the question says what the tool does.

The panel shows records, never an answer a model wrote: the three newest changes across the
record, each linked to its block on its version page by the anchor every other page uses.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Final

from emendrix.output import ChangelogEntry
from emendrix.site_.amending import amenders, by_words
from emendrix.site_.clocks import version_name
from emendrix.site_.inputs import ActSite, SiteInputs
from emendrix.site_.markup import Html, escape, inline, join
from emendrix.site_.pages.connect_prose import (
    RECEIVES_CALL,
    RECEIVES_CAPTION,
    RECEIVES_FOOT,
    RECEIVES_QUESTION,
)
from emendrix.site_.substance_words import scheme_word
from emendrix.site_.tags import kind_tag
from emendrix.site_.urls import entry_anchors, event_href

__all__ = ["asks", "receives"]

_GROUPS: Final = (
    ("asks-changed", "What changed"),
    ("asks-one", "One provision"),
    ("asks-look", "Look things up"),
)

_AGREE: Final = {3: "three sources agree", 2: "two sources agree"}


def _the(act: ActSite) -> str:
    """`the AI Act`, or the bare key where the watchlist gives the act no name."""
    return act.label if act.label == act.act.key else f"the {act.label}"


def _chip(question: str, tool: str | None) -> Html:
    leads = f'<small class="ask-tool">leads to <code>{escape(tool)}</code></small>' if tool else ""
    return Html(f'<li><q class="ask-q" data-copy>{escape(question)}</q>{leads}</li>')


def _changed(site: SiteInputs) -> list[Html]:
    acts: dict[str, ActSite] = {}
    for act, _ in site.recent:
        acts.setdefault(act.slug, act)
    return [
        _chip(
            f"What changed in {_the(act)} in the last three months, according to Emendrix?",
            "changes_since",
        )
        for act in list(acts.values())[:2]
    ]


def _provision(site: SiteInputs) -> list[Html]:
    found = next(((act, entry) for act, entry in site.recent if entry.changes), None)
    if found is None:
        return []
    act, entry = found
    change = entry.changes[0].change
    unit = f"{act.label} {change.location.human}"
    chips = [_chip(f"Show me the history of {unit} on Emendrix.", "provision_history")]
    if change.after is not None:
        chips.append(_chip(f"Show me the current text of {unit} on Emendrix.", "provision_text"))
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
        chips.append(_chip(f"Where do Emendrix's sources differ on {_the(differs)}?", None))
    if site.substances.substances:
        first = site.substances.substances[0]
        number = f"{scheme_word(first.scheme)} {first.value}"
        chips.append(
            _chip(f"Where does EU law that Emendrix watches list {number}?", "find_substance")
        )
    return chips


def asks(site: SiteInputs) -> list[Html]:
    """The heading and up to three groups of two chips; a group with no question is dropped."""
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
        f'{escape(change.location.human)}</a><span class="rx-facts">{escape(facts)}</span>'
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
