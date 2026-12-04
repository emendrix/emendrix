"""The usage counts of the MCP server, `search.usage`. Revision ID: 0004.

One row is a day, a surface, a kind (`tool` or `client`), a name (a tool's name, or the name a
client gave itself, normalised by the server that counted it, else `other`), an outcome and a
count. It holds no address, no query, no argument and no time finer than a day. Rows older than
400 days are deleted by the index run. Like the query log it is derived from nothing, and like
the rest of `search` it is left out of backups.

The search process adds counts with an upsert, so `emendrix_search_reader` is granted `INSERT`
and `UPDATE` on this one table, beside the `SELECT` its default privileges already give it. The
revision creates one table and grants on it; it rewrites nothing that exists, so it is safe to
run against a live database.

There is no downgrade: the service's migrations only move forward.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

READER = "emendrix_search_reader"


def upgrade() -> None:
    op.create_table(
        "usage",
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("surface", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("count", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("surface IN ('site', 'api', 'mcp')", name="ck_usage_surface"),
        sa.CheckConstraint("kind IN ('tool', 'client')", name="ck_usage_kind"),
        sa.CheckConstraint(
            "outcome IN ('answered', 'empty', 'error', 'limited')", name="ck_usage_outcome"
        ),
        sa.CheckConstraint("char_length(name) between 1 and 40", name="ck_usage_name"),
        sa.CheckConstraint("count > 0", name="ck_usage_count"),
        sa.PrimaryKeyConstraint("day", "surface", "kind", "name", "outcome", name="pk_usage"),
        schema="search",
    )
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON search.usage TO {READER}")


def downgrade() -> None:
    raise NotImplementedError("forward only: the service's migrations do not move back")
