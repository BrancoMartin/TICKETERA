"""The seed loads the definitive data of the Festival Wachín event (owner, 2026-12-12).

S3: 27 February 2027, 100 people, 8000 pesos. S4: published, sales opened by hand.
"""

from __future__ import annotations

import importlib.util
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from factories import make_event
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models import Event, EventAuditLog

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "seed_festival_wachin.py"


def load_seed():
    spec = importlib.util.spec_from_file_location("seed_festival_wachin", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def festival(db: Session) -> Event:
    return db.scalar(select(Event).where(Event.slug == "festival-wachin"))


def assert_definitive(event: Event) -> None:
    assert event.event_date == date(2027, 2, 27)
    assert event.capacity == 100
    assert event.price == Decimal("8000.00")
    assert event.is_published is True
    assert event.sales_status == "scheduled"
    assert event.sale_starts_at is None
    assert event.sale_ends_at is None


def test_creates_the_event_with_the_definitive_data(db_session: Session) -> None:
    seed = load_seed()

    assert seed.seed(db_session) == "created"
    db_session.flush()

    assert_definitive(festival(db_session))


def test_moves_an_existing_event_without_sales_to_the_definitive_data(db_session: Session) -> None:
    db_session.add(
        make_event(
            slug="festival-wachin",
            name="Festival Wachín",
            event_date=date(2026, 11, 7),
            capacity=150,
            price=Decimal("7000.00"),
            sales_status="on_sale",
            is_published=True,
        )
    )
    db_session.flush()
    before = festival(db_session).version
    seed = load_seed()

    assert seed.seed(db_session) == "updated"
    db_session.flush()

    event = festival(db_session)
    db_session.refresh(event)
    assert_definitive(event)
    assert event.version == before + 1
    audit = db_session.scalars(
        select(EventAuditLog).where(EventAuditLog.event_id == event.id, EventAuditLog.action == "event.update")
    ).all()
    assert len(audit) == 1


def test_running_it_again_changes_nothing(db_session: Session) -> None:
    seed = load_seed()
    seed.seed(db_session)
    db_session.flush()
    version = festival(db_session).version

    assert seed.seed(db_session) == "unchanged"
    db_session.flush()

    assert festival(db_session).version == version


@pytest.mark.parametrize("counter", ["sold_quantity", "reserved_quantity"])
def test_never_rewrites_an_event_that_already_has_buyers(db_session: Session, counter: str) -> None:
    db_session.add(
        make_event(
            slug="festival-wachin",
            event_date=date(2026, 11, 7),
            capacity=150,
            price=Decimal("7000.00"),
            sales_status="on_sale",
            is_published=True,
            **{counter: 3},
        )
    )
    db_session.flush()
    seed = load_seed()

    with pytest.raises(seed.SeedRefused):
        seed.seed(db_session)

    event = festival(db_session)
    db_session.refresh(event)
    assert event.capacity == 150
    assert event.price == Decimal("7000.00")
    assert event.sales_status == "on_sale"
