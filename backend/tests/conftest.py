"""Shared pytest fixtures backed by a disposable PostgreSQL database.

The integration tests run against the database named by ``TEST_DATABASE_URL``
(default ``postgresql+psycopg2://postgres@127.0.0.1:54329/fw_test``). The schema
is rebuilt once per session with ``alembic upgrade head``; every test runs inside
an outer transaction that is rolled back on teardown.

Safety guard: the database name must end with ``_test`` so the suite can never
wipe a development or production database.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session

DEFAULT_TEST_DATABASE_URL = "postgresql+psycopg2://postgres@127.0.0.1:54329/fw_test"
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_DATABASE_URL)
REPO_ROOT = Path(__file__).resolve().parents[2]

_test_url = make_url(TEST_DATABASE_URL)
if not _test_url.drivername.startswith("postgresql"):
    raise pytest.UsageError("TEST_DATABASE_URL must point to PostgreSQL")
if not (_test_url.database or "").endswith("_test"):
    raise pytest.UsageError(
        "TEST_DATABASE_URL database name must end with '_test' (refusing to touch it)"
    )

# The application under test always runs with the test profile and the test DB.
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = TEST_DATABASE_URL


def alembic_config(database_url: str):
    """Build an Alembic config for the repository migrations and a target DB."""
    from alembic.config import Config

    config = Config(str(REPO_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(REPO_ROOT / "alembic"))
    config.attributes["database_url"] = database_url
    config.attributes["skip_logging_config"] = True
    return config


@contextmanager
def preserved_environment() -> Iterator[None]:
    """Undo the variables that ``alembic/env.py`` loads from ``backend/.env``.

    That file may hold real credentials; no test may see them.
    """
    before = dict(os.environ)
    try:
        yield
    finally:
        os.environ.clear()
        os.environ.update(before)


@pytest.fixture(autouse=True)
def _isolated_process(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """No test inherits local credentials nor reaches the network."""
    import httpx

    def refuse(self, request):
        raise AssertionError(f"a test tried to reach {request.url.host}")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", refuse)
    with preserved_environment():
        yield


def reset_schema(engine: Engine) -> None:
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))


@pytest.fixture(scope="session")
def migrated_engine() -> Iterator[Engine]:
    from alembic import command

    engine = create_engine(TEST_DATABASE_URL, future=True)
    reset_schema(engine)
    with preserved_environment():
        command.upgrade(alembic_config(TEST_DATABASE_URL), "head")
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def db_session(migrated_engine: Engine) -> Iterator[Session]:
    """Session bound to an outer transaction that is always rolled back."""
    connection = migrated_engine.connect()
    outer = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        outer.rollback()
        connection.close()


@pytest.fixture
def client(migrated_engine: Engine, db_session: Session):
    from fastapi.testclient import TestClient

    from src.config import load_settings
    from src.database import get_db
    from src.main import create_app

    app = create_app(load_settings(env_file=None))  # never the local .env

    def _override_get_db() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


# --- Administrative authentication (D-11). Every value below is TEST DATA. ---------------

ADMIN_TEST_USER = "owner-test"
ADMIN_TEST_PASSWORD = "synthetic-admin-password-0123"
SCANNER_TEST_SECRET = "synthetic-scanner-secret-0123456789"


@pytest.fixture(scope="session")
def admin_credential_hash() -> str:
    """Argon2id hash of the synthetic admin password (cheap parameters for tests)."""
    from argon2 import PasswordHasher

    return PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1).hash(ADMIN_TEST_PASSWORD)


@pytest.fixture
def admin_settings(admin_credential_hash: str):
    from src.config import Settings

    return Settings(  # type: ignore[call-arg]
        _env_file=None,
        APP_ENV="test",
        DATABASE_URL=TEST_DATABASE_URL,
        ADMIN_USER=ADMIN_TEST_USER,
        ADMIN_CREDENTIAL_HASH=admin_credential_hash,
        SCANNER_SECRET=SCANNER_TEST_SECRET,
    )


@pytest.fixture
def admin_client(migrated_engine: Engine, db_session: Session, admin_settings):
    """HTTPS test client (the session cookie is always ``Secure``), not logged in."""
    from fastapi.testclient import TestClient

    from src.database import get_db
    from src.main import create_app

    app = create_app(admin_settings)

    def _override_get_db() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app, base_url="https://testserver", raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def admin(admin_client):
    """HTTPS test client with a valid administrative session cookie."""
    response = admin_client.post(
        "/v1/admin/session", json={"username": ADMIN_TEST_USER, "password": ADMIN_TEST_PASSWORD}
    )
    assert response.status_code == 200, response.text
    return admin_client


# --- Payment provider (no network). Every value below is TEST DATA. --------------------

WEBHOOK_TEST_SECRET = "synthetic-webhook-secret-0123456789"


class FakeProvider:
    """In-memory Mercado Pago stand-in: preferences and payments by id."""

    def __init__(self) -> None:
        self.payments: dict = {}
        self.preferences: list = []
        self.fail_preference = False
        self.fail_lookup = False
        # Refunds: every call as (payment id, amount, idempotency key); the next calls
        # raise ``refund_failures`` in order; an approved refund settles the payment at
        # once unless ``refund_settles`` is false.
        self.refunds: list = []
        self.refund_failures: list = []
        self.refund_settles = True
        self.refund_status = "approved"

    def checkout_url(self, preference_id: str) -> str:
        return f"https://checkout.test.invalid/redirect?pref_id={preference_id}"

    def create_preference(self, request):
        from src.services.mercadopago import CreatedPreference, ProviderError

        if self.fail_preference:
            raise ProviderError("down")
        self.preferences.append(request)
        preference_id = f"pref-{len(self.preferences)}"
        return CreatedPreference(id=preference_id, checkout_url=self.checkout_url(preference_id))

    def set_payment(self, payment_id: str, status: str, external_reference, amount, **extra):
        from decimal import Decimal

        from src.services.mercadopago import ProviderPayment

        self.payments[payment_id] = ProviderPayment(
            id=payment_id,
            status=status,
            external_reference=str(external_reference) if external_reference else None,
            transaction_amount=Decimal(str(amount)) if amount is not None else None,
            currency_id=extra.get("currency_id", "ARS"),
            transaction_amount_refunded=Decimal(str(extra.get("refunded", "0"))),
        )
        return self.payments[payment_id]

    def get_payment(self, provider_payment_id: str):
        from src.services.mercadopago import ProviderError, ProviderNotFound

        if self.fail_lookup:
            raise ProviderError("down")
        if provider_payment_id not in self.payments:
            raise ProviderNotFound("missing")
        return self.payments[provider_payment_id]

    def search_payments(self, external_reference: str):
        if self.fail_lookup:
            from src.services.mercadopago import ProviderError

            raise ProviderError("down")
        return [p for p in self.payments.values() if p.external_reference == external_reference]

    def create_refund(self, merchant_payment_id: str, amount, idempotency_key: str):
        from dataclasses import replace

        from src.services.mercadopago import ProviderNotFound, ProviderRefund

        self.refunds.append((merchant_payment_id, amount, idempotency_key))
        if self.refund_failures:
            raise self.refund_failures.pop(0)
        if merchant_payment_id not in self.payments:
            raise ProviderNotFound("missing")
        if self.refund_settles and self.refund_status == "approved":
            charged = self.payments[merchant_payment_id]
            self.payments[merchant_payment_id] = replace(
                charged, status="refunded", transaction_amount_refunded=charged.transaction_amount
            )
        return ProviderRefund(id=f"refund-{len(self.refunds)}", status=self.refund_status)


@pytest.fixture
def fake_provider() -> FakeProvider:
    return FakeProvider()


@pytest.fixture
def shop_settings(admin_credential_hash: str):
    from src.config import Settings

    return Settings(  # type: ignore[call-arg]
        _env_file=None,
        APP_ENV="test",
        DATABASE_URL=TEST_DATABASE_URL,
        BACKEND_PUBLIC_URL="https://api.test.invalid",
        FRONTEND_PUBLIC_URL="https://shop.test.invalid",
        MERCADO_PAGO_WEBHOOK_SECRET=WEBHOOK_TEST_SECRET,
        ADMIN_USER=ADMIN_TEST_USER,
        ADMIN_CREDENTIAL_HASH=admin_credential_hash,
        SCANNER_SECRET=SCANNER_TEST_SECRET,
    )


@pytest.fixture
def shop(migrated_engine: Engine, db_session: Session, shop_settings, fake_provider):
    """HTTPS client with the fake payment provider and a webhook secret."""
    from fastapi.testclient import TestClient

    from src.database import get_db
    from src.main import create_app

    app = create_app(shop_settings)
    app.state.payment_provider = fake_provider

    def _override_get_db() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app, base_url="https://testserver", raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def on_sale_event(db_session: Session):
    from factories import make_event

    event = make_event(is_published=True, sales_status="on_sale", capacity=10, max_tickets_per_purchase=5)
    db_session.add(event)
    db_session.commit()
    return event


@pytest.fixture(autouse=True)
def _reset_login_throttle():
    from src.api import admin_session

    admin_session._failed_logins.clear()
    yield
    admin_session._failed_logins.clear()


@pytest.fixture
def committed(migrated_engine: Engine):
    """``(session factory, event ids)`` for tests that need really committed data.

    Independent connections (one per thread) cannot share the rollback-only
    ``db_session``; the rows of every registered event are deleted on teardown.
    """
    import uuid

    from sqlalchemy import delete, select
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import NullPool

    from src.models import (
        EmailOutbox,
        Event,
        EventAuditLog,
        Payment,
        PaymentEvent,
        Refund,
        RefundLink,
        Ticket,
        WebhookEvent,
    )

    engine = create_engine(TEST_DATABASE_URL, poolclass=NullPool)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    event_ids: list[uuid.UUID] = []
    try:
        yield factory, event_ids
    finally:
        with factory() as db:
            payment_ids = select(Payment.id).where(Payment.event_id.in_(event_ids))
            for model in (PaymentEvent, EmailOutbox, Ticket, Refund, RefundLink):
                db.execute(delete(model).where(model.payment_id.in_(payment_ids)))
            db.execute(delete(WebhookEvent))
            for model in (Payment, EventAuditLog):
                db.execute(delete(model).where(model.event_id.in_(event_ids)))
            db.execute(delete(Event).where(Event.id.in_(event_ids)))
            db.commit()
        engine.dispose()
