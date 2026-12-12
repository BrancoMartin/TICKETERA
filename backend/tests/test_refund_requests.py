"""Refund requested by the buyer while the event is suspended or postponed (S2, T4; A1-A3, A6, A7).

Every value here is TEST DATA.
"""

from __future__ import annotations

import hashlib
import json
import logging
from contextlib import nullcontext
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from factories import make_event
from refund_helpers import (
    BUYER,
    OWNER,
    TOTAL,
    history,
    outbox,
    paid,
    payment,
    refund_of,
    refunds,
    ticket_statuses,
    worker_for,
)
from sqlalchemy import func, select, update
from test_payment_flow import RecordingSender, deliver, tickets_of
from test_reconciliation import login

from src.models import Event, RefundLink, Ticket
from src.services.outbox import send_pending

LINK_PREFIX = "https://shop.test.invalid/devolucion/"
PRIVATE = {"cache-control": "no-store", "referrer-policy": "no-referrer"}
TEMPLATE_LINK = "refund_link"
TEMPLATE_ALERT = "refund_alert"


@pytest.fixture
def settings(shop):
    settings = shop.app.state.settings
    settings.ALERT_EMAIL = OWNER
    settings.RATE_LIMIT_PURCHASE_EMAIL = 1000
    settings.RATE_LIMIT_REFUND_REQUEST_IP = 1000
    settings.RATE_LIMIT_REFUND_REQUEST_EMAIL = 1000
    return settings


def set_event(db, event, **values) -> None:
    db.execute(update(Event).where(Event.id == event.id).values(**values))
    db.commit()


def suspend(db, event) -> None:
    set_event(db, event, occurrence_status="suspended")


def ask(shop, event, email=BUYER):
    return shop.post(f"/v1/events/{event.slug}/refund-requests", json={"email": email})


def links(db) -> list:
    db.expire_all()
    return list(db.scalars(select(RefundLink)))


def token_of(db, payment_id) -> str:
    """The plain token only exists in the queued email (A1)."""
    (row,) = [item for item in outbox(db, TEMPLATE_LINK) if item.payment_id == payment_id]
    link = row.payload["link"]
    assert link.startswith(LINK_PREFIX)
    return link.removeprefix(LINK_PREFIX)


def view(shop, token):
    return shop.get(f"/v1/refund-requests/{token}")


def confirm(shop, token):
    return shop.post(f"/v1/refund-requests/{token}/confirm")


def assert_private(response) -> None:
    for header, value in PRIVATE.items():
        assert response.headers[header] == value


def requested_link(shop, db, event, provider, charge="mp-1", email=BUYER):
    payment_id = paid(shop, event, provider, charge, email=email)
    suspend(db, event)
    assert ask(shop, event, email).status_code == 202
    return payment_id, token_of(db, payment_id)


# --- The button: refund_requests_open --------------------------------------------------------------


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ({}, False),
        ({"occurrence_status": "suspended"}, True),
        ({"occurrence_status": "postponed", "event_date": None}, True),
        ({"occurrence_status": "suspended", "sales_status": "cancelled"}, False),
        ({"occurrence_status": "suspended", "event_date": date(2020, 1, 1)}, False),  # access ended
    ],
)
def test_the_public_event_says_when_refund_requests_are_open(shop, db_session, on_sale_event, values, expected):
    set_event(db_session, on_sale_event, **values)

    detail = shop.get(f"/v1/events/{on_sale_event.slug}").json()
    (item,) = shop.get("/v1/events").json()["items"]

    assert detail["refund_requests_open"] is expected
    assert item["refund_requests_open"] is expected


# --- Request by email -------------------------------------------------------------------------------


def test_an_unknown_email_gets_the_same_answer_and_nothing_is_queued(
    shop, db_session, on_sale_event, fake_provider, settings
):
    paid(shop, on_sale_event, fake_provider, "mp-1")
    suspend(db_session, on_sale_event)

    unknown = ask(shop, on_sale_event, "nobody@example.com")
    known = ask(shop, on_sale_event, BUYER)

    assert (unknown.status_code, unknown.json()) == (202, {"status": "accepted"})
    assert (known.status_code, known.json()) == (202, {"status": "accepted"})
    assert len(links(db_session)) == 1
    assert [row.recipient for row in outbox(db_session, TEMPLATE_LINK)] == [BUYER]


