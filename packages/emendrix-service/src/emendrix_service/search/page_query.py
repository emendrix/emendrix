"""The search page's parameters: read leniently from what a reader typed, and carried back.

A reader typed them, so a query is cut at the length the log keeps, an unreadable cursor starts
from the first result, an act or a sector the record does not list is no filter at all, and an
unreadable date is dropped and said so. Every navigation inside search is a GET form, never a
link, so each control that leads to another search carries the current parameters as hidden
fields, less the one it changes: a `Button` is that one form.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from emendrix_service.search.models import CHANGE_ORDERS, ChangeOrder
from emendrix_service.search.page_rows import date_words
from emendrix_service.search.query_urls import absolute
from emendrix_service.search.querylog import LOGGED_CHARS
from emendrix_service.search.routes_params import MAX_DIGITS
from emendrix_service.watch.views import ActView

__all__ = [
    "BAD_DATE",
    "NEWEST",
    "PAGE_PATH",
    "ActChoice",
    "Button",
    "Kind",
    "PageQuery",
    "act_choices",
    "act_label",
    "carried",
    "chips",
    "read_query",
    "refine_summary",
]

PAGE_PATH: Final = "/search"
BAD_DATE: Final = "The date was not read, so no date was applied. Write it as YYYY-MM-DD."
NEWEST: Final = "newest first"
"""How the newest-first order of changes is named in the summary, the header and its chip."""

Kind = Literal["provisions", "changes"]
Param = tuple[str, str]

_FROZEN = ConfigDict(frozen=True)


class PageQuery(BaseModel):
    """The page's parameters as read: what to search, and what could not be read."""

    model_config = _FROZEN

    q: str | None = Field(description="The query, whitespace collapsed; None when not given.")
    kind: Kind = Field(description="What to search.")
    act: str | None = Field(description="`corpus/key` of a listed act, else None.")
    sector: str | None = Field(default=None, description="A listed act's domain, else None.")
    since: date | None = Field(description="For changes: in force on or after this date.")
    order: ChangeOrder = Field(default="best", description="For changes: how they are listed.")
    cursor: int = Field(ge=0, description="The offset of the first result shown.")
    problems: tuple[str, ...] = Field(description="Sentences on what was not read.")


class ActChoice(BaseModel):
    """One act as the form's select and the named card offer it."""

    model_config = _FROZEN

    value: str = Field(description="`corpus/key`, the select's value.")
    label: str = Field(description="The act's label.")
    url: str = Field(description="The act's page, absolute.")
    long_name: str = Field(default="", description="The catalogue's long form, or ''.")
    domain: str = Field(default="", description="The act's sector, or ''.")

    @property
    def option(self) -> str:
        """The select's words: a one-word label (an abbreviation) followed by its long name."""
        if " " not in self.label and self.long_name and self.long_name != self.label:
            return f"{self.label} ({self.long_name})"
        return self.label


class Button(BaseModel):
    """One GET form to the page: hidden fields, then one submit button."""

    model_config = _FROZEN

    text: str = Field(description="The button's words.")
    params: tuple[Param, ...] = Field(description="The hidden fields, in order.")
    css: str = Field(default="secondary", description="The button's classes.")
    hidden_prefix: str = Field(default="", description="Words for a screen reader, before.")


def _query(value: str | None) -> str | None:
    collapsed = " ".join((value or "").split())[:LOGGED_CHARS].strip()
    return collapsed or None


def _cursor(value: str | None) -> int:
    found = (value or "").strip()
    if found.isascii() and found.isdigit() and len(found) <= MAX_DIGITS:
        return int(found)
    return 0


def _date(value: str | None) -> date | Literal[False] | None:
    found = (value or "").strip()
    if not found:
        return None
    try:
        return date.fromisoformat(found) if len(found) == 10 else False
    except ValueError:
        return False


