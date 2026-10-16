"""initial migration

Revision ID: 20260101_0001
Revises:
Create Date: 2026-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '20260101_0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'events',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.VARCHAR(length=255), nullable=False),
        sa.Column('date', sa.DATE(), nullable=False),
        sa.Column('time', sa.TIME(), nullable=False),
        sa.Column('location', sa.VARCHAR(length=255), nullable=False),
        sa.Column('capacity', sa.INTEGER(), nullable=False),
        sa.Column('reserved_quantity', sa.INTEGER(), nullable=False, server_default=sa.text('0')),
        sa.Column('price', sa.NUMERIC(precision=10, scale=2), nullable=False),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('capacity > 0', name='ck_events_capacity_positive'),
        sa.CheckConstraint('reserved_quantity >= 0', name='ck_events_reserved_quantity_non_negative'),
        sa.CheckConstraint('reserved_quantity <= capacity', name='ck_events_reserved_quantity_lte_capacity'),
        sa.CheckConstraint('price > 0', name='ck_events_price_positive'),
    )

    op.create_table(
        'payments',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('buyer_name', sa.VARCHAR(length=100), nullable=False),
        sa.Column('buyer_lastname', sa.VARCHAR(length=100), nullable=False),
        sa.Column('buyer_email', sa.VARCHAR(length=255), nullable=False),
        sa.Column('quantity', sa.INTEGER(), nullable=False),
        sa.Column('amount', sa.NUMERIC(precision=10, scale=2), nullable=False),
        sa.Column('status', sa.VARCHAR(length=20), nullable=False, server_default='pending'),
        sa.Column('merchant_payment_id', sa.VARCHAR(length=255), nullable=True),
        sa.Column('idempotency_key', sa.Uuid(), nullable=False, unique=True),
        sa.Column('expires_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('merchant_payment_id', name='uq_payments_merchant_payment_id'),
        sa.CheckConstraint('quantity BETWEEN 1 AND 5', name='ck_payments_quantity_range'),
        sa.CheckConstraint('amount > 0', name='ck_payments_amount_positive'),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'refunded')",
            name='ck_payments_status_valid',
        ),
    )
    op.create_index('ix_payments_status', 'payments', ['status'])

    op.create_table(
        'tickets',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('payment_id', sa.Uuid(), nullable=False),
        sa.Column('event_id', sa.Uuid(), nullable=False),
        sa.Column('access_token', sa.Uuid(), nullable=False, unique=True),
        sa.Column('qr_token', sa.Uuid(), nullable=False, unique=True),
        sa.Column('status', sa.VARCHAR(length=20), nullable=False, server_default='active'),
        sa.Column('buyer_name', sa.VARCHAR(length=100), nullable=False),
        sa.Column('buyer_lastname', sa.VARCHAR(length=100), nullable=False),
        sa.Column('buyer_email', sa.VARCHAR(length=255), nullable=False),
        sa.Column('used_at', sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['payment_id'], ['payments.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['event_id'], ['events.id'], ondelete='CASCADE'),
        sa.CheckConstraint("status IN ('active', 'used', 'cancelled')", name='ck_tickets_status_valid'),
    )
    op.create_index('ix_tickets_payment_id', 'tickets', ['payment_id'])
    op.create_index('ix_tickets_event_id', 'tickets', ['event_id'])
    op.create_index('ix_tickets_status', 'tickets', ['status'])

    op.execute(
        "INSERT INTO events (id, name, date, time, location, capacity, reserved_quantity, price, created_at, updated_at) "
        "VALUES ('a1b2c3d4-e5f6-7890-abcd-ef1234567890', 'Festival Wachín', '2026-11-07', '16:00:00', 'Villa Amelia', 150, 0, 7000.00, now(), now())"
    )


def downgrade():
    op.drop_table('tickets')
    op.drop_table('payments')
    op.drop_table('events')
