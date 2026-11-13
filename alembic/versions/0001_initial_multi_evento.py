"""Initial multi-event schema (new database, no data import).

Follows the single order of data-model.md §6: events, payments, tickets,
webhook_events, email_outbox, payment_events, event_audit_log; all foreign keys
ON DELETE RESTRICT; UNIQUE constraints and indexes of §3; then the ``unaccent`` and
``pg_trgm`` extensions, the IMMUTABLE ``immutable_unaccent(text)`` wrapper and the
GIN trigram indexes used by the buyers search ``q`` (contracts.md §7.9).

``payments.status`` is VARCHAR(24) + CHECK (single representation, no DB enum).
No seed data is inserted. The DDL is frozen here on purpose: it must not change when
the models evolve; later schema changes need new revisions.

Revision ID: 0001
Revises:
Create Date: 2026-11-13
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES_IN_ORDER = (
    "events",
    "payments",
    "tickets",
    "webhook_events",
    "email_outbox",
    "payment_events",
    "event_audit_log",
)

EVENTS = """
CREATE TABLE events (
    id UUID NOT NULL,
    slug VARCHAR(80) NOT NULL,
    name VARCHAR(160),
    short_description VARCHAR(280),
    description TEXT,
    event_date DATE,
    start_time TIME WITHOUT TIME ZONE,
    timezone VARCHAR(64) DEFAULT 'America/Argentina/Buenos_Aires' NOT NULL,
    venue_name VARCHAR(255),
    venue_address VARCHAR(255),
    city VARCHAR(120),
    capacity INTEGER,
    reserved_quantity INTEGER DEFAULT 0 NOT NULL,
    sold_quantity INTEGER DEFAULT 0 NOT NULL,
    price NUMERIC(12, 2),
    currency CHAR(3) DEFAULT 'ARS' NOT NULL,
    max_tickets_per_purchase INTEGER DEFAULT 5 NOT NULL,
    sales_status VARCHAR(20) DEFAULT 'draft' NOT NULL,
    is_published BOOLEAN DEFAULT false NOT NULL,
    validation_enabled BOOLEAN DEFAULT false NOT NULL,
    sale_starts_at TIMESTAMP WITH TIME ZONE,
    sale_ends_at TIMESTAMP WITH TIME ZONE,
    hero_image_url TEXT,
    theme_config JSONB,
    terms_text TEXT,
    version INTEGER DEFAULT 1 NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_events PRIMARY KEY (id),
    CONSTRAINT uq_events_slug UNIQUE (slug),
    CONSTRAINT ck_events_slug_format CHECK (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
    CONSTRAINT ck_events_price_positive CHECK (price IS NULL OR price > 0),
    CONSTRAINT ck_events_max_tickets_range CHECK (max_tickets_per_purchase BETWEEN 1 AND 20),
    CONSTRAINT ck_events_capacity_positive CHECK (capacity IS NULL OR capacity > 0),
    CONSTRAINT ck_events_reserved_non_negative CHECK (reserved_quantity >= 0),
    CONSTRAINT ck_events_sold_non_negative CHECK (sold_quantity >= 0),
    CONSTRAINT ck_events_capacity_invariant
        CHECK (capacity IS NULL OR reserved_quantity + sold_quantity <= capacity),
    CONSTRAINT ck_events_sales_status_valid
        CHECK (sales_status IN ('draft', 'scheduled', 'on_sale', 'paused', 'closed', 'cancelled')),
    CONSTRAINT ck_events_sale_window
        CHECK (sale_starts_at IS NULL OR sale_ends_at IS NULL OR sale_starts_at < sale_ends_at),
    CONSTRAINT ck_events_published_requires_data CHECK (
        NOT is_published OR (
            name IS NOT NULL AND btrim(name) <> ''
            AND btrim(slug) <> ''
            AND venue_name IS NOT NULL AND btrim(venue_name) <> ''
            AND event_date IS NOT NULL AND start_time IS NOT NULL
            AND capacity IS NOT NULL AND price IS NOT NULL AND price > 0
        )
    ),
    CONSTRAINT ck_events_on_sale_requires_published
        CHECK (sales_status NOT IN ('scheduled', 'on_sale', 'paused') OR is_published)
)
"""

PAYMENTS = """
CREATE TABLE payments (
    id UUID NOT NULL,
    event_id UUID NOT NULL,
    buyer_name VARCHAR(100) NOT NULL,
    buyer_lastname VARCHAR(100) NOT NULL,
    buyer_email VARCHAR(254) NOT NULL,
    quantity INTEGER NOT NULL,
    companion_names JSONB,
    unit_price NUMERIC(12, 2) NOT NULL,
    subtotal_amount NUMERIC(12, 2) NOT NULL,
    amount NUMERIC(12, 2) NOT NULL,
    currency CHAR(3) DEFAULT 'ARS' NOT NULL,
    pricing_snapshot JSONB NOT NULL,
    status VARCHAR(24) DEFAULT 'pending' NOT NULL,
    reservation_status VARCHAR(10) DEFAULT 'held' NOT NULL,
    provider_status VARCHAR(30),
    provider_status_detail VARCHAR(120),
    merchant_payment_id VARCHAR(255),
    refunded_amount NUMERIC(12, 2) DEFAULT 0 NOT NULL,
    review_required BOOLEAN DEFAULT false NOT NULL,
    review_reason VARCHAR(40),
    review_flags JSONB DEFAULT '[]'::jsonb NOT NULL,
    review_opened_at TIMESTAMP WITH TIME ZONE,
    review_resolved_at TIMESTAMP WITH TIME ZONE,
    review_resolution VARCHAR(40),
    preference_id VARCHAR(255),
    preference_expires_at TIMESTAMP WITH TIME ZONE,
    idempotency_key UUID NOT NULL,
    idempotency_payload_hash VARCHAR(64) NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    approved_at TIMESTAMP WITH TIME ZONE,
    expired_at TIMESTAMP WITH TIME ZONE,
    rejected_at TIMESTAMP WITH TIME ZONE,
    refunded_at TIMESTAMP WITH TIME ZONE,
    charged_back_at TIMESTAMP WITH TIME ZONE,
    late_approved_at TIMESTAMP WITH TIME ZONE,
    last_reconciled_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    version INTEGER DEFAULT 1 NOT NULL,
    CONSTRAINT pk_payments PRIMARY KEY (id),
    CONSTRAINT uq_payments_idempotency_key UNIQUE (idempotency_key),
    CONSTRAINT uq_payments_merchant_payment_id UNIQUE (merchant_payment_id),
    CONSTRAINT ck_payments_quantity CHECK (quantity BETWEEN 1 AND 20),
    CONSTRAINT ck_payments_amounts CHECK (
        unit_price > 0 AND subtotal_amount > 0 AND amount > 0 AND subtotal_amount = amount
    ),
    CONSTRAINT ck_payments_refunded_amount
        CHECK (refunded_amount >= 0 AND refunded_amount <= amount),
    CONSTRAINT ck_payments_currency CHECK (currency = 'ARS'),
    CONSTRAINT ck_payments_status_valid CHECK (status IN (
        'pending', 'in_process', 'approved', 'expired', 'rejected', 'late_approved',
        'partially_refunded', 'refunded', 'in_mediation', 'charged_back'
    )),
    CONSTRAINT ck_payments_reservation_status_valid
        CHECK (reservation_status IN ('held', 'converted', 'released')),
    CONSTRAINT ck_payments_reservation_coherence CHECK (
        ((status IN ('pending', 'in_process')) = (reservation_status = 'held'))
        AND (NOT (status IN ('expired', 'rejected', 'late_approved'))
             OR reservation_status = 'released')
        AND (NOT (status IN ('approved', 'partially_refunded', 'refunded', 'in_mediation',
                             'charged_back'))
             OR reservation_status IN ('converted', 'released'))
    ),
    CONSTRAINT ck_payments_review_reason
        CHECK (review_required = false OR review_reason IS NOT NULL),
    CONSTRAINT ck_payments_review_reason_valid CHECK (review_reason IS NULL OR review_reason IN (
        'LATE_APPROVAL', 'DUPLICATE_CHARGE', 'AMOUNT_MISMATCH', 'CURRENCY_MISMATCH',
        'REFERENCE_MISMATCH', 'FULL_REFUND', 'PARTIAL_REFUND', 'IN_MEDIATION', 'CHARGEBACK',
        'UNKNOWN_PROVIDER_STATUS', 'PROVIDER_REGRESSION', 'UNMAPPED_TRANSITION',
        'CAPACITY_UNAVAILABLE'
    )),
    CONSTRAINT ck_payments_review_resolution_valid CHECK (
        review_resolution IS NULL OR review_resolution IN ('ISSUED', 'CLOSED', 'LATE_REFUNDED')
    ),
    CONSTRAINT fk_payments_event_id_events
        FOREIGN KEY (event_id) REFERENCES events (id) ON DELETE RESTRICT
)
"""

TICKETS = """
CREATE TABLE tickets (
    id UUID NOT NULL,
    payment_id UUID NOT NULL,
    event_id UUID NOT NULL,
    ticket_sequence INTEGER NOT NULL,
    access_token UUID NOT NULL,
    qr_token UUID NOT NULL,
    status VARCHAR(20) DEFAULT 'active' NOT NULL,
    capacity_released BOOLEAN DEFAULT false NOT NULL,
    cancellation_reason VARCHAR(255),
    buyer_name VARCHAR(100) NOT NULL,
    buyer_lastname VARCHAR(100) NOT NULL,
    buyer_email VARCHAR(254) NOT NULL,
    companion_name VARCHAR(100),
    used_at TIMESTAMP WITH TIME ZONE,
    cancelled_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_tickets PRIMARY KEY (id),
    CONSTRAINT uq_tickets_payment_id_ticket_sequence UNIQUE (payment_id, ticket_sequence),
    CONSTRAINT uq_tickets_access_token UNIQUE (access_token),
    CONSTRAINT uq_tickets_qr_token UNIQUE (qr_token),
    CONSTRAINT ck_tickets_status_valid CHECK (status IN ('active', 'used', 'cancelled')),
    CONSTRAINT ck_tickets_sequence_positive CHECK (ticket_sequence > 0),
    CONSTRAINT ck_tickets_used_at CHECK (used_at IS NULL OR status IN ('used', 'cancelled')),
    CONSTRAINT ck_tickets_cancelled_at CHECK (cancelled_at IS NULL OR status = 'cancelled'),
    CONSTRAINT ck_tickets_capacity_released
        CHECK (capacity_released = false OR status = 'cancelled'),
    CONSTRAINT fk_tickets_payment_id_payments
        FOREIGN KEY (payment_id) REFERENCES payments (id) ON DELETE RESTRICT,
    CONSTRAINT fk_tickets_event_id_events
        FOREIGN KEY (event_id) REFERENCES events (id) ON DELETE RESTRICT
)
"""

# ticket.event_id = payment.event_id (data-model.md §3.4 "Coherencia"; cross-table rule).
TICKETS_EVENT_TRIGGER = (
    """
CREATE FUNCTION tickets_event_matches_payment() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM payments p WHERE p.id = NEW.payment_id AND p.event_id <> NEW.event_id
    ) THEN
        RAISE EXCEPTION 'ticket event does not match its payment event'
            USING ERRCODE = 'check_violation',
                  CONSTRAINT = 'ck_tickets_event_matches_payment',
                  TABLE = 'tickets';
    END IF;
    RETURN NEW;