def test_an_eligible_email_gets_one_single_use_link_per_purchase(
    shop, db_session, on_sale_event, fake_provider, settings, shop_settings
):
    first = paid(shop, on_sale_event, fake_provider, "mp-1")
    second = paid(shop, on_sale_event, fake_provider, "mp-2", quantity=1)
    other = paid(shop, on_sale_event, fake_provider, "mp-3", email="other@example.com")
    suspend(db_session, on_sale_event)
    asked_at = datetime.now(UTC)

    response = ask(shop, on_sale_event, " ANA@Example.com ")

    assert (response.status_code, response.json()) == (202, {"status": "accepted"})
    stored = {row.payment_id: row for row in links(db_session)}
    assert set(stored) == {first, second}
    emails = {row.payment_id: row for row in outbox(db_session, TEMPLATE_LINK)}
    assert set(emails) == {first, second}
    for payment_id in (first, second):
        token = token_of(db_session, payment_id)
        assert len(token) >= 40
        # Only the hash is stored (A1).
        assert stored[payment_id].token_hash == hashlib.sha256(token.encode()).hexdigest()
        lifetime = stored[payment_id].expires_at - asked_at
        assert timedelta(hours=23, minutes=59) < lifetime <= timedelta(hours=24, minutes=1)
        assert stored[payment_id].used_at is None
        assert emails[payment_id].recipient == BUYER
    assert emails[second].payload["quantity"] == 1
    assert other not in emails
    assert refunds(db_session) == []

    sender = RecordingSender()
    send_pending(lambda: nullcontext(db_session), shop_settings, sender)
    messages = [m for m in sender.messages if "devoluci" in m["Subject"].lower()]
    assert len(messages) == 2
    body = next(m for m in messages if "Entradas: 2" in m.get_content()).get_content()
    assert "Synthetic Test Event" in body and "2000.00 ARS" in body
    assert LINK_PREFIX in body and "24 horas" in body
    # After sending, the plain token no longer exists anywhere in the database.
    assert all("link" not in row.payload for row in outbox(db_session, TEMPLATE_LINK))


def test_a_new_request_replaces_the_previous_link(shop, db_session, on_sale_event, fake_provider, settings):
    payment_id, old = requested_link(shop, db_session, on_sale_event, fake_provider)

    assert ask(shop, on_sale_event).status_code == 202

    new = token_of(db_session, payment_id)
    assert new != old
    (stored,) = links(db_session)
    assert stored.token_hash == hashlib.sha256(new.encode()).hexdigest()
    assert len(outbox(db_session, TEMPLATE_LINK)) == 1
    assert view(shop, old).status_code == 404
    assert view(shop, new).status_code == 200


def test_the_request_validates_event_and_email(shop, db_session, on_sale_event, settings):
    db_session.add(make_event(slug="hidden-event", is_published=False))
    db_session.commit()

    not_open = ask(shop, on_sale_event)
    suspend(db_session, on_sale_event)
    invalid = ask(shop, on_sale_event, "not-an-email")
    missing = shop.post(f"/v1/events/{on_sale_event.slug}/refund-requests", json={})
    unknown = shop.post("/v1/events/missing-event/refund-requests", json={"email": BUYER})
    hidden = shop.post("/v1/events/hidden-event/refund-requests", json={"email": BUYER})

    assert (not_open.status_code, not_open.json()["code"]) == (409, "REFUNDS_NOT_OPEN")
    assert (invalid.status_code, invalid.json()["code"]) == (400, "INVALID_EMAIL")
    assert (missing.status_code, missing.json()["code"]) == (400, "INVALID_EMAIL")
    assert (unknown.status_code, unknown.json()["code"]) == (404, "NOT_FOUND")
    assert (hidden.status_code, hidden.json()["code"]) == (404, "NOT_FOUND")


def test_requests_are_limited_per_address_and_per_email(shop, db_session, on_sale_event, settings):
    suspend(db_session, on_sale_event)
    settings.RATE_LIMIT_REFUND_REQUEST_EMAIL = 3
    by_email = [ask(shop, on_sale_event, "same@example.com").status_code for _ in range(4)]
    other = ask(shop, on_sale_event, "different@example.com")

    settings.RATE_LIMIT_REFUND_REQUEST_IP = 5
    shop.app.state.rate_limiter = type(shop.app.state.rate_limiter)()
    by_address = [ask(shop, on_sale_event, f"user{i}@example.com").status_code for i in range(6)]

    assert by_email == [202, 202, 202, 429]
    assert other.status_code == 202
    assert by_address == [202, 202, 202, 202, 202, 429]
    limited = ask(shop, on_sale_event, "same@example.com")
    assert limited.json()["code"] == "RATE_LIMITED"