def _order(value: str | None, kind: Kind) -> ChangeOrder:
    found = (value or "").strip()
    return next((order for order in CHANGE_ORDERS if order == found and kind == "changes"), "best")


def read_query(
    *,
    q: str | None,
    kind: str | None,
    act: str | None,
    since: str | None,
    cursor: str | None,
    acts: Iterable[ActChoice],
    sector: str | None = None,
    clear: str | None = None,
    order: str | None = None,
) -> PageQuery:
    """The parameters as the page uses them; `clear` set drops every filter and the order unread.

    An act not in `acts`, or a sector no act of `acts` belongs to, is no filter at all. The
    date and the order are read only for changes; an order not offered is the best match first.
    """
    searched: Kind = "changes" if (kind or "").strip() == "changes" else "provisions"
    if (clear or "").strip():
        act = sector = since = order = None
    listed = tuple(acts)
    named = (act or "").strip()
    domain = (sector or "").strip()
    after = _date(since) if searched == "changes" else None
    return PageQuery(
        q=_query(q),
        kind=searched,
        act=named if any(choice.value == named for choice in listed) else None,
        sector=domain if domain and any(choice.domain == domain for choice in listed) else None,
        since=after or None,
        order=_order(order, searched),
        cursor=_cursor(cursor),
        problems=(BAD_DATE,) if after is False else (),
    )


def act_choices(site_url: str, acts: Iterable[ActView]) -> tuple[ActChoice, ...]:
    """Every listed act, in the order given."""
    return tuple(
        ActChoice(
            value=f"{act.corpus}/{act.act_key}",
            label=act.label,
            url=absolute(site_url, act.url),
            long_name=act.long_name,
            domain=act.domain,
        )
        for act in acts
    )


def carried(query: PageQuery, **changed: str | None) -> tuple[Param, ...]:
    """The query's parameters as hidden fields, each in `changed` replaced (None: dropped).

    The cursor is never carried: a form that changes what is searched starts from the first
    result, and the pager names its own. The order is carried only when it is not the default.
    """
    values: dict[str, str | None] = {
        "q": query.q,
        "kind": query.kind,
        "act": query.act,
        "sector": query.sector,
        "since": query.since.isoformat() if query.since is not None else None,
        "order": query.order if query.order != "best" else None,
    }
    values.update(changed)
    if values.get("kind") == "provisions":
        values["since"] = values["order"] = None
    return tuple((name, value) for name, value in values.items() if value)


def act_label(query: PageQuery, acts: Iterable[ActChoice]) -> str | None:
    """The label of the act the query is limited to, if any."""
    return next((choice.label for choice in acts if choice.value == query.act), None)


def chips(query: PageQuery, acts: Iterable[ActChoice]) -> tuple[Button, ...]:
    """One button per filter applied, each submitting every other parameter unchanged."""
    found: list[Button] = []
    label = act_label(query, acts)
    if label is not None:
        found.append(_chip(f"in {label}", carried(query, act=None)))
    if query.sector is not None:
        found.append(_chip(f"in the sector {query.sector}", carried(query, sector=None)))
    if query.since is not None:
        found.append(_chip(f"since {date_words(query.since)}", carried(query, since=None)))
    if query.order == "newest":
        found.append(_chip(NEWEST, carried(query, order=None), prefix="Remove the order "))
    return tuple(found)


def _chip(text: str, params: tuple[Param, ...], prefix: str = "Remove the filter ") -> Button:
    return Button(text=text, params=params, css="chip", hidden_prefix=prefix)


def refine_summary(query: PageQuery, acts: Iterable[ActChoice]) -> str:
    """The filters and order in force, in words: `every act · any date · newest first`."""
    parts = [act_label(query, acts) or "every act"]
    if query.sector is not None:
        parts.append(query.sector)
    if query.kind == "changes":
        parts.append("any date" if query.since is None else f"since {date_words(query.since)}")
    if query.order == "newest":
        parts.append(NEWEST)
    return " · ".join(parts)
