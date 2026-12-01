"""What the `/search` page shows, built from what the query engine answered: pure, no request.

The page is an answer page: one box, the scope switch and the filters on one row, then the card
for what the query named, a header counting the best results, the rows, a pager and, when a row
needs it, what a similarity match or a textually similar unit means. When the query's words
matched nothing, the "Nothing matched" card comes first and the similarity rows follow as the
nearest by meaning, never as the best. Every navigation inside it is a GET form button, so the
page links no search address at all, and it is `noindex` besides. The parameters, rows, groups,
cards and examples are read and built in `page_query`, `page_rows`, `page_groups`, `page_ways`
and `page_doors`; this module puts one page together.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from emendrix_service.search.models import SIMILARITY_NOTE, ChangeHit, ProvisionHit, SearchAnswer
from emendrix_service.search.page_doors import Door, Sector
from emendrix_service.search.page_groups import group_twins, group_units
from emendrix_service.search.page_query import (
    BAD_DATE,
    NEWEST,
    PAGE_PATH,
    ActChoice,
    PageQuery,
    act_choices,
    act_label,
    carried,
    chips,
    read_query,
    refine_summary,
)
from emendrix_service.search.page_rows import SIMILAR_TAG, Row, date_words, row_for
from emendrix_service.search.page_ways import Named, named_card, try_instead, unread_line
from emendrix_service.search.query import DEFAULT_LIMIT
from emendrix_service.search.twins import TwinIndex

__all__ = [
    "BAD_DATE",
    "CHANGE_TWIN_LINE",
    "KEYWORD_ONLY",
    "NEAREST_HEADER",
    "PAGE_PATH",
    "SIMILAR_LINE",
    "TWIN_LINE",
    "ActChoice",
    "PageQuery",
    "Pager",
    "act_choices",
    "nothing_line",
    "page_context",
    "pager",
    "read_query",
    "results_header",
]

Answer = SearchAnswer[ProvisionHit] | SearchAnswer[ChangeHit]

KEYWORD_ONLY: Final = (
    "Similar-wording search is unavailable right now, so these results match your words only."
)
SIMILAR_LINE: Final = f"A result marked ≈ similar is a {SIMILARITY_NOTE}."
"""The one sentence on similarity, at the foot of the results."""
TWIN_LINE: Final = (
    "\u201cTextually similar\u201d means two acts' provisions share most of their words; it says "
    "nothing about whether they mean the same."
)
"""Said beside the similarity sentence when a row has a textually similar unit under it."""
CHANGE_TWIN_LINE: Final = "Under a change, it pairs the two units, not the two changes."
"""Said after the twin sentence when a change row has a textually similar unit under it."""
NEAREST_HEADER: Final = "Nearest by meaning, may be unrelated"
"""The header over the rows of an answer whose words matched nothing."""


class Pager(BaseModel):
    """The pager: where this page sits in the results kept, and the forms either side."""

    model_config = ConfigDict(frozen=True)

    params: tuple[tuple[str, str], ...] = Field(description="The hidden fields both carry.")
    previous: int | None = Field(description="The previous page's cursor; None on the first.")
    next: int | None = Field(description="The next page's cursor; None on the last.")
    span: str = Field(description="`Results 1\u201310 of the best 47`.")
    last_line: str = Field(description="On the last of several pages, that it is the last.")


def results_header(answer: Answer, *, newest: bool = False) -> str:
    """`Best 47 provisions for “q”`, `1 provision for “q”`, or `…, newest first` for changes."""
    noun = "provision" if answer.kind == "provisions" else "change"
    order = f", {NEWEST}" if newest and answer.kind == "changes" else ""
    if answer.matches < 2:
        return f"{answer.matches} {noun} for “{answer.query}”{order}"
    return f"Best {answer.matches} {noun}s for “{answer.query}”{order}"


def pager(query: PageQuery, answer: Answer, *, nearest: bool = False) -> Pager:
    """Previous and next as cursors, and the span shown, counted over the results kept.

    `nearest` counts the results as the nearest by meaning rather than the best matches.
    """
    first, last = query.cursor + 1, query.cursor + len(answer.results)
    following = int(answer.next_cursor) if answer.next_cursor is not None else None
    earlier = max(0, query.cursor - DEFAULT_LIMIT) if query.cursor > 0 else None
    kept = f"nearest {answer.matches}" if nearest else f"best {answer.matches}"
    ending = ""
    if following is None and earlier is not None:
        what = "result" if nearest else "match"
        ending = f"That is every {what} the search keeps ({kept})."
    return Pager(
        params=carried(query),
        previous=earlier,
        next=following,
        span=f"Results {first}\u2013{last} of the {kept}",
        last_line=ending,
    )


def nothing_line(query: PageQuery, acts: Sequence[ActChoice]) -> str:
    """`Nothing matched “x” in Changes in MDR since 1 June 2026.`"""
    where = ["Provisions" if query.kind == "provisions" else "Changes"]
    label = act_label(query, acts)
    if label is not None:
        where.append(f"in {label}")
    if query.sector is not None:
        where.append(f"in the sector {query.sector}")
    if query.since is not None:
        where.append(f"since {date_words(query.since)}")
    return f"Nothing matched \u201c{query.q}\u201d in {' '.join(where)}."


def _scopes(query: PageQuery) -> tuple[tuple[str, str, bool], ...]:
    return (
        ("provisions", "Provisions", query.kind == "provisions"),
        ("changes", "Changes", query.kind == "changes"),
    )


def page_context(
    query: PageQuery,
    answer: Answer | None,
    *,
    acts: Sequence[ActChoice],
    sectors: Sequence[Sector],
    doors: Sequence[Door],
    site_url: str,
    twins: TwinIndex | None = None,
) -> dict[str, object]:
    """Everything the page template reads, every key present in every state.

    A unit's later changes, then twins, are grouped after the named card is lifted out and only
    within this page's rows, so the ranking, `matches` and the pager's span are the engine's,
    untouched.
    """
    rows: tuple[Row, ...] = ()
    named: Named | None = None
    unread: str | None = None
    if answer is not None:
        unread = unread_line(answer)
        named, rows = named_card(
            query, answer, tuple(row_for(hit) for hit in answer.results), acts, site_url
        )
        rows = group_units(rows)
        if twins is not None:
            rows = group_twins(rows, twins)
    found = answer is not None and bool(answer.results)
    nearest = answer is not None and answer.nothing_matched and found
    missed = answer is not None and (nearest or not found)
    header = ""
    if answer is not None and found:
        newest = query.order == "newest"
        header = NEAREST_HEADER if nearest else results_header(answer, newest=newest)
    filtered = (
        query.act is not None
        or query.sector is not None
        or query.since is not None
        or query.order == "newest"
    )
    return {
        "query": query,
        "acts": tuple(acts),
        "domains": tuple(sector.name for sector in sectors),
        "sectors": tuple(sectors),
        "doors": tuple(doors),
        "page_path": PAGE_PATH,
        "autofocus": query.q is None,
        "scopes": _scopes(query),
        "carried": tuple(param for param in carried(query) if param[0] != "q"),
        "scope_carried": carried(query, kind=None),
        "refine_carried": carried(query, act=None, sector=None, since=None, order=None),
        "refine_summary": refine_summary(query, acts),
        "refine_open": filtered or bool(query.problems),
        "filtered": filtered,
        "chips": chips(query, acts),
        "searched": answer is not None,
        "found": found,
        "named": named,
        "unread": unread,
        "rows": rows,
        "keyword_only": answer is not None and answer.mode == "keyword-only",
        "keyword_only_line": KEYWORD_ONLY,
        "nothing_matched": nearest,
        "header": header,
        "any_similar": any(SIMILAR_TAG in row.tags for row in rows),
        "similar_line": SIMILAR_LINE,
        "any_twins": any(row.twins for row in rows),
        "twin_line": TWIN_LINE,
        "any_change_twins": any(row.twins for row in rows if row.kind == "change"),
        "change_twin_line": CHANGE_TWIN_LINE,
        "pager": pager(query, answer, nearest=nearest) if answer is not None and found else None,
        "try_instead": try_instead(query) if missed else (),
        "nothing_line": nothing_line(query, acts) if missed else "",
    }
