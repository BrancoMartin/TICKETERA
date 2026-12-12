"""Initial multi-event migration: single head, upgrade/downgrade, schema shape (T011, T014)."""

from __future__ import annotations

import uuid
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from conftest import TEST_DATABASE_URL, alembic_config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine, make_url

from src.database import Base

EXPECTED_TABLES = {
    "events",
    "payments",
    "tickets",
    "webhook_events",
    "email_outbox",
    "payment_events",
    "event_audit_log",
    "refunds",
    "refund_links",
}


@pytest.fixture
def scratch_database_url() -> Iterator[str]:
    """Create an isolated scratch database on the test server and always drop it."""
    base = make_url(TEST_DATABASE_URL)
    name = f"fw_migr_{uuid.uuid4().hex[:10]}_test"
    admin = create_engine(base.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    try:
        yield base.set(database=name).render_as_string(hide_password=False)
    finally:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


def _public_tables(engine: Engine) -> set[str]:
    return set(inspect(engine).get_table_names(schema="public"))


def test_migrations_have_a_single_head() -> None:
    script = ScriptDirectory.from_config(alembic_config(TEST_DATABASE_URL))
    heads = script.get_heads()
    assert heads == ["0004"]
    revisions = list(script.walk_revisions())
    assert [rev.revision for rev in revisions] == ["0004", "0003", "0002", "0001"]
    assert [rev.down_revision for rev in revisions] == ["0003", "0002", "0001", None]


def test_upgrade_downgrade_upgrade_on_scratch_database(scratch_database_url: str) -> None:
    config = alembic_config(scratch_database_url)
    engine = create_engine(scratch_database_url)
    try:
        command.upgrade(config, "head")
        assert _public_tables(engine) == EXPECTED_TABLES | {"alembic_version"}
        with engine.connect() as conn:
            assert conn.scalar(text("SELECT version_num FROM alembic_version")) == "0004"
            # The new database starts empty: no seed, no imported data.
            for table in EXPECTED_TABLES:
                assert conn.scalar(text(f"SELECT count(*) FROM {table}")) == 0

        command.downgrade(config, "base")
        assert _public_tables(engine) == {"alembic_version"}
        with engine.connect() as conn:
            assert conn.scalar(text("SELECT count(*) FROM alembic_version")) == 0
            assert (
                conn.scalar(
                    text("SELECT count(*) FROM pg_proc WHERE proname IN ('immutable_unaccent', 'tickets_event_matches_payment')")
                )
                == 0
            )
            assert (
                conn.scalar(
                    text("SELECT count(*) FROM pg_extension WHERE extname IN ('unaccent', 'pg_trgm')")
                )
                == 0
            )

        command.upgrade(config, "head")
        assert _public_tables(engine) == EXPECTED_TABLES | {"alembic_version"}
    finally:
        engine.dispose()


def test_models_match_migrated_schema(migrated_engine: Engine) -> None:
    with migrated_engine.connect() as conn:
        context = MigrationContext.configure(
            conn,
            opts={
                "compare_type": True,
                "compare_server_default": False,
                "include_name": lambda name, type_, parent: not (
                    type_ == "table" and name == "alembic_version"
                ),
            },
        )
        diff = compare_metadata(context, Base.metadata)
    assert diff == []


def test_check_constraints_match_models(migrated_engine: Engine) -> None:
    expected = {
        constraint.name
        for table in Base.metadata.tables.values()
        for constraint in table.constraints
        if constraint.__class__.__name__ == "CheckConstraint"
    }
    with migrated_engine.connect() as conn:
        actual = set(
            conn.scalars(
                text(
                    "SELECT conname FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace "
                    "WHERE n.nspname = 'public' AND c.contype = 'c'"
                )
            )
        )
    # The ticket/payment event coherence rule is a trigger, not a CHECK.
    assert actual == expected
    assert {
        "ck_payments_review_reason_valid",
        "ck_payments_review_resolution_valid",
        "ck_payments_reservation_coherence",
    } <= actual


def test_all_foreign_keys_are_restrict(migrated_engine: Engine) -> None:
    with migrated_engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT conname, confdeltype, confupdtype FROM pg_constraint c "
                "JOIN pg_namespace n ON n.oid = c.connamespace "
                "WHERE n.nspname = 'public' AND c.contype = 'f' ORDER BY conname"
            )
        ).all()
    assert [row.conname for row in rows] == [
        "fk_email_outbox_event_id_events",
        "fk_email_outbox_payment_id_payments",
        "fk_event_audit_log_event_id_events",
        "fk_payment_events_payment_id_payments",
        "fk_payments_event_id_events",
        "fk_refund_links_payment_id_payments",
        "fk_refunds_event_id_events",
        "fk_refunds_payment_id_payments",
        "fk_tickets_event_id_events",
        "fk_tickets_payment_id_payments",
    ]
    assert {row.confdeltype for row in rows} == {"r"}


