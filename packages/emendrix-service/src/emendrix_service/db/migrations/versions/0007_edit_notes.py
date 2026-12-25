"""`content.changes.same_letters` and `corrected_by`, what kind of edit a change is. Revision 0007.

Both are copied from the act index's row. An existing row takes the value an older index row
reads as, `false` and none, until the next load: an index written with the two fields has
another hash, which is what makes the loader read an act again.

The revision adds two columns with constant defaults, so it rewrites nothing that exists and is
safe to run against a live database. The reading role's grant is on the table and covers them.

There is no downgrade: the service's migrations only move forward.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "changes",
        sa.Column("same_letters", sa.Boolean(), nullable=False, server_default=sa.false()),
        schema="content",
    )
    op.add_column(
        "changes",
        sa.Column(
            "corrected_by",
            postgresql.ARRAY(sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        schema="content",
    )


def downgrade() -> None:
    raise NotImplementedError("forward only: the service's migrations do not move back")
