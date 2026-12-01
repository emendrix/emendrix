"""One result as a row of the search page: what it names, the law's words, and its dated facts.

A row names its object the way the page it opens does: the act as its caption, in the act's
colour and square, the label and heading as the site writes them with the query's words marked,
the law's own words (a change's as a redline fragment when the answer carries one), and one line
of facts and links in dates, never in version identifiers. A tag appears only where it tells the
reader something the row does not: a similarity match, a change the sources differ on, and a
change's kind. `exact`, `keyword` and `keyword+similar` carry none.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Final, Literal

from markupsafe import Markup
from pydantic import BaseModel, ConfigDict, Field

from emendrix_service.search.models import ChangeHit, ProvisionHit
from emendrix_service.search.page_marks import excerpt_markup, heading_markup, redline_markup

__all__ = [
    "CHANGE_LINK",
    "DIFFER_TAG",
    "KIND_WORDS",
    "MAX_STRIP",
    "NO_AUTHORITY_LINE",
    "SIMILAR_TAG",
    "WHY_LINE",
    "Row",
    "Tag",
    "TwinLine",
    "change_facts",
    "change_row",
    "date_words",
    "provision_facts",
    "provision_row",
    "row_for",
]

_MONTHS: Final = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)

KIND_WORDS: Final[Mapping[str, str]] = {
    "INSERTED": "Inserted",
    "MODIFIED": "Modified",
    "DELETED": "Deleted",
    "RENUMBERED": "Renumbered",
    "DEFERRED": "Deferred",
}
"""The change types the site's sheet draws a kind tag for, with the word each tag carries."""

SIMILAR_TAG: Final = ("tag tag--similar", "≈ similar")
DIFFER_TAG: Final = ("tag tag--differ", "sources differ")
NO_AUTHORITY_LINE: Final = "No EUR-Lex address is known for it"
CHANGE_LINK: Final = "Full redline"
WHY_LINE: Final = "Your words are in this change's explanation or further into its text."
"""Under a change listed for its words when nothing the row shows carries a mark."""
MAX_STRIP: Final = 6
"""The most versions a provision row's history strip draws."""
_WORDS_MATCHES: Final = frozenset({"keyword", "keyword+similar"})
_NUMBER: Final = re.compile(r"\d+(?:\.\d+)*")
_NUMBERED: Final = re.compile(r"[.)]\s+(?=\S)")

Tag = tuple[str, str]
"""A tag's classes and its words."""
Span = tuple[int, int]


class TwinLine(BaseModel):
    """A row gathered under a higher-ranked one: its label, act, page and facts.

    Either another change to the same unit or a textually similar unit.
    """

    model_config = ConfigDict(frozen=True)

    label: str = Field(description="The location as the site writes it.")
    caption: str = Field(description="The act's label.")
    page_url: str = Field(description="The Emendrix page it links.")
    facts: str = Field(default="", description="A change's facts; '' for a provision.")