def test_the_email_limit_lasts_one_hour(shop, db_session, on_sale_event, settings):
    suspend(db_session, on_sale_event)
    settings.RATE_LIMIT_REFUND_REQUEST_EMAIL = 1
    ask(shop, on_sale_event, "same@example.com")

    limited = ask(shop, on_sale_event, "same@example.com")

    assert limited.status_code == 429
    assert 60 < int(limited.headers["retry-after"]) <= 3600


def test_a_purchase_that_cannot_be_refunded_gets_no_link(shop, db_session, on_sale_event, fake_provider, settings):
    used = paid(shop, on_sale_event, fake_provider, "mp-1")
    db_session.execute(
        update(Ticket).where(Ticket.payment_id == used, Ticket.ticket_sequence == 1).values(
            status="used", used_at=func.now()
        )
    )
    db_session.commit()
    suspend(db_session, on_sale_event)

    assert ask(shop, on_sale_event).status_code == 202

    assert links(db_session) == [] and outbox(db_session, TEMPLATE_LINK) == []


# --- The link -----------------------------------------------------------------------------------------


def test_the_link_shows_the_purchase_without_buyer_data(shop, db_session, on_sale_event, fake_provider, settings):
    _, token = requested_link(shop, db_session, on_sale_event, fake_provider)

    response = view(shop, token)

    assert response.status_code == 200
    assert response.json() == {
        "event": {
            "slug": on_sale_event.slug,
            "name": "Synthetic Test Event",
            "event_date": "2030-01-15",
            "start_time": "20:00:00",
            "timezone": "America/Argentina/Buenos_Aires",
        },
        "quantity": 2,
        "amount": TOTAL,
        "currency": "ARS",
        "status": "awaiting_confirmation",
    }
    assert BUYER not in response.text and "Ana" not in response.text
    assert_private(response)


def test_confirming_requests_the_refund_once_and_alerts_the_owner(
    shop, db_session, on_sale_event, fake_provider, settings
):
    payment_id, token = requested_link(shop, db_session, on_sale_event, fake_provider)

    first = confirm(shop, token)
    second = confirm(shop, token)

    assert (first.status_code, first.json()) == (202, {"status": "requested"})
    assert (second.status_code, second.json()) == (200, {"status": "requested"})
    assert_private(first)
    (refund,) = refunds(db_session)
    assert (refund.payment_id, refund.origin, refund.status, refund.amount) == (
        payment_id,
        "buyer_request",
        "pending",
        Decimal(TOTAL),
    )
    (stored,) = links(db_session)
    assert stored.used_at is not None
    assert history(db_session, payment_id, "REFUND_REQUESTED") == 1
    (alert,) = outbox(db_session, TEMPLATE_ALERT)
    assert (alert.recipient, alert.payload["reason"]) == (OWNER, "BUYER_REFUND_REQUESTED")
    assert BUYER not in json.dumps(alert.payload) and "Ana" not in json.dumps(alert.payload)
    assert view(shop, token).json()["status"] == "requested"
    # Tickets stay valid until Mercado Pago confirms the refund (D-06).
    assert ticket_statuses(db_session, payment_id) == ["active", "active"]
    # A purchase with a refund in course gets no new link.
    assert ask(shop, on_sale_event).status_code == 202
    assert links(db_session)[0].token_hash == stored.token_hash


def test_a_used_ticket_makes_the_purchase_not_eligible(shop, db_session, on_sale_event, fake_provider, settings):
    payment_id, token = requested_link(shop, db_session, on_sale_event, fake_provider)
    ticket = tickets_of(db_session, payment_id)[0]
    ticket.status, ticket.used_at = "used", datetime.now(UTC)
    db_session.commit()

    shown = view(shop, token).json()
    refused = confirm(shop, token)

    assert (shown["status"], shown["reason"]) == ("not_eligible", "TICKETS_USED")
    assert (refused.status_code, refused.json()["code"]) == (409, "REFUND_NOT_ELIGIBLE")
    assert refused.json()["details"] == {"reason": "TICKETS_USED"}
    assert refunds(db_session) == []
    assert outbox(db_session, TEMPLATE_ALERT) == []


