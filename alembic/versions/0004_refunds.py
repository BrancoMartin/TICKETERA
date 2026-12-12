"""Automatic refunds: the refund queue and the buyer confirmation links (S1, S2; A1, A8).

* ``refunds``: one row per payment; the worker asks Mercado Pago for each one with the
  row id as idempotency key and polls it until the provider confirms the refund.
* ``refund_links``: the latest confirmation link of a purchase; only the SHA-256 of the
  token is stored.
* ``payments.review_reason`` accepts ``REFUND_FAILED``, ``EVENT_CANCELLED`` and
  ``DISPUTE_NOT_REFUNDED``.

The downgrade refuses while a refund is still ``pending`` or ``submitted`` (money in
course would be forgotten) and while a payment uses one of the new review reasons (the
previous constraint cannot represent it).

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

REFUNDS = """
CREATE TABLE refunds (
    id UUID NOT NULL,
    payment_id UUID NOT NULL,
    event_id UUID NOT NULL,
    origin VARCHAR(20) NOT NULL,
    amount NUMERIC(12, 2) NOT NULL,
    status VARCHAR(20) DEFAULT 'pending' NOT NULL,
    attempts INTEGER DEFAULT 0 NOT NULL,
    next_attempt_at TIMESTAMP WITH TIME ZONE,
    locked_until TIMESTAMP WITH TIME ZONE,
    provider_refund_id VARCHAR(64),
    last_error_code VARCHAR(60),
    submitted_at TIMESTAMP WITH TIME ZONE,
    completed_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_refunds PRIMARY KEY (id),
    CONSTRAINT uq_refunds_payment_id UNIQUE (payment_id),
    CONSTRAINT ck_refunds_origin_valid CHECK (origin IN ('event_cancelled', 'buyer_request')),
    CONSTRAINT ck_refunds_status_valid
        CHECK (status IN ('pending', 'submitted', 'completed', 'failed')),
    CONSTRAINT ck_refunds_amount_positive CHECK (amount > 0),
    CONSTRAINT ck_refunds_attempts CHECK (attempts >= 0),
    CONSTRAINT fk_refunds_payment_id_payments
        FOREIGN KEY (payment_id) REFERENCES payments (id) ON DELETE RESTRICT,
    CONSTRAINT fk_refunds_event_id_events
        FOREIGN KEY (event_id) REFERENCES events (id) ON DELETE RESTRICT
)
"""

REFUND_LINKS = """
CREATE TABLE refund_links (
    id UUID NOT NULL,
    payment_id UUID NOT NULL,
    token_hash VARCHAR(64) NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    used_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_refund_links PRIMARY KEY (id),
    CONSTRAINT uq_refund_links_payment_id UNIQUE (payment_id),
    CONSTRAINT uq_refund_links_token_hash UNIQUE (token_hash),
    CONSTRAINT ck_refund_links_token_hash_format CHECK (token_hash ~ '^[0-9a-f]{64}$'),
    CONSTRAINT fk_refund_links_payment_id_payments
        FOREIGN KEY (payment_id) REFERENCES payments (id) ON DELETE RESTRICT
)
"""

INDEXES = (
    "CREATE INDEX ix_refunds_status_next_attempt_at ON refunds (status, next_attempt_at)",
    "CREATE INDEX ix_refunds_event_id_status ON refunds (event_id, status)",
)

_REVIEW_REASONS = (
    "LATE_APPROVAL",
    "DUPLICATE_CHARGE",
    "AMOUNT_MISMATCH",
    "CURRENCY_MISMATCH",
    "REFERENCE_MISMATCH",
    "FULL_REFUND",
    "PARTIAL_REFUND",
    "IN_MEDIATION",
    "CHARGEBACK",
    "UNKNOWN_PROVIDER_STATUS",
    "PROVIDER_REGRESSION",
    "UNMAPPED_TRANSITION",
    "CAPACITY_UNAVAILABLE",
)
_NEW_REVIEW_REASONS = ("REFUND_FAILED", "EVENT_CANCELLED", "DISPUTE_NOT_REFUNDED")


def _quoted(values: Sequence[str]) -> str:
    return ", ".join(f"'{value}'" for value in values)


def _review_reason_check(reasons: Sequence[str]) -> str:
    return (
        "ALTER TABLE payments ADD CONSTRAINT ck_payments_review_reason_valid "
        f"CHECK (review_reason IS NULL OR review_reason IN ({_quoted(reasons)}))"
    )


def upgrade() -> None:
    op.execute(REFUNDS)
    op.execute(REFUND_LINKS)
    for statement in INDEXES:
        op.execute(statement)
    op.execute("ALTER TABLE payments DROP CONSTRAINT ck_payments_review_reason_valid")
    op.execute(_review_reason_check(_REVIEW_REASONS + _NEW_REVIEW_REASONS))


def downgrade() -> None:
    bind = op.get_bind()
    in_course = bind.scalar(
        sa.text("SELECT count(*) FROM refunds WHERE status IN ('pending', 'submitted')")
    )
    if in_course:
        raise RuntimeError(
            f"Cannot drop the refund queue: {in_course} refunds are pending or submitted. "
            "Let the worker finish them before downgrading."
        )
    with_new_reason = bind.scalar(
        sa.text(f"SELECT count(*) FROM payments WHERE review_reason IN ({_quoted(_NEW_REVIEW_REASONS)})")
    )
    if with_new_reason:
        raise RuntimeError(
            f"Cannot restore the previous review reasons: {with_new_reason} payments have a review "
            "reason added by 0004. Resolve or change those reviews before downgrading."
        )
    op.execute("ALTER TABLE payments DROP CONSTRAINT ck_payments_review_reason_valid")
    op.execute(_review_reason_check(_REVIEW_REASONS))
    op.execute("DROP TABLE refund_links")
    op.execute("DROP TABLE refunds")