END
$$
""",
    """
CREATE TRIGGER trg_tickets_event_matches_payment
BEFORE INSERT OR UPDATE OF payment_id, event_id ON tickets
FOR EACH ROW EXECUTE FUNCTION tickets_event_matches_payment()
""",
)

WEBHOOK_EVENTS = """
CREATE TABLE webhook_events (
    id UUID NOT NULL,
    provider VARCHAR(30) DEFAULT 'mercadopago' NOT NULL,
    dedupe_key VARCHAR(300) NOT NULL,
    provider_event_id VARCHAR(255),
    event_type VARCHAR(60),
    data_id VARCHAR(255),
    external_reference VARCHAR(255),
    payload_hash VARCHAR(64) NOT NULL,
    result VARCHAR(20) DEFAULT 'received' NOT NULL,
    attempts INTEGER DEFAULT 1 NOT NULL,
    error_code VARCHAR(60),
    received_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    last_attempt_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE,
    CONSTRAINT pk_webhook_events PRIMARY KEY (id),
    CONSTRAINT uq_webhook_events_provider_dedupe_key UNIQUE (provider, dedupe_key)
)
"""

EMAIL_OUTBOX = """
CREATE TABLE email_outbox (
    id UUID NOT NULL,
    payment_id UUID NOT NULL,
    event_id UUID NOT NULL,
    recipient VARCHAR(254) NOT NULL,
    template VARCHAR(50) DEFAULT 'ticket_purchase' NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(20) DEFAULT 'pending' NOT NULL,
    attempts INTEGER DEFAULT 0 NOT NULL,
    locked_until TIMESTAMP WITH TIME ZONE,
    last_error TEXT,
    last_error_code VARCHAR(60),
    resent_count INTEGER DEFAULT 0 NOT NULL,
    sent_by VARCHAR(80),
    next_attempt_at TIMESTAMP WITH TIME ZONE,
    sent_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_email_outbox PRIMARY KEY (id),
    CONSTRAINT uq_email_outbox_payment_id_template UNIQUE (payment_id, template),
    CONSTRAINT ck_email_outbox_attempts CHECK (attempts >= 0),
    CONSTRAINT ck_email_outbox_status_valid
        CHECK (status IN ('pending', 'sending', 'sent', 'failed', 'failed_permanent')),
    CONSTRAINT ck_email_outbox_lease CHECK (status <> 'sending' OR locked_until IS NOT NULL),
    CONSTRAINT fk_email_outbox_payment_id_payments
        FOREIGN KEY (payment_id) REFERENCES payments (id) ON DELETE RESTRICT,
    CONSTRAINT fk_email_outbox_event_id_events
        FOREIGN KEY (event_id) REFERENCES events (id) ON DELETE RESTRICT
)
"""

PAYMENT_EVENTS = """
CREATE TABLE payment_events (
    id UUID NOT NULL,
    payment_id UUID NOT NULL,
    from_status VARCHAR(24),
    to_status VARCHAR(24) NOT NULL,
    provider_status VARCHAR(30),
    merchant_payment_id VARCHAR(255),
    source VARCHAR(30) NOT NULL,
    actor_label VARCHAR(80),
    reason VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_payment_events PRIMARY KEY (id),
    CONSTRAINT fk_payment_events_payment_id_payments
        FOREIGN KEY (payment_id) REFERENCES payments (id) ON DELETE RESTRICT
)
"""

EVENT_AUDIT_LOG = """
CREATE TABLE event_audit_log (
    id UUID NOT NULL,
    event_id UUID,
    actor_label VARCHAR(80) NOT NULL,
    action VARCHAR(60) NOT NULL,
    before JSONB,
    after JSONB,
    reason VARCHAR(255) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_event_audit_log PRIMARY KEY (id),
    CONSTRAINT ck_event_audit_log_event_required
        CHECK (event_id IS NOT NULL OR action IN ('admin.login', 'admin.logout')),
    CONSTRAINT fk_event_audit_log_event_id_events
        FOREIGN KEY (event_id) REFERENCES events (id) ON DELETE RESTRICT
)
"""

INDEXES = (
    "CREATE INDEX ix_events_is_published_sales_status ON events (is_published, sales_status)",
    "CREATE INDEX ix_events_event_date ON events (event_date)",
    "CREATE UNIQUE INDEX ux_events_single_published ON events ((true)) WHERE is_published",
    "CREATE INDEX ix_payments_event_id_status_created_at ON payments (event_id, status, created_at)",
    "CREATE INDEX ix_payments_reservation_status_expires_at ON payments (reservation_status, expires_at)",
    "CREATE INDEX ix_payments_review_required_review_opened_at "
    "ON payments (review_required, review_opened_at)",
    "CREATE INDEX ix_webhook_events_external_reference ON webhook_events (external_reference)",
    "CREATE INDEX ix_webhook_events_result_last_attempt_at ON webhook_events (result, last_attempt_at)",
    "CREATE INDEX ix_email_outbox_status_next_attempt_at ON email_outbox (status, next_attempt_at)",
    "CREATE INDEX ix_email_outbox_status_locked_until ON email_outbox (status, locked_until)",
    "CREATE INDEX ix_payment_events_payment_id_created_at ON payment_events (payment_id, created_at)",
    "CREATE INDEX ix_event_audit_log_event_id_created_at ON event_audit_log (event_id, created_at)",
)

# data-model.md §6 step 5b.
SEARCH_SETUP = (
    "CREATE EXTENSION IF NOT EXISTS unaccent",
    "CREATE EXTENSION IF NOT EXISTS pg_trgm",
    """