@pytest.mark.parametrize(
    ("values", "reason"),
    [
        ({"occurrence_status": "scheduled"}, "EVENT_NOT_ELIGIBLE"),
        ({"event_date": date(2020, 1, 1)}, "ACCESS_ENDED"),
    ],
)
def test_an_event_that_is_no_longer_refundable_refuses_the_link(
    shop, db_session, on_sale_event, fake_provider, settings, values, reason
):
    _, token = requested_link(shop, db_session, on_sale_event, fake_provider)
    set_event(db_session, on_sale_event, **values)

    shown = view(shop, token).json()
    refused = confirm(shop, token)

    assert (shown["status"], shown["reason"]) == ("not_eligible", reason)
    assert (refused.status_code, refused.json()["details"]) == (409, {"reason": reason})
    assert refunds(db_session) == []


def test_a_payment_that_is_no_longer_approved_is_not_refundable(
    shop, db_session, on_sale_event, fake_provider, settings
):
    payment_id, token = requested_link(shop, db_session, on_sale_event, fake_provider)
    fake_provider.set_payment("mp-1", "approved", payment_id, TOTAL, refunded="500.00")
    deliver(shop, "mp-1")

    assert view(shop, token).json()["reason"] == "PAYMENT_NOT_REFUNDABLE"
    assert confirm(shop, token).json()["details"] == {"reason": "PAYMENT_NOT_REFUNDABLE"}


def test_an_expired_link_answers_410(shop, db_session, on_sale_event, fake_provider, settings):
    _, token = requested_link(shop, db_session, on_sale_event, fake_provider)
    db_session.execute(update(RefundLink).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
    db_session.commit()

    for response in (view(shop, token), confirm(shop, token)):
        assert (response.status_code, response.json()["code"]) == (410, "REFUND_LINK_EXPIRED")
        assert_private(response)
    assert refunds(db_session) == []


def test_an_unknown_link_answers_404(shop, settings):
    for response in (view(shop, "x" * 43), confirm(shop, "x" * 43), view(shop, "y" * 500)):
        assert (response.status_code, response.json()["code"]) == (404, "NOT_FOUND")
        assert_private(response)


def test_the_link_is_limited_per_address(shop, settings):
    settings.RATE_LIMIT_REFUND_CONFIRM_IP = 2
    codes = [view(shop, "x" * 43).status_code, confirm(shop, "x" * 43).status_code, view(shop, "x" * 43).status_code]
    assert codes == [404, 404, 429]


def test_a_confirmed_buyer_refund_is_executed_by_the_worker(
    shop, db_session, on_sale_event, fake_provider, settings
):
    payment_id, token = requested_link(shop, db_session, on_sale_event, fake_provider)
    assert confirm(shop, token).status_code == 202

    worker_for(db_session, settings, fake_provider).run_round()

    assert refund_of(db_session, payment_id).status == "completed"
    assert payment(db_session, payment_id).status == "refunded"
    assert ticket_statuses(db_session, payment_id) == ["cancelled", "cancelled"]
    assert view(shop, token).json()["status"] == "refunded"
    assert confirm(shop, token).json() == {"status": "refunded"}
    login(shop)
    summary = shop.get(f"/v1/admin/events/{on_sale_event.slug}").json()["refund_summary"]
    assert summary == {"pending": 0, "submitted": 0, "completed": 1, "failed": 0}


def test_the_token_never_reaches_the_logs(shop, db_session, on_sale_event, fake_provider, settings, caplog):
    # The test client logs its own URLs. ``set_level`` also sets the capture handler level,
    # so the INFO level goes last.
    caplog.set_level(logging.WARNING, logger="httpx")
    caplog.set_level(logging.INFO)
    _, token = requested_link(shop, db_session, on_sale_event, fake_provider)
    view(shop, token)
    confirm(shop, token)

    routes = [getattr(record, "fields", {}).get("route") for record in caplog.records if record.name == "access"]
    assert "/v1/refund-requests/{token}" in routes
    assert "/v1/refund-requests/{token}/confirm" in routes
    assert token not in caplog.text and BUYER not in caplog.text
