"""One result as a row of the search page: what it names, the law's words, and its dated facts.

A row names its object the way the page it opens does: the act as a caption in the page type's
shape, the label and heading as the site writes them, the excerpt in the law's own words with
the query's words marked, and one line of facts in dates, never in version identifiers. A tag
appears only where it tells the reader something the row does not: a similarity match, a change
the sources differ on, and a change's kind. `exact`, `keyword` and `keyword+similar` carry none.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Final, Literal

from markupsafe import Markup, escape
from pydantic import BaseModel, ConfigDict, Field

from emendrix_service.search.models import ChangeHit, ProvisionHit
from emendrix_service.search.twins import TwinIndex, UnitKey

__all__ = [
    "DIFFER_TAG",
    "KIND_WORDS",
    "NO_AUTHORITY_LINE",
    "SIMILAR_TAG",
    "Row",
    "Tag",
    "TwinLine",
    "change_facts",
    "change_row",
    "date_words",
    "excerpt_markup",
    "group_twins",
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
CHANGE_LINK: Final = "The change on Emendrix, with its redline"

Tag = tuple[str, str]
"""A tag's classes and its words."""


class TwinLine(BaseModel):
    """A textually similar unit grouped under a higher-ranked row: its label, act and page."""

    model_config = ConfigDict(frozen=True)

    label: str = Field(description="The location as the site writes it.")
    caption: str = Field(description="The act's label.")
    page_url: str = Field(description="The Emendrix page it links.")
    facts: str = Field(default="", description="A change's in-force date; '' for a provision.")


class Row(BaseModel):
    """One result as the page shows it; `excerpt_html` is built from escaped slices only."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    kind: Literal["provision", "change"] = Field(description="What was found.")
    caption: str = Field(description="The act's label.")
    caption_shape: Literal["provision", "change"] = Field(description="The caption's shape.")
    label: str = Field(description="The location as the site writes it.")
    heading: str | None = Field(description="The heading, if any.")
    heading_caps: bool = Field(description="Whether the heading is all capitals.")
    excerpt_html: Markup = Field(description="The excerpt, escaped, with `<mark>` on the words.")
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
    twins: tuple[TwinLine, ...] = Field(default=(), description="Textually similar units grouped.")


def date_words(day: date) -> str:
    """`11 March 2023`, as every page of the site writes a date in prose."""
    return f"{day.day} {_MONTHS[day.month - 1]} {day.year}"


def excerpt_markup(excerpt: str, marks: Sequence[tuple[int, int]]) -> Markup:
    """`excerpt` escaped, each mark's span wrapped in `<mark>`.

    Marks are code-point offsets into the plain text, so each slice is escaped on its own and
    only the tags are written unescaped; a mark out of order or out of range is skipped.
    """
    parts: list[str] = []
    at = 0
    for start, end in marks:
        if start < at or end <= start or end > len(excerpt):
            continue
        parts.append(str(escape(excerpt[at:start])))
        parts.append(f"<mark>{escape(excerpt[start:end])}</mark>")
        at = end
    parts.append(str(escape(excerpt[at:])))
    return Markup("".join(parts))


def _caps(heading: str | None) -> bool:
    return heading is not None and heading.isupper()


def _plain(text: str) -> str:
    return " ".join(text.split()).casefold()


def _shown_heading(label: str, heading: str | None) -> str | None:
    """`heading`, unless it only repeats `label` (case and spacing aside, `Art.` as `Article`)."""
    if heading is None:
        return None
    said = _plain(heading)
    plain = _plain(label)
    spelled = "article " + plain.removeprefix("art. ") if plain.startswith("art. ") else plain
    return None if said in (plain, spelled) else heading


def provision_facts(hit: ProvisionHit) -> tuple[str, ...]:
    """How often the unit changed and, when the version read is the newest change's, its date.

    Another version is not dated: no date for it is at hand, and its identifier is not shown.
    """
    if hit.changes == 0:
        return ("Not changed since the first stored version",)
    times = "Changed once" if hit.changes == 1 else f"Changed {hit.changes} times"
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


def provision_row(hit: ProvisionHit) -> Row:
    """One provision found."""
    heading = _shown_heading(hit.label, hit.heading)
    return Row(
        kind="provision",
        caption=hit.act_label,
        caption_shape="provision",
        label=hit.label,
        heading=heading,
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
    )


def change_row(hit: ChangeHit) -> Row:
    """One recorded change found."""
    heading = _shown_heading(hit.label, hit.heading)
    return Row(
        kind="change",
        caption=hit.act_label,
        caption_shape="change",
        label=hit.label,
        heading=heading,
        heading_caps=_caps(heading),
        excerpt_html=excerpt_markup(hit.excerpt, hit.marks),
        facts=change_facts(hit),
        kind_tag=_kind_tag(hit.change_type),
        tags=(SIMILAR_TAG,) if hit.match == "similar" else (),
        fact_tags=(DIFFER_TAG,) if hit.disputed else (),
        page_url=hit.page_url,
        page_text=CHANGE_LINK,
        authority_url=hit.authority_url,
        unit_key=(hit.corpus, hit.act, hit.location),
        unit=hit.unit,
    )


def row_for(hit: ProvisionHit | ChangeHit) -> Row:
    """The row of either kind of result."""
    return provision_row(hit) if isinstance(hit, ProvisionHit) else change_row(hit)


def _pairable(row: Row) -> UnitKey | None:
    """The unit a row stands for: a provision on its unit's own node, or a change's unit."""
    if row.kind == "provision" and not row.whole_unit:
        return None
    if not row.unit:
        return None
    return (row.unit_key[0], row.unit_key[1], row.unit)


def group_twins(rows: Sequence[Row], index: TwinIndex) -> tuple[Row, ...]:
    """`rows` with each twin of an earlier row moved under that row, the rest in rank order.

    The maps pair units, by `(corpus, act, unit)`, so a provision row is compared only when it
    is on its unit's own node, and a change row by the unit it changed: its line then says the
    two changed units are textually similar, never that the two changes are. A change joins only
    a change and a provision only a provision, and a row joins the highest-ranked row it is a
    twin of that is itself listed, so no line names a pair the maps do not hold.
    """
    kept: list[Row] = []
    listed: dict[tuple[str, str, str, str], int] = {}
    for row in rows:
        unit = _pairable(row)
        host = None
        if unit is not None:
            hosts = [
                listed[(row.kind, *twin)] for twin in index.of(unit) if (row.kind, *twin) in listed
            ]
            host = min(hosts) if hosts else None
        if host is None:
            if unit is not None:
                listed.setdefault((row.kind, *unit), len(kept))
            kept.append(row)
            continue
        facts = " · ".join(row.facts) if row.kind == "change" else ""
        line = TwinLine(label=row.label, caption=row.caption, page_url=row.page_url, facts=facts)
        kept[host] = kept[host].model_copy(update={"twins": (*kept[host].twins, line)})
    return tuple(kept)
