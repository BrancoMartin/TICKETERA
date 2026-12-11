"""Buyer listing of an event (T100, T103; contracts.md §7.9, FR-127, FR-128, D-21).

Every value here is TEST DATA.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from conftest import SCANNER_TEST_SECRET
from factories import make_event, make_payment, make_ticket
from sqlalchemy import select

from src.models import EventAuditLog

ITEM_FIELDS = {
    "payment_id",
    "buyer_name",
    "buyer_lastname",
    "buyer_email_masked",
    "created_at",
    "quantity",
    "payment_status",
    "active_tickets",
    "used_tickets",
    "cancelled_tickets",
}


def path(event) -> str:
    return f"/v1/admin/events/{event.slug}/buyers"


def reveals(db, event):
    return db.scalars(
        select(EventAuditLog).where(
            EventAuditLog.event_id == event.id, EventAuditLog.action == "buyer_email_revealed"
        )
    ).all()


@pytest.fixture
def buyers(db_session):
    """Three purchases of one event (newest first: José, María, Ana) and one of another event."""
    event, other = make_event(), make_event()
    db_session.add_all([event, other])
    db_session.flush()
    base = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    people = [
        ("Ana", "Pérez", "ana@test.invalid", "approved", event),
        ("María", "Núñez", "maria@test.invalid", "pending", event),
        ("José", "Pereyra", "jose@test.invalid", "approved", event),
        ("Ana", "Ajena", "other@test.invalid", "approved", other),
    ]
    payments = []
    for index, (name, lastname, email, status, owner) in enumerate(people):
        payment = make_payment(
            owner,
            buyer_name=name,
            buyer_lastname=lastname,
            buyer_email=email,
            quantity=3,
            status=status,
            reservation_status="converted" if status == "approved" else "held",
            merchant_payment_id=f"mp-{index}" if status == "approved" else None,
            created_at=base + timedelta(minutes=index),
        )
        payments.append(payment)
    db_session.add_all(payments)
    db_session.flush()
    for sequence, status in enumerate(("active", "used", "cancelled"), start=1):
        db_session.add(make_ticket(payments[0], ticket_sequence=sequence, status=status))
    db_session.commit()
    return event, payments


def names(response) -> list[str]:
    assert response.status_code == 200, response.text
    return [item["buyer_name"] for item in response.json()["items"]]


def test_listing_is_newest_first_masked_and_limited_to_the_event(admin, buyers, db_session):
    event, payments = buyers
    response = admin.get(path(event))
    body = response.json()
    assert (body["total"], body["limit"], body["offset"]) == (3, 25, 0)
    assert names(response) == ["José", "María", "Ana"]
    assert response.headers["cache-control"] == "no-store"
    ana = body["items"][2]
    assert set(ana) == ITEM_FIELDS
    assert ana == {
        "payment_id": str(payments[0].id),
        "buyer_name": "Ana",
        "buyer_lastname": "Pérez",
        "buyer_email_masked": "a***@test.invalid",
        "created_at": "2026-12-01T12:00:00Z",
        "quantity": 3,
        "payment_status": "approved",
        "active_tickets": 1,
        "used_tickets": 1,
        "cancelled_tickets": 1,
    }
    assert reveals(db_session, event) == []


def test_listing_never_exposes_tokens_or_provider_ids(admin, buyers, db_session):
    from src.models import Ticket

    event, payments = buyers
    text = admin.get(path(event), params={"reveal_email": "true", "reason": "Support"}).text
    ticket = db_session.scalars(select(Ticket).where(Ticket.payment_id == payments[0].id)).first()
    for secret in (str(ticket.qr_token), str(ticket.access_token), str(ticket.id), "mp-0"):
        assert secret not in text


def test_pagination_and_status_filter_share_the_total(admin, buyers):
    event, _ = buyers
    page = admin.get(path(event), params={"limit": 1, "offset": 1}).json()
    assert (page["total"], [item["buyer_name"] for item in page["items"]]) == (3, ["María"])
    approved = admin.get(path(event), params={"payment_status": "approved"})
    assert names(approved) == ["José", "Ana"]
    assert approved.json()["total"] == 2


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("PERE", ["José", "Ana"]),
        ("jose", ["José"]),
        ("nunez", ["María"]),
        ("ana perez", ["Ana"]),
        ("  ", ["José", "María", "Ana"]),
        ("%", []),
        ("_", []),
    ],
)
def test_name_search_is_partial_and_ignores_case_and_accents(admin, buyers, query, expected):
    event, _ = buyers
    assert names(admin.get(path(event), params={"q": query})) == expected


def test_revealing_emails_requires_a_reason_and_audits_once_per_response(admin, buyers, db_session):
    event, _ = buyers
    missing = admin.get(path(event), params={"reveal_email": "true"})
    assert (missing.status_code, missing.json()["code"]) == (400, "MISSING_REASON")
    blank = admin.get(path(event), params={"reveal_email": "true", "reason": "  "})
    assert (blank.status_code, blank.json()["code"]) == (400, "INVALID_REASON")
    assert reveals(db_session, event) == []

    response = admin.get(path(event), params={"reveal_email": "true", "reason": "Postponed event"})
    assert response.status_code == 200
    items = response.json()["items"]
    assert set(items[0]) == ITEM_FIELDS | {"buyer_email"}
    assert [item["buyer_email"] for item in items] == [
        "jose@test.invalid",
        "maria@test.invalid",
        "ana@test.invalid",
    ]
    (row,) = reveals(db_session, event)
    assert (row.actor_label, row.reason) == ("owner-test", "Postponed event")
    # The trail says what was revealed without repeating any personal data.
    assert "@" not in str(row.after)
    assert row.after["items"] == 3


def test_email_search_is_exact_and_needs_the_audited_reveal(admin, buyers, db_session):
    event, _ = buyers
    refused = admin.get(path(event), params={"q": "ana@test.invalid"})
    assert (refused.status_code, refused.json()["code"]) == (400, "MISSING_REASON")
    params = {"reveal_email": "true", "reason": "Support ticket"}
    assert names(admin.get(path(event), params={**params, "q": "ANA@test.invalid"})) == ["Ana"]
    assert names(admin.get(path(event), params={**params, "q": "na@test.invalid"})) == []
    assert len(reveals(db_session, event)) == 2


@pytest.mark.parametrize(
    "params",
    [{"limit": 0}, {"limit": 101}, {"offset": -1}, {"payment_status": "paid"}, {"q": "x" * 255}],
)
def test_invalid_parameters_are_bad_requests(admin, buyers, params):
    event, _ = buyers
    response = admin.get(path(event), params=params)
    assert (response.status_code, response.json()["code"]) == (400, "BAD_REQUEST")


def test_listing_requires_the_admin_session(admin_client, buyers):
    event, _ = buyers
    assert admin_client.get(path(event)).status_code == 401
    scanner = {"Authorization": f"Bearer {SCANNER_TEST_SECRET}"}
    assert admin_client.get(path(event), headers=scanner).status_code == 403


def test_unknown_event_is_not_found(admin):
    assert admin.get("/v1/admin/events/missing/buyers").status_code == 404


def test_capacity_report_counts_used_tickets(admin, buyers):
    event, _ = buyers
    assert admin.get(f"/v1/admin/events/{event.slug}/capacity").json()["used_quantity"] == 1
