"""What the search page offers beside the list: the named card and what to try instead.

When a query names something outright, the page answers it in a card above the list: the
provision it named, lifted out of the list; the act it named, which the list is then limited
to; the substance number it named; or the sentence saying the version searched holds no such
provision, or that it was deleted. "Try instead" offers buttons that each change one thing about
the search that found nothing. The example searches are `page_doors`'.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Final, Literal

from markupsafe import Markup
from pydantic import BaseModel, ConfigDict, Field

from emendrix_record.locations import site_label
from emendrix_record.references import unit_of
from emendrix_service.search.deleted import deleted_opening
from emendrix_service.search.models import ChangeHit, ProvisionHit, Resolved, SearchAnswer
from emendrix_service.search.page_query import ActChoice, Button, PageQuery, carried
from emendrix_service.search.page_rows import Row
from emendrix_service.search.query_urls import absolute

__all__ = [
    "MISSING_NOTE",
    "Named",
    "named_card",
    "try_instead",
    "unread_line",
]

MISSING_NOTE: Final = "the version searched holds no "
"""How the engine's note opens when the query named a provision the version does not hold."""
UNREAD_NOTE: Final = "Read as "
"""How the engine's note opens when part of a provision reference was not read."""

Variant = Literal["provision", "act", "substance", "missing"]


class Named(BaseModel):
    """The card answering what the query named, above the list."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    variant: Variant = Field(description="What was named, or `missing`.")
    caption: str = Field(description="The card's caption.")
    title: str = Field(description="The h2's main words.")
    heading: str | None = Field(default=None, description="A provision's heading.")
    heading_caps: bool = Field(default=False, description="Whether it is all capitals.")
    excerpt_html: Markup | None = Field(default=None, description="The law's words, marked.")
    text: str = Field(default="", description="One plain sentence or name under the title.")
    facts: tuple[str, ...] = Field(default=(), description="Dated phrases.")
    link_url: str = Field(default="", description="The page the card opens; '' for none.")
    link_text: str = Field(default="", description="That link's words.")
    authority_url: str = Field(default="", description="The authority's text; '' for none.")
    button: Button | None = Field(default=None, description="A search the card offers.")
    after: str = Field(default="", description="A line under the card.")


def _provision_card(query: PageQuery, row: Row, *, more: bool) -> Named:
    rest = f" Other matches for \u201c{query.q}\u201d follow." if more else ""
    return Named(
        variant="provision",
        caption=f"Provision · {row.caption}",
        title=row.label,
        heading=row.heading,
        heading_caps=row.heading_caps,
        excerpt_html=row.excerpt_html or None,
        facts=row.facts,
        link_url=row.page_url,
        link_text="Open its history",
        authority_url=row.authority_url,
        after=f"Your query named this provision.{rest}",
    )


def _changes_card(named: Resolved) -> Named:
    return Named(
        variant="provision",
        caption=f"Provision \u00b7 {named.act_label}",
        title=named.label or "",
        text="The changes the record holds to it are listed first.",
    )


def _act_card(named: Resolved, acts: Iterable[ActChoice]) -> Named | None:
    value = f"{named.corpus}/{named.act}"
    choice = next((choice for choice in acts if choice.value == value), None)
    if choice is None:
        return None
    longer = choice.long_name if choice.long_name and choice.long_name != choice.label else ""
    return Named(
        variant="act",
        caption="Act",
        title=choice.label,
        text=longer,
        link_url=choice.url,
        link_text="Open the act",
        after="Your query named this act, so the results below are limited to it.",
    )


def _substance_card(named: Resolved, site_url: str) -> Named | None:
    scheme, _, value = (named.identifier or "").partition(":")
    if not scheme or not value:
        return None
    number = f"{scheme.upper()} {value}"
    return Named(
        variant="substance",
        caption="Substance number",
        title=number,
        text=f"Changes whose tables list {number}.",
        link_url=absolute(site_url, f"substances/{scheme}-{value}/"),
        link_text="Open its page",
    )


def _missing_note(answer: SearchAnswer[ProvisionHit] | SearchAnswer[ChangeHit]) -> str | None:
    """The engine's sentence on a named provision the version searched does not hold."""
    named = answer.resolved
    openings = [MISSING_NOTE]
    if named is not None and named.location is not None:
        openings.append(deleted_opening(site_label(unit_of(named.location))))
    return next((note for note in answer.notes if note.startswith(tuple(openings))), None)


def _missing_card(query: PageQuery, note: str) -> Named:
    every = None
    if query.act is not None:
        every = Button(text="Search every act", params=carried(query, act=None))
    return Named(
        variant="missing",
        caption="Not found" if note.startswith(MISSING_NOTE) else "Deleted",
        title=f"{note[0].upper()}{note[1:]}.",
        button=every,
    )


def _is_named(hit: ProvisionHit | ChangeHit, named: Resolved) -> bool:
    return (
        isinstance(hit, ProvisionHit)
        and hit.match == "exact"
        and (hit.corpus, hit.act, hit.location) == (named.corpus, named.act, named.location)
    )


def named_card(
    query: PageQuery,
    answer: SearchAnswer[ProvisionHit] | SearchAnswer[ChangeHit],
    rows: Sequence[Row],
    acts: Iterable[ActChoice],
    site_url: str,
) -> tuple[Named | None, tuple[Row, ...]]:
    """The card for what the query named, on the first page only, and the rows left to list.

    A named provision found is lifted out of the rows; everything else stays listed.
    """
    named = answer.resolved
    missing = _missing_note(answer)
    if query.cursor != 0:
        return None, tuple(rows)
    if missing is not None:
        return _missing_card(query, missing), tuple(rows)
    if named is None:
        return None, tuple(rows)
    if named.kind == "provision":
        first = answer.results[0] if answer.results else None
        if first is not None and rows and _is_named(first, named):
            return _provision_card(query, rows[0], more=len(rows) > 1), tuple(rows[1:])
        if first is not None and first.match == "exact" and named.label and named.act_label:
            return _changes_card(named), tuple(rows)
        return None, tuple(rows)
    if named.kind == "act":
        return _act_card(named, acts), tuple(rows)
    return _substance_card(named, site_url), tuple(rows)


def unread_line(answer: SearchAnswer[ProvisionHit] | SearchAnswer[ChangeHit]) -> str | None:
    """The engine's sentence on what of a reference was not read, when it left one."""
    return next((note for note in answer.notes if note.startswith(UNREAD_NOTE)), None)


def try_instead(query: PageQuery) -> tuple[Button, ...]:
    """Up to three searches that each change one thing about one that found nothing."""
    other = "provisions" if query.kind == "changes" else "changes"
    found = [Button(text=f"Search {other.capitalize()} instead", params=carried(query, kind=other))]
    if query.act is not None:
        found.append(Button(text="Search every act", params=carried(query, act=None)))
    if query.sector is not None:
        found.append(Button(text="Search every sector", params=carried(query, sector=None)))
    if query.since is not None:
        found.append(Button(text="Drop the date", params=carried(query, since=None)))
    return tuple(found[:3])
