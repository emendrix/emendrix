"""`GET /search`: the search page, server-rendered into the site's shell with no script.

Closed until `search_page_open`: before that the address answers the site's not-found page.
Open, it counts against the same per-address window as the API, searches when given a query,
logs that query with the surface `site`, and otherwise shows the example searches read off the
record, the sectors of the act index, and the API. Rows that a published twin map pairs
are grouped, read from the `api/v1/twins/` of the site whose shell the page fills. Every answer
of the open page asks not to be indexed but to be followed, through the header, because the
page's head is the site's shell and is not the service's to add a meta tag to. The open page
names itself in that head's description, which the shell leaves for the service to fill.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final

from fastapi import APIRouter, Request
from fastapi.responses import Response
from markupsafe import Markup

from emendrix_service.db import Db
from emendrix_service.db.search_read_ways import first_identifier
from emendrix_service.db.watchlists import acts_roster, provisions_by_act
from emendrix_service.search import querylog
from emendrix_service.search.models import ChangeHit, ProvisionHit, SearchAnswer
from emendrix_service.search.page import PAGE_PATH, PageQuery, act_choices, page_context, read_query
from emendrix_service.search.page_doors import Door, doors, sectors
from emendrix_service.search.query import search_provisions
from emendrix_service.search.query_changes import search_changes
from emendrix_service.search.routes import WINDOW_SECONDS, within_limit
from emendrix_service.search.twins import TwinIndex, TwinSource
from emendrix_service.web.templating import DESCRIPTION, FOOTER, READER, render_page

__all__ = ["FOOTER_NOTE", "PAGE_ROBOTS", "SEARCH_DESCRIPTION", "router", "search_page"]

PAGE_ROBOTS: Final = "noindex, follow"

FOOTER_NOTE: Final = Markup(
    "This page belongs to the search service, which sets no cookie. What you search for is kept "
    "without your address or account, in an anonymous log, for 90 days. "
    '<a href="/account/privacy">Privacy notice</a>.'
)

SEARCH_DESCRIPTION: Final = (
    "Search the provisions and recorded changes of the EU acts Emendrix watches, by words, "
    "by a provision reference such as MDR 10(9), or by a CAS or EC number."
)

router = APIRouter()


def _page(
    request: Request,
    template: str,
    *,
    title: str,
    status: int,
    robots: bool = True,
    context: Mapping[str, object] | None = None,
) -> Response:
    response = render_page(
        request,
        template,
        title=title,
        status=status,
        **{READER: "none", FOOTER: FOOTER_NOTE, **(context or {})},
    )
    if robots:
        response.headers["X-Robots-Tag"] = PAGE_ROBOTS
    return response


def _twins(request: Request) -> TwinIndex:
    """The twin maps of the site whose shell the page fills, its source made on first use."""
    state = request.app.state
    source: TwinSource | None = getattr(state, "twin_source", None)
    if source is None:
        shell = state.settings.shell
        source = TwinSource(shell.parent if shell is not None else None)
        state.twin_source = source
    return source.get()


async def _answer(
    request: Request, query: PageQuery
) -> SearchAnswer[ProvisionHit] | SearchAnswer[ChangeHit] | None:
    if query.q is None:
        return None
    state = request.app.state
    answer: SearchAnswer[ProvisionHit] | SearchAnswer[ChangeHit]
    if query.kind == "changes":
        answer = await search_changes(
            state.db,
            state.embedder,
            state.settings.site_url,
            query.q,
            act=query.act,
            since=query.since,
            sector=query.sector,
            offset=query.cursor,
            order=query.order,
        )
    else:
        answer = await search_provisions(
            state.db,
            state.embedder,
            state.settings.site_url,
            query.q,
            act=query.act,
            sector=query.sector,
            offset=query.cursor,
        )
    if request.method == "GET":
        await querylog.record(
            state.db,
            state.clock,
            surface="site",
            kind=query.kind,
            query=query.q,
            results=querylog.logged_results(answer),
        )
    return answer


@router.api_route(PAGE_PATH, methods=["GET", "HEAD"])
async def search_page(
    request: Request,
    q: str | None = None,
    kind: str | None = None,
    act: str | None = None,
    since: str | None = None,
    cursor: str | None = None,
    sector: str | None = None,
    clear: str | None = None,
    order: str | None = None,
) -> Response:
    """The form, then the results for `q` or, with none or nothing found, the example searches."""
    state = request.app.state
    if not state.settings.search_page_open:
        # A closed page keeps the app's plain `noindex`: there is nothing on it to follow.
        return _page(
            request, "search/not_found.html", title="Page not found", status=404, robots=False
        )
    if not within_limit(request):
        response = _page(request, "search/too_many.html", title="Too many searches", status=429)
        response.headers["Retry-After"] = str(int(WINDOW_SECONDS))
        return response
    db: Db = state.db
    async with db.transaction() as tx:
        roster = await acts_roster(tx)
    acts = act_choices(state.settings.site_url, roster)
    query = read_query(
        q=q,
        kind=kind,
        act=act,
        since=since,
        cursor=cursor,
        acts=acts,
        sector=sector,
        clear=clear,
        order=order,
    )
    answer = await _answer(request, query)
    ways: tuple[Door, ...] = ()
    if answer is None or not answer.results:
        async with db.transaction() as tx:
            held = await provisions_by_act(tx, [(row.corpus, row.act_key) for row in roster])
            substance = await first_identifier(tx)
        ways = doors(roster, held, substance)
    title = f"Search: {query.q}" if query.q is not None else "Search"
    return _page(
        request,
        "search/page.html",
        title=title,
        status=200,
        context={
            DESCRIPTION: SEARCH_DESCRIPTION,
            **page_context(
                query,
                answer,
                acts=acts,
                sectors=sectors(state.settings.site_url, roster),
                doors=ways,
                site_url=state.settings.site_url,
                twins=_twins(request) if answer is not None and len(answer.results) > 1 else None,
            ),
        },
    )
