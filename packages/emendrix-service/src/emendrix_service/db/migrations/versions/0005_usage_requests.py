"""A third usage kind, `request`, in `search.usage`. Revision ID: 0005.

A `request` row counts JSON-RPC messages the MCP server refused under its request budget that
were not tool calls, named by their method from a fixed list (`tools/list` is written
`tools.list`) else `other`, and its outcome is always `limited`. Like every usage row it holds a
day, a name and a count, and no address, argument, request id or time finer than a day.

The revision replaces one check constraint with a wider one. Every row the old constraint admits
the new one admits too, so it rewrites nothing that exists and is safe to run against a live
database.

There is no downgrade: the service's migrations only move forward.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("ck_usage_kind", "usage", schema="search", type_="check")
    op.create_check_constraint(
        op.f("ck_usage_kind"),
        "usage",
        "kind IN ('tool', 'client', 'request')",
        schema="search",
    )


def downgrade() -> None:
    raise NotImplementedError("forward only: the service's migrations do not move back")
