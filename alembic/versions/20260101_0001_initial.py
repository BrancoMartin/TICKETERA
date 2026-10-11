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
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('name', sa.VARCHAR(length=255), nullable=False),
        sa.Column('date', sa.DATE(), nullable=False),
        sa.Column('time', sa.TIME(), nullable=False),
        sa.Column('location', sa.VARCHAR(length=255), nullable=False),
        sa.Column('capacity', sa.INTEGER(), nullable=False),
        sa.Column('reserved_quantity', sa.INTEGER(), nullable=False, server_default=sa.text('0')),
        sa.Column('price', sa.NUMERIC(precision=10, scale=2), nullable=False),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('updated_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_table(
        'payments',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('buyer_name', sa.VARCHAR(length=100), nullable=False),
        sa.Column('buyer_lastname', sa.VARCHAR(length=100), nullable=False),
        sa.Column('buyer_email', sa.VARCHAR(length=255), nullable=False),
        sa.Column('quantity', sa.INTEGER(), nullable=False),
        sa.Column('amount', sa.NUMERIC(precision=10, scale=2), nullable=False),
        sa.Column('status', sa.Enum('pending', 'approved', 'rejected', 'refunded', name='payment_status'), nullable=False),
        sa.Column('merchant_payment_id', sa.VARCHAR(length=255), nullable=True),
        sa.Column('idempotency_key', sa.UUID(), nullable=False, unique=True),
        sa.Column('expires_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('updated_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('idempotency_key'),
    )
    op.create_table(
        'tickets',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('payment_id', sa.UUID(), nullable=False),
        sa.Column('event_id', sa.UUID(), nullable=False),
        sa.Column('access_token', sa.UUID(), nullable=False, unique=True),
        sa.Column('qr_token', sa.UUID(), nullable=False, unique=True),
        sa.Column('status', sa.Enum('active', 'used', 'cancelled', name='ticket_status'), nullable=False),
        sa.Column('buyer_name', sa.VARCHAR(length=100), nullable=False),
        sa.Column('buyer_lastname', sa.VARCHAR(length=100), nullable=False),
        sa.Column('buyer_email', sa.VARCHAR(length=255), nullable=False),
        sa.Column('used_at', sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('updated_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('access_token'),
        sa.UniqueConstraint('qr_token'),
        sa.ForeignKeyConstraint(['payment_id'], ['payments.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['event_id'], ['events.id'], ondelete='CASCADE'),
    )
# Seed data for events
    op.execute(
        "INSERT INTO events (id, name, date, time, location, capacity, reserved_quantity, price, created_at, updated_at) "
        "VALUES ('a1b2c3d4-e5f6-7890-abcd-ef1234567890', 'Festival Wachín', '2026-11-07', '16:00:00', 'Villa Amelia', 150, 0, 7000.00, now(), now())"
    )


def downgrade():
    op.drop_table('tickets')
    op.drop_table('payments')
    op.drop_table('events')