def test_payment_status_is_varchar_24(migrated_engine: Engine) -> None:
    with migrated_engine.connect() as conn:
        row = conn.execute(
            text(
                "SELECT data_type, character_maximum_length FROM information_schema.columns "
                "WHERE table_name = 'payments' AND column_name = 'status'"
            )
        ).one()
        enum_types = conn.scalar(text("SELECT count(*) FROM pg_type WHERE typtype = 'e'"))
    assert tuple(row) == ("character varying", 24)
    assert enum_types == 0


def test_search_extensions_function_and_indexes_exist(migrated_engine: Engine) -> None:
    with migrated_engine.connect() as conn:
        extensions = set(conn.scalars(text("SELECT extname FROM pg_extension")))
        volatility = conn.scalar(
            text("SELECT provolatile FROM pg_proc WHERE proname = 'immutable_unaccent'")
        )
        indexes = {
            row.indexname: row.indexdef
            for row in conn.execute(
                text("SELECT indexname, indexdef FROM pg_indexes WHERE schemaname = 'public'")
            )
        }
    assert {"unaccent", "pg_trgm"} <= extensions
    assert volatility == "i"
    name_index = indexes["ix_payments_buyer_name_trgm"]
    lastname_index = indexes["ix_payments_buyer_lastname_trgm"]
    assert "USING gin" in name_index and "gin_trgm_ops" in name_index
    assert "lower(immutable_unaccent((buyer_name)::text))" in name_index
    assert "USING gin" in lastname_index and "gin_trgm_ops" in lastname_index
    assert "lower(immutable_unaccent((buyer_lastname)::text))" in lastname_index
    # 0002 dropped the single-published limit: several events can be published.
    assert "ux_events_single_published" not in indexes
    for name in (
        "uq_events_slug",
        "ix_events_is_published_sales_status",
        "ix_events_event_date",
        "ix_payments_event_id_status_created_at",
        "ix_payments_reservation_status_expires_at",
        "ix_payments_review_required_review_opened_at",
        "uq_payments_idempotency_key",
        "uq_payments_merchant_payment_id",
        "uq_tickets_payment_id_ticket_sequence",
        "uq_tickets_access_token",
        "uq_tickets_qr_token",
        "uq_webhook_events_provider_dedupe_key",
        "ix_webhook_events_external_reference",
        "ix_webhook_events_result_last_attempt_at",
        "uq_email_outbox_payment_id_template",
        "ix_email_outbox_status_next_attempt_at",
        "ix_email_outbox_status_locked_until",
        "ix_payment_events_payment_id_created_at",
        "ix_event_audit_log_event_id_created_at",
        "uq_refunds_payment_id",
        "ix_refunds_status_next_attempt_at",
        "ix_refunds_event_id_status",
        "uq_refund_links_payment_id",
        "uq_refund_links_token_hash",
    ):
        assert name in indexes, name


def test_accent_insensitive_partial_name_search(db_session) -> None:
    from factories import make_event, make_payment

    event = make_event()
    db_session.add(event)
    db_session.flush()
    db_session.add_all(
        [
            make_payment(event, buyer_name="José", buyer_lastname="Pérez"),
            make_payment(event, buyer_name="Ana", buyer_lastname="Gómez"),
        ]
    )
    db_session.flush()
    found = db_session.scalars(
        text(
            "SELECT buyer_lastname FROM payments "
            "WHERE lower(immutable_unaccent(buyer_lastname)) LIKE '%' || lower(immutable_unaccent(:q)) || '%'"
        ),
        {"q": "PEREZ"},
    ).all()
    assert found == ["Pérez"]


def test_downgrade_to_0001_refuses_with_several_published_events(scratch_database_url: str) -> None:
    config = alembic_config(scratch_database_url)
    engine = create_engine(scratch_database_url)
    insert = text(
        "INSERT INTO events (id, slug, name, venue_name, event_date, start_time, capacity, price, "
        "is_published, sales_status) VALUES (gen_random_uuid(), :slug, 'Event', 'Venue', "
        "'2030-01-01', '20:00', 10, 100, true, 'on_sale')"
    )
    try:
        command.upgrade(config, "head")
        with engine.begin() as conn:
            conn.execute(insert, {"slug": "first-published"})
            conn.execute(insert, {"slug": "second-published"})

        with pytest.raises(RuntimeError, match="2 events are published"):
            command.downgrade(config, "0001")

        with engine.connect() as conn:
            # One transaction for the whole downgrade: nothing was reverted.
            assert conn.scalar(text("SELECT version_num FROM alembic_version")) == "0004"
            assert conn.scalar(text("SELECT count(*) FROM events WHERE is_published")) == 2
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM events"))
        command.downgrade(config, "base")
    finally:
        engine.dispose()


