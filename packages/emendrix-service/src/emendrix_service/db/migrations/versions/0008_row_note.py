"""`content.changes.row_note`, the sentence naming a change's moved table rows. Revision 0008.

It is copied from the act index's row. An existing row takes the value an older index row reads
as, the empty string. A load reads an event again only when its payload's hash moves, and
`row_note` moves the index alone, so an existing database needs one `load --rebuild` after the
index carries the field. That refills `content` only and announces nothing.

The revision adds one column with a constant default, so it rewrites nothing that exists and is
safe to run against a live database. The reading role's grant is on the table and covers it.

There is no downgrade: the service's migrations only move forward. `/readyz` asks for exactly the
newest migration the running image carries, so an image older than this revision reports not
ready once it has run. Undoing a deploy therefore takes more than going back to the older image.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "changes",
        sa.Column("row_note", sa.Text(), nullable=False, server_default=""),
        schema="content",
    )


def downgrade() -> None:
    raise NotImplementedError("forward only: the service's migrations do not move back")
