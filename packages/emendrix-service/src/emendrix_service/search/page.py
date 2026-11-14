"""What the `/search` page shows, built from what the query engine answered: pure, no request.

The page reads its parameters leniently, because a reader typed them: a query is cut at the
length the log keeps, an unreadable cursor starts from the first result, an unreadable date is
dropped and said so. Each result becomes a card with its label and act, the word for why it
matched, the history the record holds and two links, its Emendrix page and the authority's text.
No card or door links a search address; only "next results" does, and the page is `noindex`.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from typing import Final, Literal
from urllib.parse import urlencode

from pydantic import BaseModel, ConfigDict, Field

from emendrix_service.search.models import ChangeHit, Match, ProvisionHit, SearchAnswer
from emendrix_service.search.query_urls import absolute
from emendrix_service.search.querylog import LOGGED_CHARS
from emendrix_service.search.routes_params import MAX_DIGITS
from emendrix_service.watch.logic import sort_provisions
from emendrix_service.watch.views import ActView, ProvisionView

__all__ = [
    "BAD_DATE",
    "EXAMPLES",
    "KEYWORD_ONLY",
    "PAGE_PATH",
    "ActChoice",
    "Card",
    "Example",
    "PageQuery",
    "act_choices",
    "change_card",
    "examples",
    "history_line",
    "match_word",
    "next_href",
    "page_context",
    "provision_card",
    "read_query",
    "resolved_line",
]

PAGE_PATH: Final = "/search"
EXAMPLES: Final = 3
EXAMPLE_CHARS: Final = 80
"""An example query longer than this is cut at a word, so a button stays one line on a phone."""

KEYWORD_ONLY: Final = (
    "Keyword results only: the wording-similarity half of search did not answer, so these "
    "results rest on the words of your query alone."
)
BAD_DATE: Final = "The date was not read, so no date was applied. Write it as YYYY-MM-DD."

Kind = Literal["provisions", "changes"]

_FROZEN = ConfigDict(frozen=True)

_MATCH_WORDS: Final[Mapping[Match, str]] = {
    "exact": "exact",
    "keyword": "keyword",
    "similar": "similar",
    "keyword+similar": "keyword and similar",
}


class PageQuery(BaseModel):
    """The page's parameters as read: what to search, and what could not be read."""

    model_config = _FROZEN

    q: str | None = Field(description="The query, whitespace collapsed; None when not given.")
    kind: Kind = Field(description="What to search.")
    act: str | None = Field(description="`corpus/key` of a listed act, else None.")
    since: date | None = Field(description="For changes: in force on or after this date.")
    cursor: int = Field(ge=0, description="The offset of the first result shown.")
    problems: tuple[str, ...] = Field(description="Sentences on what was not read.")


class ActChoice(BaseModel):
    """One act as the form's select and the act list offer it."""

    model_config = _FROZEN

    value: str = Field(description="`corpus/key`, the select's value.")
    label: str = Field(description="The act's label.")
    url: str = Field(description="The act's page, absolute.")


class Example(BaseModel):
    """One example query: the first heading of one act, searched in that act."""

    model_config = _FROZEN

    q: str = Field(description="The query.")
    act: str = Field(description="`corpus/key` of the act it is searched in.")
    act_label: str = Field(description="That act's label.")


class Card(BaseModel):
    """One result as the page shows it."""

    model_config = _FROZEN

    title: str = Field(description="`Article 10(9), MDR`: the label, then the act.")
    heading: str | None = Field(description="The provision's heading, if any.")
    excerpt: str = Field(description="The engine's excerpt, at most 300 characters.")
    match: str = Field(description="Why it matched, in words.")
    similarity_note: str | None = Field(description="Present on a similarity match only.")
    history: str = Field(description="What the record holds of the provision's or change's past.")
    page_url: str = Field(description="The Emendrix page: provision, change or act.")
    page_text: str = Field(description="The words of that link.")
    authority_url: str = Field(description="The authority's text; '' when unknown.")
    disputed: bool = Field(description="Whether the record marks a change disputed.")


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


def read_query(
    *,
    q: str | None,
    kind: str | None,
    act: str | None,
    since: str | None,
    cursor: str | None,
    acts: Iterable[ActChoice],
) -> PageQuery:
    """The parameters as the page uses them; an act not in `acts` is no filter at all."""
    searched: Kind = "changes" if (kind or "").strip() == "changes" else "provisions"
    named = (act or "").strip()
    after = _date(since) if searched == "changes" else None
    return PageQuery(
        q=_query(q),
        kind=searched,
        act=named if any(choice.value == named for choice in acts) else None,
        since=after or None,
        cursor=_cursor(cursor),
        problems=(BAD_DATE,) if after is False else (),
    )


def act_choices(site_url: str, acts: Iterable[ActView]) -> tuple[ActChoice, ...]:
    """Every listed act, in the order given."""
    return tuple(
        ActChoice(
            value=f"{act.corpus}/{act.act_key}", label=act.label, url=absolute(site_url, act.url)
        )
        for act in acts
    )


