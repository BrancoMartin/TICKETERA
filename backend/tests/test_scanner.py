"""Entry validation with the scanner credential (T060, T061, T063; contracts.md §6).

Every value here is TEST DATA.
"""

from __future__ import annotations

import logging
import uuid
from collections import Counter

import pytest
from concurrency import run_in_threads
from conftest import SCANNER_TEST_SECRET
from factories import make_event, make_payment, make_ticket
from sqlalchemy import func, select

from src.models import Event, Ticket
from src.services.entry import validate_entry

SCANNER = {"Authorization": f"Bearer {SCANNER_TEST_SECRET}"}


@pytest.fixture
def door(db_session):
    """An event with the validation enabled and one active ticket."""
    event = make_event(is_published=True, sales_status="closed", validation_enabled=True, sold_quantity=1)
    db_session.add(event)
    db_session.flush()
    payment = make_payment(
        event, quantity=1, status="approved", reservation_status="converted", merchant_payment_id="mp-door"
    )
    db_session.add(payment)
    db_session.flush()
    ticket = make_ticket(payment)
    db_session.add(ticket)
    db_session.commit()
    return event, ticket


def scan(client, slug, token, headers=SCANNER):
    return client.post(f"/v1/events/{slug}/tickets/{token}/validate", headers=headers)


def current(db, ticket) -> Ticket:
    return db.get(Ticket, ticket.id, populate_existing=True)


def test_valid_ticket_is_consumed_once(admin_client, door, db_session):
    event, ticket = door
    response = scan(admin_client, event.slug, ticket.qr_token)
    assert response.status_code == 200
    assert response.json() == {
        "valid": True,
        "reason": "OK",
        "ticket_status": "used",
        "ticket_ref": ticket.id.hex[:10],
        "event": {"slug": event.slug, "name": event.name},
        "message": "Entrada validada - acceso permitido",
    }
    assert response.headers["cache-control"] == "no-store"
    first_use = current(db_session, ticket).used_at
    assert first_use is not None

    again = scan(admin_client, event.slug, ticket.qr_token)
    assert (again.status_code, again.json()["valid"], again.json()["reason"]) == (200, False, "ALREADY_USED")
    assert again.json()["ticket_status"] == "used"
    assert current(db_session, ticket).used_at == first_use
    # Entering never changes the units of the event.
    assert db_session.scalar(select(Event.sold_quantity).where(Event.id == event.id)) == 1


def test_cancelled_ticket_is_refused(admin_client, door, db_session):
    event, ticket = door
    current(db_session, ticket).status = "cancelled"
    db_session.commit()
    body = scan(admin_client, event.slug, ticket.qr_token).json()
    assert (body["valid"], body["reason"], body["ticket_status"]) == (False, "CANCELLED", "cancelled")
    assert current(db_session, ticket).used_at is None


def test_ticket_of_another_event_is_refused_without_its_data(admin_client, door, db_session, caplog):
    event, ticket = door
    other = make_event(name="Other Secret Event", validation_enabled=True)
    db_session.add(other)
    db_session.commit()
    with caplog.at_level(logging.WARNING):
        response = scan(admin_client, other.slug, ticket.qr_token)
    body = response.json()
    assert (response.status_code, body["valid"], body["reason"]) == (200, False, "WRONG_EVENT")
    assert body["event"] == {"slug": other.slug, "name": other.name}
    assert "ticket_ref" not in body and "ticket_status" not in body
    assert event.slug not in response.text
    assert current(db_session, ticket).status == "active"
    assert "scan_event_mismatch" in caplog.text
    assert str(ticket.qr_token) not in caplog.text


def test_unknown_or_malformed_token_is_not_found(admin_client, door):
    event, _ = door
    for token in (uuid.uuid4(), "not-a-token"):
        response = scan(admin_client, event.slug, token)
        assert response.status_code == 404
        assert (response.json()["valid"], response.json()["reason"]) == (False, "NOT_FOUND")


def test_the_access_token_is_not_a_scannable_code(admin_client, door, db_session):
    event, ticket = door
    assert scan(admin_client, event.slug, ticket.access_token).status_code == 404
    assert current(db_session, ticket).status == "active"


def test_validation_must_be_enabled_before_the_ticket_is_read(admin_client, door, db_session):
    event, ticket = door
    db_session.get(Event, event.id, populate_existing=True).validation_enabled = False
    db_session.commit()
    for token in (ticket.qr_token, uuid.uuid4()):
        response = scan(admin_client, event.slug, token)
        assert (response.status_code, response.json()["code"]) == (409, "VALIDATION_NOT_ENABLED")
    assert current(db_session, ticket).status == "active"


def test_unknown_event_is_not_found(admin_client, door):
    _, ticket = door
    response = scan(admin_client, "missing-event", ticket.qr_token)
    assert (response.status_code, response.json()["code"]) == (404, "NOT_FOUND")


@pytest.mark.parametrize("change", [{"is_published": False}, {"sales_status": "paused"}])
def test_publication_and_sales_do_not_affect_the_entry(admin_client, door, db_session, change):
    event, ticket = door
    row = db_session.get(Event, event.id, populate_existing=True)
    for key, value in change.items():
        setattr(row, key, value)
    db_session.commit()
    assert scan(admin_client, event.slug, ticket.qr_token).json()["reason"] == "OK"


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}, {"Authorization": "Basic abc"}])
def test_scanner_credential_is_required(admin_client, door, db_session, headers):
    event, ticket = door
    response = scan(admin_client, event.slug, ticket.qr_token, headers=headers)
    assert (response.status_code, response.json()["code"]) == (401, "UNAUTHORIZED")
    assert current(db_session, ticket).status == "active"


def test_the_admin_session_is_not_a_scanner_credential(admin, door):
    event, ticket = door
    assert scan(admin, event.slug, ticket.qr_token, headers={}).status_code == 401


def test_without_a_configured_secret_every_credential_is_refused(client, door):
    event, ticket = door
    assert scan(client, event.slug, ticket.qr_token).status_code == 401


def test_response_has_no_personal_data(admin_client, door):
    event, ticket = door
    text = scan(admin_client, event.slug, ticket.qr_token).text
    for value in (ticket.buyer_email, "Buyer", str(ticket.access_token), str(ticket.id), str(ticket.qr_token)):
        assert value not in text


def test_route_without_event_context_never_validates(admin_client, door, db_session):
    _, ticket = door
    response = admin_client.post(f"/v1/tickets/{ticket.qr_token}/validate", headers=SCANNER)
    assert (response.status_code, response.json()["code"]) == (409, "EVENT_CONTEXT_REQUIRED")
    assert db_session.scalar(select(func.count()).select_from(Ticket).where(Ticket.status == "used")) == 0


def test_simultaneous_scans_let_only_one_person_in(committed):
    """SC-009: the same QR shown at several doors at the same time."""
    factory, event_ids = committed
    with factory() as db:
        event = make_event(validation_enabled=True, sold_quantity=1)
        db.add(event)
        db.flush()
        payment = make_payment(
            event, quantity=1, status="approved", reservation_status="converted", merchant_payment_id="mp-race"
        )
        db.add(payment)
        db.flush()
        ticket = make_ticket(payment)
        db.add(ticket)
        db.commit()
        event_ids.append(event.id)

    def attempt() -> str:
        with factory() as db:
            result = validate_entry(db, event.slug, str(ticket.qr_token))
            db.commit()
            return result.reason

    assert Counter(run_in_threads(20, attempt)) == {"OK": 1, "ALREADY_USED": 19}
