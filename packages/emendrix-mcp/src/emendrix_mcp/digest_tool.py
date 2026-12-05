"""The `changes_to` tool as a client sees it: its description, its parameters and its registration.

What an answer holds and how an item is answered is `tools_digest.py`; this module only says what
the tool is for and hands its arguments to `tools_digest.changes_to`.
"""

from __future__ import annotations

from typing import Annotated, Final

from mcp.server import MCPServer
from pydantic import Field

from emendrix_mcp.basis import BasisArg, SinceArg, SinceWatermarkArg
from emendrix_mcp.digest_items import Item
from emendrix_mcp.search_client import SearchClient
from emendrix_mcp.tools import tool
from emendrix_mcp.tools_digest import DigestResult, changes_to
from emendrix_record.record import Record

__all__ = ["PURPOSE", "register_changes_to"]

PURPOSE: Final = (
    "Check up to 500 provisions or acts at once, given as `{act, location}` or as written "
    "(`MDR Article 10(9)`), for recorded changes since a date or since a `watermark` an earlier "
    "answer returned. By default `since` is compared with the consolidation date in each "
    "change's version id, not with when the record stored it. Each item is answered `changed` "
    "(with its rows, its sentence naming the newest listed version), `pending`, "
    "`no_change_recorded` (with whether the provision exists), `not_watched` or `unread`, in the "
    "order given, paged by `cursor`. The answer's `watermark` can be passed back as "
    "`since_watermark` to list only what is newer."
)


def register_changes_to(server: MCPServer, record: Record, search: SearchClient | None) -> None:
    """Register `changes_to` on `server`."""

    @tool(server, "changes_to", PURPOSE)
    async def changes_to_tool(
        items: Annotated[
            list[Item],
            Field(description="Up to 500 items: citations as written, or `{act, location}`."),
        ],
        since: SinceArg = None,
        since_watermark: SinceWatermarkArg = None,
        basis: BasisArg = None,
        include_disputed: Annotated[
            bool, Field(description="Whether disputed rows are listed.")
        ] = True,
        limit: Annotated[int, Field(description="At most this many items, 1 to 500.")] = 100,
        cursor: Annotated[
            str | None, Field(description="The opaque `next_cursor` of the previous page.")
        ] = None,
    ) -> DigestResult:
        return await changes_to(
            record, search, items, since, since_watermark, basis, include_disputed, limit, cursor
        )