CREATE FUNCTION immutable_unaccent(text) RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE STRICT
AS $$ SELECT public.unaccent('public.unaccent'::regdictionary, $1) $$
""",
    "CREATE INDEX ix_payments_buyer_name_trgm ON payments "
    "USING gin (lower(immutable_unaccent(buyer_name)) gin_trgm_ops)",
    "CREATE INDEX ix_payments_buyer_lastname_trgm ON payments "
    "USING gin (lower(immutable_unaccent(buyer_lastname)) gin_trgm_ops)",
)


def upgrade() -> None:
    # §6 step 1: the new database must not already contain the application tables.
    bind = op.get_bind()
    existing = bind.exec_driver_sql(
        "SELECT count(*) FROM pg_tables WHERE schemaname = current_schema() "
        "AND tablename = ANY(%(names)s)",
        {"names": list(TABLES_IN_ORDER)},
    ).scalar()
    if existing:
        raise RuntimeError("Initial migration requires an empty database (tables already exist)")

    for ddl in (EVENTS, PAYMENTS, TICKETS, WEBHOOK_EVENTS, EMAIL_OUTBOX, PAYMENT_EVENTS, EVENT_AUDIT_LOG):
        op.execute(ddl)
    for statement in TICKETS_EVENT_TRIGGER:
        op.execute(statement)
    for statement in INDEXES:
        op.execute(statement)
    for statement in SEARCH_SETUP:
        op.execute(statement)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_payments_buyer_lastname_trgm")
    op.execute("DROP INDEX IF EXISTS ix_payments_buyer_name_trgm")
    op.execute("DROP TRIGGER IF EXISTS trg_tickets_event_matches_payment ON tickets")
    op.execute("DROP FUNCTION IF EXISTS tickets_event_matches_payment()")
    for table in reversed(TABLES_IN_ORDER):
        op.execute(f"DROP TABLE IF EXISTS {table}")
    op.execute("DROP FUNCTION IF EXISTS immutable_unaccent(text)")
    op.execute("DROP EXTENSION IF EXISTS pg_trgm")
    op.execute("DROP EXTENSION IF EXISTS unaccent")
