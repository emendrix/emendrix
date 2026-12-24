"""One provision: its history, what an empty history means, and its verbatim text.

The act index lists only the provisions a change touched, so an empty history alone cannot tell
an unchanged provision from one the act does not have. When there is no row to give, one text
lookup with `max_chars=1` asks the search service whether the newest stored version has the
provision, and the answer is one of five states, each said in words: `changed`, `unchanged`,
`deleted` (that version's source marks it as deleted), `not_a_provision` (with the nearest stored
locations in document order) and `unchecked` (no service, or no answer from it). Units numbered
like the one asked (`AR 10a` beside `AR 10`) are listed in `related` by name, related by
numbering only and never merged into the rows; the existence check and both string rules are in
`history_checks.py`. `provision_text` asks the same service for one provision's text, a page at a
time.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.history_checks import HistoryState, RelatedUnit, candidates, guard, related
from emendrix_mcp.naming import Amending, amending_of
from emendrix_mcp.paging import Events, events_of
from emendrix_mcp.resolving import Resolved, notes, pass_on, resolve_act, resolve_location
from emendrix_mcp.rows import ChangeRow, Links, Window, event_refs, rows_of, window
from emendrix_mcp.search_client import Params, SearchClient
from emendrix_mcp.search_models import AUTHENTIC, ProvisionText
from emendrix_mcp.tools import NO_SERVICE
from emendrix_record.locations import within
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


class HistoryResult(BaseModel):
    """Every row of one provision, newest first, and what their absence means."""

    model_config = _FROZEN

    disclaimer: str = Field(default=DISCLAIMER, description="Not legal advice.")
    unavailable: tuple[str, ...] = Field(description="What could not be read, in words.")
    state: HistoryState = Field(
        description="`changed` when rows are given; with none, `unchanged` (the newest stored "
        "version has the provision), `deleted` (its source marks it deleted), "
        "`not_a_provision` (it has not) or `unchecked` (existence could not be checked)."
    )
    location: str = Field(description="The canonical location read, else the text as asked.")
    unit: str | None = Field(description="The top-level unit the rows are filed under.")
    window: Window | None = Field(description="What the record covers; null if unreadable.")
    rows: tuple[ChangeRow, ...] = Field(description="The provision's rows, newest first.")
    events: Events
    amending: Amending = {}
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
    near = related(index, links, unit)
    name = f"{asked} of {index.corpus}/{index.key}"
    unavailable: tuple[str, ...] = ()
    nearest: tuple[str, ...] = ()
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
        state, version, why = await guard(client, act_read.name, asked)
        if state == "unchanged":
            sentence = (
                f"{name} is in the newest stored version ({version}), and no recorded change "
                f"in the window touches it. {span.sentence}"
            )
        elif state == "deleted":
            sentence = f"{why}."
        elif state == "not_a_provision":
            nearest = candidates(index, links, asked)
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
    if near:
        listed = ", ".join(each.location for each in near)
        sentence += f" Related by numbering only, and not part of these rows: {listed}."
    amending, unnamed = amending_of(record, rows)
    return HistoryResult(
        unavailable=(*unavailable, *unnamed),
        state=state,
        location=asked,
        unit=unit,
        window=span,
        rows=rows,
        events=events_of(rows, event_refs(index, links)),
        amending=amending,
        related=near,
        candidates=nearest,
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