def _cut(text: str) -> str:
    collapsed = " ".join(text.split())
    if len(collapsed) <= EXAMPLE_CHARS:
        return collapsed
    return collapsed[:EXAMPLE_CHARS].rsplit(" ", 1)[0]


def examples(
    acts: Sequence[ActView], provisions: Mapping[tuple[str, str], list[ProvisionView]]
) -> tuple[Example, ...]:
    """The first heading of each of the first acts that have one, acts in the order given and
    provisions in canonical order, so the same record always gives the same examples."""
    found: list[Example] = []
    for act in acts:
        rows = sort_provisions(provisions.get((act.corpus, act.act_key), []))
        heading = next((row.heading for row in rows if row.heading and row.heading.strip()), None)
        if heading is not None:
            value = f"{act.corpus}/{act.act_key}"
            found.append(Example(q=_cut(heading), act=value, act_label=act.label))
        if len(found) == EXAMPLES:
            break
    return tuple(found)


def match_word(match: Match) -> str:
    """`keyword+similar` as `keyword and similar`; the others as they are."""
    return _MATCH_WORDS[match]


def history_line(hit: ProvisionHit) -> str:
    """`changed 3 times, last 2025-01-10`, or that nothing has changed since the first version.

    The date is the version's own when the newest change produced the version the result was
    read from; another version is named by its identifier, since no date for it is at hand.
    """
    if hit.changes == 0:
        return "not changed since the first stored version"
    times = "once" if hit.changes == 1 else f"{hit.changes} times"
    if hit.last_changed is None:
        return f"changed {times}"
    if hit.last_changed == hit.version and hit.version_date is not None:
        return f"changed {times}, last {hit.version_date.isoformat()}"
    return f"changed {times}, last in version {hit.last_changed}"


def provision_card(hit: ProvisionHit) -> Card:
    """One provision found."""
    return Card(
        title=f"{hit.label}, {hit.act_label}",
        heading=hit.heading,
        excerpt=hit.excerpt,
        match=match_word(hit.match),
        similarity_note=hit.similarity_note,
        history=history_line(hit),
        page_url=hit.page_url,
        page_text="Its history on Emendrix",
        authority_url=hit.authority_url,
        disputed=False,
    )


def change_card(hit: ChangeHit) -> Card:
    """One recorded change found."""
    when = hit.in_force.isoformat() if hit.in_force is not None else "on a date not recorded"
    return Card(
        title=f"{hit.label}, {hit.act_label}",
        heading=None,
        excerpt=hit.excerpt,
        match=match_word(hit.match),
        similarity_note=hit.similarity_note,
        history=f"a change in version {hit.version}, in force {when}",
        page_url=hit.page_url,
        page_text="The change on Emendrix",
        authority_url=hit.authority_url,
        disputed=hit.disputed,
    )


def next_href(query: PageQuery, cursor: str) -> str:
    """The page's own address for the next results: the one search address the page links."""
    params: list[tuple[str, str]] = [("q", query.q or ""), ("kind", query.kind)]
    if query.act is not None:
        params.append(("act", query.act))
    if query.since is not None:
        params.append(("since", query.since.isoformat()))
    params.append(("cursor", cursor))
    return f"{PAGE_PATH}?{urlencode(params)}"


def resolved_line(answer: SearchAnswer[ProvisionHit] | SearchAnswer[ChangeHit]) -> str | None:
    """What the query named outright, in one sentence, when it named something."""
    named = answer.resolved
    if named is None:
        return None
    if named.kind == "provision" and named.label and named.act_label:
        return f"Your query names {named.label} of {named.act_label}; it is listed first."
    if named.kind == "act" and named.act_label:
        return f"Your query names {named.act_label}; its results are listed first."
    if named.kind == "identifier" and named.identifier:
        return f"Your query names {named.identifier}; what lists it is listed first."
    return None


def page_context(
    query: PageQuery,
    answer: SearchAnswer[ProvisionHit] | SearchAnswer[ChangeHit] | None,
    acts: Sequence[ActChoice],
    found_examples: Sequence[Example],
) -> dict[str, object]:
    """Everything the page template reads."""
    cards: tuple[Card, ...] = ()
    if answer is not None:
        cards = tuple(
            provision_card(hit) if isinstance(hit, ProvisionHit) else change_card(hit)
            for hit in answer.results
        )
    following = answer.next_cursor if answer is not None else None
    return {
        "query": query,
        "acts": tuple(acts),
        "examples": tuple(found_examples),
        "searched": answer is not None,
        "cards": cards,
        "keyword_only": answer is not None and answer.mode == "keyword-only",
        "keyword_only_line": KEYWORD_ONLY,
        "resolved_line": resolved_line(answer) if answer is not None else None,
        "next_href": next_href(query, following) if following is not None else None,
        "page_path": PAGE_PATH,
    }
