"""Add the occurrence status of an event (T110, D-06, FR-131).

``occurrence_status`` (``scheduled``, ``suspended``, ``postponed``) is independent from
``sales_status``. A published event keeps requiring a date unless it was postponed or
suspended: the owner decided on 2026-12-11 that an event can be postponed with the date
to be confirmed (P-05).

The downgrade refuses while a published event has no date, because the previous
constraint cannot represent it, and while an event is not ``scheduled``, because the
column that says so would be lost.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_PUBLISHED_REQUIRES_DATA = """
ALTER TABLE events ADD CONSTRAINT ck_events_published_requires_data CHECK (
    NOT is_published OR (
        name IS NOT NULL AND btrim(name) <> ''
        AND btrim(slug) <> ''
        AND venue_name IS NOT NULL AND btrim(venue_name) <> ''
        AND {date_rule} AND start_time IS NOT NULL
        AND capacity IS NOT NULL AND price IS NOT NULL AND price > 0
    )
)
"""


def upgrade() -> None:
    op.execute(
        "ALTER TABLE events ADD COLUMN occurrence_status VARCHAR(20) DEFAULT 'scheduled' NOT NULL"
    )
    op.execute(
        "ALTER TABLE events ADD CONSTRAINT ck_events_occurrence_status_valid "
        "CHECK (occurrence_status IN ('scheduled', 'suspended', 'postponed'))"
    )
    op.execute("ALTER TABLE events DROP CONSTRAINT ck_events_published_requires_data")
    op.execute(
        _PUBLISHED_REQUIRES_DATA.format(
            date_rule="(event_date IS NOT NULL OR occurrence_status <> 'scheduled')"
        )
    )


def downgrade() -> None:
    affected = op.get_bind().scalar(
        sa.text("SELECT count(*) FROM events WHERE occurrence_status <> 'scheduled'")
    )
    if affected:
        raise RuntimeError(
            f"Cannot drop occurrence_status: {affected} events are suspended or postponed. "
            "Set them back to scheduled before downgrading."
        )
    op.execute("ALTER TABLE events DROP CONSTRAINT ck_events_published_requires_data")
    op.execute("ALTER TABLE events DROP CONSTRAINT ck_events_occurrence_status_valid")
    op.execute("ALTER TABLE events DROP COLUMN occurrence_status")
    op.execute(_PUBLISHED_REQUIRES_DATA.format(date_rule="event_date IS NOT NULL"))
