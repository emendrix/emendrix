"""One provision: its history, what an empty history means, and its verbatim text.

The act index lists only the provisions a change touched, so an empty history alone cannot tell
an unchanged provision from one the act does not have. When there is no row to give, one text
lookup with `max_chars=1` asks the search service whether the newest stored version has the
provision, and the answer is one of four states, each said in words: `changed`, `unchanged`,
`not_a_provision` (with the nearest stored locations in document order) and `unchecked` (no
service, or no answer from it). Units numbered like the one asked (`AR 10a` beside `AR 10`) are
listed in `related` by name, related by numbering only and never merged into the rows.
`provision_text` asks the same service for one provision's text, a page at a time.
"""

from __future__ import annotations

import re
from bisect import bisect_left
from datetime import date
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.paging import Events, events_of
from emendrix_mcp.resolving import Resolved, notes, pass_on, resolve_act, resolve_location
from emendrix_mcp.rows import ChangeRow, Links, Window, event_refs, rows_of, window
from emendrix_mcp.search_client import Params, SearchClient
from emendrix_mcp.search_models import AUTHENTIC, ProvisionText
from emendrix_mcp.tools import NO_SERVICE
from emendrix_record.locations import within
from emendrix_record.models import ActIndex
from emendrix_record.ordering import location_key
from emendrix_record.reads import Unavailable
from emendrix_record.record import Record

__all__ = [
    "HistoryResult",
    "HistoryState",
    "RelatedUnit",
    "TextResult",
    "provision_history",
    "provision_text",
]

_FROZEN = ConfigDict(frozen=True)

HistoryState = Literal["changed", "unchanged", "not_a_provision", "unchecked"]

_CANDIDATES: Final = 5
_STEM: Final = re.compile(r"(\d+|[IVXLCDM]+)([a-z]*)")


class RelatedUnit(BaseModel):
    """A unit numbered like the one asked, with its newest recorded change."""

    model_config = _FROZEN

    location: str = Field(description="The unit's canonical location, as the index files it.")
    newest_version: str = Field(description="The version its newest recorded change produced.")
    change_type: str = Field(description="That change's type, as stored.")
    provision_url: str | None = Field(description="The unit's page from the catalogue.")


class HistoryResult(BaseModel):
    """Every row of one provision, newest first, and what their absence means."""

    model_config = _FROZEN

    disclaimer: str = Field(default=DISCLAIMER, description="Not legal advice.")
    unavailable: tuple[str, ...] = Field(description="What could not be read, in words.")
    state: HistoryState = Field(
        description="`changed` when rows are given; with none, `unchanged` (the newest stored "
        "version has the provision), `not_a_provision` (it has not) or `unchecked` (existence "
        "could not be checked)."
    )
    location: str = Field(description="The canonical location read, else the text as asked.")
    unit: str | None = Field(description="The top-level unit the rows are filed under.")
    window: Window | None = Field(description="What the record covers; null if unreadable.")
    rows: tuple[ChangeRow, ...] = Field(description="The provision's rows, newest first.")
    events: Events
    related: tuple[RelatedUnit, ...] = Field(
        description="Units numbered like the asked one, related by numbering only, not rows."
    )
    candidates: tuple[str, ...] = Field(
        description="For `not_a_provision`, the nearest stored locations in document order."
    )
    resolved: Resolved = ()
    sentence: str = Field(description="What the rows, or their absence, mean, in words.")


def _no_history(
    location: str, reasons: tuple[str, ...], resolved: tuple[str, ...]
) -> HistoryResult:
    return HistoryResult(
        unavailable=reasons,
        state="unchecked",
        location=location,
        unit=None,
        window=None,
        rows=(),
        events={},
        related=(),
        candidates=(),
        resolved=resolved,
        sentence=f"Nothing could be read, so nothing is said about {location}.",
    )


def _touches(row: ChangeRow, location: str) -> bool:
    parts = row.row.changed_within
    return not parts or any(within(part, location) for part in parts)


def _related(index: ActIndex, links: Links, unit: str) -> tuple[RelatedUnit, ...]:
    role, _, value = unit.partition(" ")
    asked = _STEM.fullmatch(value)
    if asked is None:
        return ()
    found: list[RelatedUnit] = []
    for location in sorted(index.provisions, key=location_key):
        other_role, _, other = location.partition(" ")
        stem = _STEM.fullmatch(other)
        filed = index.provisions[location]
        if location == unit or other_role != role or stem is None or not filed:
            continue
        if stem.group(1) == asked.group(1):
            newest = filed[0]
            found.append(
                RelatedUnit(
                    location=location,
                    newest_version=newest.version,
                    change_type=newest.change_type,
                    provision_url=links.provision(location)[0],
                )
            )
    return tuple(found)


def _candidates(index: ActIndex, links: Links, location: str) -> tuple[str, ...]:
    """The stored locations nearest `location` in document order, on either side."""
    stored = set(index.provisions) | set(links.listing.provisions if links.listing else ())
    pool = sorted(stored - {location}, key=location_key)
    at = bisect_left([location_key(each) for each in pool], location_key(location))
    left, right = at - 1, at
    chosen: list[str] = []
    while len(chosen) < _CANDIDATES and (left >= 0 or right < len(pool)):
        if right < len(pool) and (left < 0 or right - at <= at - 1 - left):
            chosen.append(pool[right])
            right += 1
        else:
            chosen.append(pool[left])
            left -= 1
    return tuple(sorted(chosen, key=location_key))


