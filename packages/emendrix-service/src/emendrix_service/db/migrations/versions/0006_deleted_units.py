"""`search.versions.deleted`, the units a version's source marks as deleted. Revision ID: 0006.

A list of `{location, heading, deleted_by}`, copied from the header of the version's stored file.
Null means the file did not say, which is every row that exists when this runs: they stay null,
and are never read as "nothing deleted", until `search index --rebuild` reads a store written
with the list.

The revision adds one nullable column with no default, so it rewrites nothing that exists and is
safe to run against a live database. The reading role's grant is on the table and covers it.

There is no downgrade: the service's migrations only move forward.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "versions", sa.Column("deleted", postgresql.JSONB(), nullable=True), schema="search"
    )


def downgrade() -> None:
    raise NotImplementedError("forward only: the service's migrations do not move back")
