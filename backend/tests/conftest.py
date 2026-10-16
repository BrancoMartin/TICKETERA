import os

os.environ["DATABASE_URL"] = "sqlite+pysqlite:///./.pytest_festival.db"
os.environ.setdefault("SCANNER_SECRET", "test-scanner-secret")
os.environ["MERCADO_PAGO_WEBHOOK_SECRET"] = ""

import uuid  # noqa: E402
from datetime import date, time  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from src.database import Base, SessionLocal, engine  # noqa: E402
from src.main import app  # noqa: E402
from src.models import Event  # noqa: E402

EVENT_ID = uuid.UUID("a1b2c3d4-e5f6-7890-abcd-ef1234567890")


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        db.add(
            Event(
                id=EVENT_ID,
                name="Festival Wachín",
                date=date(2026, 11, 7),
                time=time(16, 0),
                location="Villa Amelia",
                capacity=150,
                reserved_quantity=0,
                price=7000.00,
            )
        )
        db.commit()
    finally:
        db.close()

    yield

    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