class Row(BaseModel):
    """One result as the page shows it; every `Markup` is built from escaped slices only."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    kind: Literal["provision", "change"] = Field(description="What was found.")
    caption: str = Field(description="The act's label.")
    label: str = Field(description="The location as the site writes it.")
    heading: str | None = Field(description="The heading as shown, if any.")
    heading_html: Markup = Field(default=Markup(""), description="That heading, marked.")
    heading_caps: bool = Field(description="Whether the heading is all capitals.")
    excerpt_html: Markup = Field(description="The excerpt or redline, escaped and marked.")
    redline: bool = Field(default=False, description="Whether the excerpt is a redline fragment.")
    facts: tuple[str, ...] = Field(description="Short dated phrases, joined by the template.")
    kind_tag: Tag | None = Field(description="A change's kind, beside the act's name.")
    tags: tuple[Tag, ...] = Field(description="The match's tag, at the caption's end.")
    fact_tags: tuple[Tag, ...] = Field(description="Provenance tags, on the facts line.")
    page_url: str = Field(description="The Emendrix page the heading links.")
    page_text: str = Field(description="Words of a second link to that page; '' for none.")
    authority_url: str = Field(description="The authority's text; '' when unknown.")
    unit_key: tuple[str, str, str] = Field(description="`(corpus, act, location)`.")
    whole_unit: bool = Field(default=False, description="A provision hit on its unit's own node.")
    unit: str = Field(default="", description="The top-level unit; '' when not known.")
    strip: int = Field(default=0, ge=0, description="Dots the history strip draws; 0 for none.")
    why: str = Field(default="", description="Where the words matched, when nothing shows it.")
    also: tuple[TwinLine, ...] = Field(default=(), description="The unit's other changes listed.")
    twins: tuple[TwinLine, ...] = Field(default=(), description="Textually similar units grouped.")


def date_words(day: date) -> str:
    """`11 March 2023`, as every page of the site writes a date in prose."""
    return f"{day.day} {_MONTHS[day.month - 1]} {day.year}"


def _caps(heading: str | None) -> bool:
    return heading is not None and heading.isupper()


def _plain(text: str) -> str:
    return " ".join(text.split()).casefold()


def _shown_heading(label: str, heading: str | None) -> tuple[str | None, int]:
    """`heading` as shown, and how many of its leading characters were dropped.

    None when it only repeats `label` (case and spacing aside, `Art.` as `Article`). A heading
    that opens with the label's last number, `4.5.5. Clinical evaluation assessment` under
    `Annex VII section 4.5.5`, is shown without it.
    """
    if heading is None:
        return None, 0
    said = _plain(heading)
    plain = _plain(label)
    spelled = "article " + plain.removeprefix("art. ") if plain.startswith("art. ") else plain
    if said in (plain, spelled):
        return None, 0
    last = label.split()[-1] if label.split() else ""
    if _NUMBER.fullmatch(last) and heading.startswith(last):
        rest = _NUMBERED.match(heading, len(last))
        if rest is not None:
            return heading[rest.end() :], rest.end()
    return heading, 0


def _heading_html(heading: str | None, dropped: int, marks: Sequence[Span]) -> Markup:
    """The shown heading, marked; marks inside a dropped number are dropped with it."""
    if heading is None:
        return Markup("")
    shifted = [(start - dropped, end - dropped) for start, end in marks if start >= dropped]
    return heading_markup(heading, shifted)


def _in_words(days: Sequence[date]) -> str:
    named = [date_words(day) for day in days]
    return named[0] if len(named) == 1 else f"{', '.join(named[:-1])} and {named[-1]}"


def provision_facts(hit: ProvisionHit) -> tuple[str, ...]:
    """How often the unit changed and, in dates, the versions those changes produced.

    The count is the record's count of changes, never the number of dates: a version with no
    recorded date is left out of `change_dates`. With no dates at all, the version read is dated
    only when it is the newest change's, and another version's identifier is never shown.
    """
    if hit.changes == 0 and not hit.change_dates:
        return ("Not changed since the first stored version",)
    times = {0: "Changed", 1: "Changed once"}.get(hit.changes, f"Changed {hit.changes} times")
    days = hit.change_dates
    if len(days) > 3:
        return (f"{times}, first in force {date_words(days[0])}, last {date_words(days[-1])}",)
    if days:
        return (f"{times}, in force {_in_words(days)}",)
    if hit.last_changed is not None and hit.last_changed == hit.version and hit.version_date:
        return (times, f"last in force {date_words(hit.version_date)}")
    return (times,)


def change_facts(hit: ChangeHit) -> tuple[str, ...]:
    """When the change entered into force, or that the record holds no such date."""
    if hit.in_force is None:
        return ("In-force date not recorded",)
    return (f"In force {date_words(hit.in_force)}",)


def _kind_tag(kind: str) -> Tag | None:
    word = KIND_WORDS.get(kind)
    return None if word is None else (f"tag tag--kind-{kind.lower()}", word)


def _why(hit: ChangeHit, heading_html: Markup) -> str:
    """The why line, for a words match whose row shows no mark at all."""
    if hit.match not in _WORDS_MATCHES or "<mark>" in heading_html:
        return ""
    shown = hit.redline_marks if hit.redline else hit.marks
    return "" if shown else WHY_LINE


def provision_row(hit: ProvisionHit) -> Row:
    """One provision found."""
    heading, dropped = _shown_heading(hit.label, hit.heading)
    return Row(
        kind="provision",
        caption=hit.act_label,
        label=hit.label,
        heading=heading,
        heading_html=_heading_html(heading, dropped, ()),
        heading_caps=_caps(heading),
        excerpt_html=excerpt_markup(hit.excerpt, hit.marks),
        facts=provision_facts(hit),
        kind_tag=None,
        tags=(SIMILAR_TAG,) if hit.match == "similar" else (),
        fact_tags=(DIFFER_TAG,) if hit.disputed else (),
        page_url=hit.page_url,
        page_text="",
        authority_url=hit.authority_url,
        unit_key=(hit.corpus, hit.act, hit.location),
        whole_unit=hit.location == hit.unit,
        unit=hit.unit,
        strip=min(len(hit.change_dates), MAX_STRIP),
    )


def change_row(hit: ChangeHit) -> Row:
    """One recorded change found: its redline fragment when the answer carries one."""
    heading, dropped = _shown_heading(hit.label, hit.heading)
    heading_html = _heading_html(heading, dropped, hit.heading_marks)
    if hit.redline:
        excerpt = redline_markup(hit.redline, hit.redline_marks)
    else:
        excerpt = excerpt_markup(hit.excerpt, hit.marks)
    return Row(
        kind="change",
        caption=hit.act_label,
        label=hit.label,
        heading=heading,
        heading_html=heading_html,
        heading_caps=_caps(heading),
        excerpt_html=excerpt,
        redline=bool(hit.redline),
        facts=change_facts(hit),
        kind_tag=_kind_tag(hit.change_type),
        tags=(SIMILAR_TAG,) if hit.match == "similar" else (),
        fact_tags=(DIFFER_TAG,) if hit.disputed else (),
        page_url=hit.page_url,
        page_text=CHANGE_LINK,
        authority_url=hit.authority_url,
        unit_key=(hit.corpus, hit.act, hit.location),
        unit=hit.unit,
        why=_why(hit, heading_html),
    )


def row_for(hit: ProvisionHit | ChangeHit) -> Row:
    """The row of either kind of result."""
    return provision_row(hit) if isinstance(hit, ProvisionHit) else change_row(hit)
