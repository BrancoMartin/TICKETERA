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


def reset_schema(engine: Engine) -> None:
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))


@pytest.fixture(scope="session")
def migrated_engine() -> Iterator[Engine]:
    from alembic import command

    engine = create_engine(TEST_DATABASE_URL, future=True)
    reset_schema(engine)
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

    from src.database import get_db
    from src.main import create_app

    app = create_app()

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
