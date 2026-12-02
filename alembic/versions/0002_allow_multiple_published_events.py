"""Allow several published events at the same time.

Drops the partial unique index ``ux_events_single_published`` that limited the MVP
to one published event (owner decision 2026-11-30, see decisions.md D-24). The
remaining event indexes (``ix_events_is_published_sales_status``,
``ix_events_event_date``) already cover the public listing.

The downgrade recreates the index only when at most one event is published; it
refuses otherwise instead of unpublishing events on its own.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ux_events_single_published")


def downgrade() -> None:
    published = op.get_bind().scalar(sa.text("SELECT count(*) FROM events WHERE is_published"))
    if published and published > 1:
        raise RuntimeError(
            f"Cannot restore ux_events_single_published: {published} events are published. "
            "Unpublish all but one before downgrading."
        )
    op.execute(
        "CREATE UNIQUE INDEX ux_events_single_published ON events ((true)) WHERE is_published"
    )
