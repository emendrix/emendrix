"""`GET /usage/`: the usage counts as stored, server-rendered into the site's shell with no script.

The page reads the clock once, for today, and shows the last 26 ISO weeks and the last 28 days.
Every figure is a count as stored or a share of the week's tool calls given to one decimal
place, and the page says what each one does and does not mean. It counts against the same
per-address window as the search page and the API.

The service's one template environment admits a fixed set of feature directories, so the page
renders its body through an overlay of that environment over `usage/templates`, which keeps its
globals (the disclaimer) and its escaping, and fills the shell as `render_page` does for a
reader who is not signed in.
"""

from __future__ import annotations

from datetime import date, timedelta
from functools import cache
from typing import Final

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from jinja2 import Environment, PackageLoader
from markupsafe import Markup
from pydantic import BaseModel, ConfigDict

from emendrix_service.db import Db
from emendrix_service.db.usage_log import by_tool, weekly
from emendrix_service.search.routes import WINDOW_SECONDS, within_limit
from emendrix_service.usage.models import ToolUsage, Week
from emendrix_service.web.errors import render_error
from emendrix_service.web.identity import account_slot
from emendrix_service.web.shell import Shell, ShellSource
from emendrix_service.web.templating import UNAVAILABLE, environment

__all__ = ["FOOTER_NOTE", "PAGE_PATH", "TOOL_DAYS", "USAGE_DESCRIPTION", "WEEKS", "router"]

PAGE_PATH: Final = "/usage/"
WEEKS: Final = 26
TOOL_DAYS: Final = 28
TITLE: Final = "How the MCP server is used"

USAGE_DESCRIPTION: Final = (
    "How often the Emendrix MCP server's tools were called, by week and by tool, counted "
    "without addresses, arguments or search text."
)

FOOTER_NOTE: Final = Markup(
    "This page belongs to the search service, which sets no cookie. The counts on it are kept "
    "by day, with no address, for 400 days. "
    '<a href="/account/privacy">Privacy notice</a>.'
)

router = APIRouter()


class WeekLine(BaseModel):
    """One row of the weekly table, its shares already written out."""

    model_config = ConfigDict(frozen=True)

    starting: date
    quiet: bool
    answered: int
    calls: int
    empty_share: str
    limited_share: str
    refused_requests: int
    clients: int


def share(part: int, whole: int) -> str:
    """`part` as a percentage of `whole` to one decimal place; `no tool calls` when none."""
    if whole == 0:
        return "no tool calls"
    return f"{100 * part / whole:.1f}%"


def week_lines(today: date, weeks: tuple[Week, ...]) -> tuple[WeekLine, ...]:
    """The last `WEEKS` ISO weeks up to the one holding `today`, newest first."""
    held = {week.starting: week for week in weeks}
    monday = today - timedelta(days=today.weekday())
    lines = []
    for back in range(WEEKS):
        starting = monday - timedelta(weeks=back)
        week = held.get(starting, Week(starting=starting))
        lines.append(
            WeekLine(
                starting=starting,
                quiet=week.calls == 0 and week.refused_requests == 0 and week.clients == 0,
                answered=week.answered,
                calls=week.calls,
                empty_share=share(week.empty, week.calls),
                limited_share=share(week.limited, week.calls),
                refused_requests=week.refused_requests,
                clients=week.clients,
            )
        )
    return tuple(lines)


def first_week(today: date) -> date:
    """The Monday of the oldest week the table shows."""
    return today - timedelta(days=today.weekday()) - timedelta(weeks=WEEKS - 1)


@cache
def _templates() -> Environment:
    return environment().overlay(loader=PackageLoader("emendrix_service", "usage/templates"))


def _render(
    request: Request, weeks: tuple[WeekLine, ...], tools: tuple[ToolUsage, ...]
) -> Response:
    source: ShellSource | None = request.app.state.shell
    shell = source.get() if source is not None else None
    if not isinstance(shell, Shell):
        return PlainTextResponse(UNAVAILABLE, status_code=503)
    body = (
        _templates()
        .get_template("page.html")
        .render(weeks=weeks, tools=tools, weeks_shown=WEEKS, tool_days=TOOL_DAYS)
    )
    page = shell.render(
        title=TITLE,
        content=Markup(body),
        account=account_slot(None),
        footer_note=FOOTER_NOTE,
        description=USAGE_DESCRIPTION,
    )
    return HTMLResponse(page)


@router.api_route(PAGE_PATH, methods=["GET", "HEAD"])
async def usage_page(request: Request) -> Response:
    """The weekly table and the table by tool, read from `search.usage` as stored."""
    if not within_limit(request):
        response = render_error(request, 429)
        response.headers["Retry-After"] = str(int(WINDOW_SECONDS))
        return response
    today = request.app.state.clock.now().date()
    db: Db = request.app.state.db
    async with db.transaction() as tx:
        weeks = await weekly(tx, first_week(today))
        tools = await by_tool(tx, today - timedelta(days=TOOL_DAYS - 1))
    return _render(request, week_lines(today, weeks), tools)
