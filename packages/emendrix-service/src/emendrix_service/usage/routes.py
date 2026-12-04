"""`POST /internal/v1/usage`: the MCP server's usage counts, added to `search.usage`.

The route is called by one internal client over the cluster's own network and is never routed
by the public proxy. The proxy is what sets the configured client-address header, so a request
carrying that header came through it and is refused. The route is not counted against the
search window: its one caller is not a reader. The body is read by hand, so a refusal is one
sentence with the disclaimer, as every refusal of the search process is, and never echoes the
values it refused. Nothing of the body is logged.
"""

from __future__ import annotations

from typing import Final

from fastapi import APIRouter, Request
from fastapi.responses import Response
from pydantic import ValidationError

from emendrix_service.db import Db
from emendrix_service.db.usage_log import add_counts
from emendrix_service.search.routes_params import Refused
from emendrix_service.usage.models import MAX_COUNT, MAX_ROWS, UsageBatch

__all__ = ["INTAKE_PATH", "INTAKE_PREFIX", "MAX_BODY", "PROXIED", "router"]

INTAKE_PREFIX: Final = "/internal/v1"
INTAKE_PATH: Final = f"{INTAKE_PREFIX}/usage"

MAX_BODY: Final = 256 * 1024
"""Bytes a batch may take: five hundred rows fit in a quarter of it."""

PROXIED: Final = "this route is internal; it is not answered through the public proxy"
UNREADABLE: Final = (
    f"the body is not a usage batch: at most {MAX_ROWS} rows, each with day, surface, kind, "
    f"name, outcome and a count from 1 to {MAX_COUNT}"
)
TOO_LARGE: Final = f"the body is longer than {MAX_BODY} bytes"

router = APIRouter(prefix=INTAKE_PREFIX)


@router.post("/usage", status_code=204)
async def usage(request: Request) -> Response:
    """Add each row's count to the stored count of its day, surface, kind, name and outcome."""
    header: str | None = request.app.state.settings.client_ip_header
    if header and header in request.headers:
        raise Refused(403, PROXIED)
    body = await request.body()
    if len(body) > MAX_BODY:
        raise Refused(413, TOO_LARGE)
    try:
        batch = UsageBatch.model_validate_json(body)
    except ValidationError:
        raise Refused(422, UNREADABLE) from None
    db: Db = request.app.state.db
    async with db.transaction() as tx:
        await add_counts(tx, batch.rows)
    return Response(status_code=204)