async def _guard(
    client: SearchClient | None, act: str, location: str
) -> tuple[HistoryState, str | None, str]:
    """`(state, version, why)`: whether the newest stored version of `act` has `location`."""
    if client is None:
        return "unchecked", None, NO_SERVICE
    found = await client.text({"act": act, "location": location, "max_chars": 1})
    if isinstance(found, Unavailable):
        return "unchecked", None, found.reason
    if found.page is not None:
        return "unchanged", found.version, ""
    why = "; ".join(found.unavailable) or "the search service returned no text"
    if found.corpus is not None and found.version is not None:
        return "not_a_provision", found.version, why
    return "unchecked", None, why


async def provision_history(
    record: Record, client: SearchClient | None, act: str, location: str
) -> HistoryResult:
    """Every recorded change to one provision of one act, newest first, or why there is none."""
    act_read = resolve_act(record, act)
    place = resolve_location(location)
    resolved = notes(act_read, place)
    if place.location is None or place.unit is None or act_read.key is None:
        return _no_history(location, (*act_read.unavailable, *place.unavailable), resolved)
    asked, unit = place.location, place.unit
    act_row = record.act_row(act_read.name)
    if isinstance(act_row, Unavailable):
        return _no_history(asked, (act_row.reason,), resolved)
    index = record.act(act_read.name)
    if isinstance(index, Unavailable):
        return _no_history(asked, (index.reason,), resolved)
    links = Links(record, index.corpus, index.key)
    filed = [row for row in rows_of(index, links) if row.location == unit]
    rows = tuple(row for row in filed if asked == unit or _touches(row, asked))
    span = window(act_row, index)
    related = _related(index, links, unit)
    name = f"{asked} of {index.corpus}/{index.key}"
    unavailable: tuple[str, ...] = ()
    candidates: tuple[str, ...] = ()
    state: HistoryState = "changed"
    if rows and asked == unit:
        sentence = (
            f"These are the recorded changes to {name}, newest first, complete for the window."
        )
    elif rows:
        sentence = (
            f"These are the recorded changes filed under {unit} whose `changed_within` touches "
            f"{asked}, with those that name no part (a whole insertion or deletion, or a change "
            "with no text), newest first, complete for the window."
        )
    else:
        state, version, why = await _guard(client, act_read.name, asked)
        if state == "unchanged":
            sentence = (
                f"{name} is in the newest stored version ({version}), and no recorded change "
                f"in the window touches it. {span.sentence}"
            )
        elif state == "not_a_provision":
            candidates = _candidates(index, links, asked)
            unavailable = (why,)
            sentence = (
                f"The newest stored version ({version}) of {index.corpus}/{index.key} has no "
                f"provision {asked}, so it has no history; `candidates` lists the nearest stored "
                "locations in document order."
            )
        else:
            unavailable = (f"whether {name} exists could not be checked: {why}",)
            sentence = (
                f"No change touching {name} is recorded in the window, and whether the act has "
                f"that provision could not be checked, so this does not say it exists unchanged. "
                f"{span.sentence}"
            )
    if related:
        listed = ", ".join(each.location for each in related)
        sentence += f" Related by numbering only, and not part of these rows: {listed}."
    return HistoryResult(
        unavailable=unavailable,
        state=state,
        location=asked,
        unit=unit,
        window=span,
        rows=rows,
        events=events_of(rows, event_refs(index, links)),
        related=related,
        candidates=candidates,
        resolved=resolved,
        sentence=sentence,
    )


class TextResult(ProvisionText):
    """One provision's text as the search service returns it, and how the request was read."""

    resolved: Resolved = ()


def _no_text(
    act: str, location: str, at: date | None, reasons: tuple[str, ...], resolved: tuple[str, ...]
) -> TextResult:
    return TextResult(
        corpus=None,
        act=act,
        location=location,
        version=None,
        version_date=None,
        asked_at=at,
        pending=False,
        heading=None,
        page=None,
        parts=(),
        authority_url="",
        page_url="",
        authentic=AUTHENTIC,
        unavailable=reasons,
        resolved=resolved,
    )


async def provision_text(
    client: SearchClient | None,
    record: Record,
    act: str,
    location: str,
    version: str | None = None,
    at: date | None = None,
    offset: int = 0,
    max_chars: int = 8000,
) -> TextResult:
    """One provision's verbatim text, one page of it, as the search service returns it."""
    act_read = pass_on(record, act)
    place = resolve_location(location)
    resolved = notes(act_read, place)
    if act_read.unavailable or place.location is None:
        reasons = (*act_read.unavailable, *place.unavailable)
        return _no_text(act, location, at, reasons, resolved)
    answer: ProvisionText | Unavailable = Unavailable(reason=NO_SERVICE)
    if client is not None:
        params: Params = {
            "act": act_read.name,
            "location": place.location,
            "version": version,
            "at": None if at is None else at.isoformat(),
            "offset": offset,
            "max_chars": max_chars,
        }
        answer = await client.text(params)
    if isinstance(answer, Unavailable):
        return _no_text(act_read.name, place.location, at, (answer.reason,), resolved)
    return TextResult(**dict(answer), resolved=resolved)