def test_occurrence_migration_keeps_events_and_protects_its_downgrade(scratch_database_url: str) -> None:
    config = alembic_config(scratch_database_url)
    engine = create_engine(scratch_database_url)
    try:
        command.upgrade(config, "0002")
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO events (id, slug, name, venue_name, event_date, start_time, capacity, "
                    "price, is_published, sales_status) VALUES (gen_random_uuid(), 'existing', 'Event', "
                    "'Venue', '2030-01-01', '20:00', 10, 100, true, 'on_sale')"
                )
            )
        command.upgrade(config, "0003")
        with engine.begin() as conn:
            row = conn.execute(text("SELECT occurrence_status, event_date::text FROM events")).one()
            assert tuple(row) == ("scheduled", "2030-01-01")
            conn.execute(
                text("UPDATE events SET occurrence_status = 'postponed', event_date = NULL")
            )

        with pytest.raises(RuntimeError, match="1 events are suspended or postponed"):
            command.downgrade(config, "0002")

        with engine.begin() as conn:
            conn.execute(
                text("UPDATE events SET occurrence_status = 'scheduled', event_date = '2030-02-01'")
            )
        command.downgrade(config, "0002")
        with engine.connect() as conn:
            assert conn.scalar(text("SELECT event_date::text FROM events")) == "2030-02-01"
    finally:
        engine.dispose()


def test_refunds_migration_protects_its_downgrade(scratch_database_url: str) -> None:
    """Refunds still in course and the new review reasons cannot be represented by 0003."""
    config = alembic_config(scratch_database_url)
    engine = create_engine(scratch_database_url)
    event_id, payment_id = uuid.uuid4(), uuid.uuid4()
    try:
        command.upgrade(config, "head")
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO events (id, slug, name, venue_name, event_date, start_time, capacity, "
                    "price, is_published, sales_status) VALUES (:id, 'existing', 'Event', 'Venue', "
                    "'2030-01-01', '20:00', 10, 1000, true, 'cancelled')"
                ),
                {"id": event_id},
            )
            conn.execute(
                text(
                    "INSERT INTO payments (id, event_id, buyer_name, buyer_lastname, buyer_email, quantity, "
                    "unit_price, subtotal_amount, amount, pricing_snapshot, status, reservation_status, "
                    "idempotency_key, idempotency_payload_hash, expires_at, review_required, review_reason) "
                    "VALUES (:id, :event_id, 'Test', 'Buyer', 'buyer@test.invalid', 1, 1000, 1000, 1000, "
                    "'{}', 'approved', 'converted', gen_random_uuid(), repeat('0', 64), now(), true, "
                    "'REFUND_FAILED')"
                ),
                {"id": payment_id, "event_id": event_id},
            )
            conn.execute(
                text(
                    "INSERT INTO refunds (id, payment_id, event_id, origin, amount) "
                    "VALUES (gen_random_uuid(), :payment_id, :event_id, 'event_cancelled', 1000)"
                ),
                {"payment_id": payment_id, "event_id": event_id},
            )

        with pytest.raises(RuntimeError, match="1 refunds are pending or submitted"):
            command.downgrade(config, "0003")
        with engine.begin() as conn:
            conn.execute(text("UPDATE refunds SET status = 'failed'"))
        with pytest.raises(RuntimeError, match="1 payments have a review reason"):
            command.downgrade(config, "0003")
        with engine.connect() as conn:
            assert conn.scalar(text("SELECT version_num FROM alembic_version")) == "0004"

        with engine.begin() as conn:
            conn.execute(text("UPDATE payments SET review_reason = 'LATE_APPROVAL'"))
        command.downgrade(config, "0003")
        assert {"refunds", "refund_links"} & _public_tables(engine) == set()
        with engine.connect() as conn:
            assert conn.scalar(text("SELECT count(*) FROM payments")) == 1
        command.upgrade(config, "head")
        assert {"refunds", "refund_links"} <= _public_tables(engine)
    finally:
        engine.dispose()
