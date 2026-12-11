"""Occurrence status, access cut-off and purchase guards (T110, T044; contracts.md §5.1, §7.11).

Owner decisions of 2026-12-11: the ticket link works until the end of the day after the
event (P-04); an event can be postponed without a date (P-05); a suspended event sells
nothing. Every value here is TEST DATA.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from factories import make_event, make_payment, make_ticket
from sqlalchemy import select

from src.models import EventAuditLog, Payment, Ticket
from src.services.event_access import access_ended, access_ends_at

ARGENTINA = ZoneInfo("America/Argentina/Buenos_Aires")


def occurrence(admin, event, status, *, version=None, reason="Decision of the organizer", **extra):
    headers = {"If-Match": str(event.version if version is None else version)}
    body = {"occurrence_status": status, **extra}
    if reason is not None:
        body["reason"] = reason
    return admin.post(f"/v1/admin/events/{event.slug}/occurrence", json=body, headers=headers)


def buy(client, event, quantity=1):
    return client.post(
        "/v1/payments/start",
        json={
            "event_slug": event.slug,
            "buyer_name": "Ana",
            "buyer_lastname": "Test",
            "buyer_email": "ana@example.com",
            "quantity": quantity,
        },
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )


@pytest.fixture
def shop_admin(shop):
    from conftest import ADMIN_TEST_PASSWORD, ADMIN_TEST_USER

    response = shop.post(
        "/v1/admin/session", json={"username": ADMIN_TEST_USER, "password": ADMIN_TEST_PASSWORD}
    )
    assert response.status_code == 200, response.text
    return shop


def sold_ticket(db, event, **ticket_values) -> Ticket:
    payment = make_payment(
        event, quantity=1, status="approved", reservation_status="converted", merchant_payment_id=uuid.uuid4().hex
    )
    db.add(payment)
    db.flush()
    ticket = make_ticket(payment, **ticket_values)
    db.add(ticket)
    db.commit()
    return ticket


# --- §7.11 endpoint -------------------------------------------------------------------------


def test_new_events_are_scheduled(admin, on_sale_event):
    body = admin.get(f"/v1/admin/events/{on_sale_event.slug}").json()
    assert body["occurrence_status"] == "scheduled"


def test_suspend_is_audited_and_keeps_sales_tickets_and_capacity(admin, db_session, on_sale_event):
    ticket = sold_ticket(db_session, on_sale_event)
    before = on_sale_event.version

    response = occurrence(admin, on_sale_event, "suspended")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["occurrence_status"] == "suspended"
    assert body["changed"] is True
    assert body["version"] == before + 1
    assert body["sales_status"] == "on_sale"
    assert body["event_date"] == "2030-01-15"
    db_session.refresh(ticket)
    assert ticket.status == "active"
    audit = db_session.scalars(
        select(EventAuditLog).where(
            EventAuditLog.event_id == on_sale_event.id, EventAuditLog.action == "event.occurrence"
        )
    ).one()
    assert audit.before == {"occurrence_status": "scheduled"}
    assert audit.after == {"occurrence_status": "suspended"}
    assert audit.reason == "Decision of the organizer"


def test_repeating_the_same_status_changes_nothing(admin, db_session, on_sale_event):
    first = occurrence(admin, on_sale_event, "suspended").json()
    again = occurrence(admin, on_sale_event, "suspended", version=first["version"])
    assert again.status_code == 200
    assert again.json()["changed"] is False
    assert again.json()["version"] == first["version"]
    audits = db_session.scalars(
        select(EventAuditLog).where(EventAuditLog.action == "event.occurrence")
    ).all()
    assert len(audits) == 1


def test_postpone_without_date_leaves_the_date_to_be_confirmed(admin, db_session, on_sale_event):
    body = occurrence(admin, on_sale_event, "postponed").json()
    assert body["occurrence_status"] == "postponed"
    assert body["event_date"] is None
    assert body["start_time"] == "20:00:00"
    assert body["is_published"] is True
    public = admin.get(f"/v1/events/{on_sale_event.slug}").json()
    assert public["occurrence_status"] == "postponed"
    assert public["event_date"] is None
    audit = db_session.scalars(
        select(EventAuditLog).where(EventAuditLog.action == "event.occurrence")
    ).one()
    assert audit.before == {"occurrence_status": "scheduled", "event_date": "2030-01-15"}
    assert audit.after == {"occurrence_status": "postponed", "event_date": None}


def test_postpone_with_the_new_date_in_the_same_step(admin, on_sale_event):
    body = occurrence(
        admin, on_sale_event, "postponed", event_date="2030-03-02", start_time="21:30"
    ).json()
    assert (body["event_date"], body["start_time"]) == ("2030-03-02", "21:30:00")


def test_postponing_again_can_clear_or_move_the_date(admin, on_sale_event):
    first = occurrence(admin, on_sale_event, "postponed", event_date="2030-03-02").json()
    repeated = occurrence(admin, on_sale_event, "postponed", version=first["version"]).json()
    assert (repeated["changed"], repeated["event_date"]) == (False, "2030-03-02")
    cleared = occurrence(
        admin, on_sale_event, "postponed", version=first["version"], event_date=None
    ).json()
    assert (cleared["changed"], cleared["event_date"]) == (True, None)


def test_the_new_date_can_be_loaded_later_with_patch(admin, on_sale_event):
    postponed = occurrence(admin, on_sale_event, "postponed").json()
    response = admin.patch(
        f"/v1/admin/events/{on_sale_event.slug}",
        json={"event_date": "2030-05-04", "reason": "New date"},
        headers={"If-Match": str(postponed["version"])},
    )
    assert response.status_code == 200, response.text
    assert response.json()["event_date"] == "2030-05-04"
    assert response.json()["occurrence_status"] == "postponed"


def test_back_to_scheduled_needs_a_date_when_published(admin, on_sale_event):
    postponed = occurrence(admin, on_sale_event, "postponed").json()
    refused = occurrence(admin, on_sale_event, "scheduled", version=postponed["version"])
    assert refused.status_code == 422
    assert refused.json()["code"] == "MISSING_EVENT_DATA"
    assert refused.json()["details"] == {"missing": ["event_date"]}


def test_a_postponed_event_without_date_can_be_suspended(admin, on_sale_event):
    postponed = occurrence(admin, on_sale_event, "postponed").json()
    suspended = occurrence(admin, on_sale_event, "suspended", version=postponed["version"])
    assert suspended.status_code == 200, suspended.text
    assert suspended.json()["occurrence_status"] == "suspended"


@pytest.mark.parametrize(
    ("status", "extra", "details"),
    [
        ("cancelled", {}, {"field": "occurrence_status"}),
        ("suspended", {"event_date": "2030-03-02"}, {"field": "event_date", "reason": "ONLY_WHEN_POSTPONED"}),
        ("scheduled", {"start_time": "21:00"}, {"field": "start_time", "reason": "ONLY_WHEN_POSTPONED"}),
        ("postponed", {"event_date": "2020-01-01"}, {"field": "event_date", "reason": "PAST_DATE"}),
        ("postponed", {"start_time": None}, {"field": "start_time", "reason": "REQUIRED_WHEN_PUBLISHED"}),
    ],
)
def test_invalid_occurrence_data_is_refused(admin, db_session, on_sale_event, status, extra, details):
    response = occurrence(admin, on_sale_event, status, **extra)
    assert response.status_code == 422, response.text
    assert response.json()["code"] == "INVALID_EVENT_DATA"
    assert response.json()["details"] == details
    db_session.refresh(on_sale_event)
    assert on_sale_event.occurrence_status == "scheduled"


def test_occurrence_requires_session_if_match_and_reason(admin_client, admin, on_sale_event):
    missing = occurrence(admin, on_sale_event, "suspended", reason=None)
    assert (missing.status_code, missing.json()["code"]) == (400, "MISSING_REASON")
    stale = occurrence(admin, on_sale_event, "suspended", version=99)
    assert (stale.status_code, stale.json()["code"]) == (409, "VERSION_CONFLICT")
    no_header = admin.post(
        f"/v1/admin/events/{on_sale_event.slug}/occurrence",
        json={"occurrence_status": "suspended", "reason": "x"},
    )
    assert (no_header.status_code, no_header.json()["code"]) == (400, "BAD_REQUEST")
    admin_client.cookies.clear()
    anonymous = occurrence(admin_client, on_sale_event, "suspended")
    assert anonymous.status_code == 401


# --- Purchase guards ------------------------------------------------------------------------


def test_a_suspended_event_sells_nothing_and_resumes_when_scheduled(shop_admin, db_session, on_sale_event):
    suspended = occurrence(shop_admin, on_sale_event, "suspended").json()
    refused = buy(shop_admin, on_sale_event)
    assert (refused.status_code, refused.json()["code"]) == (409, "EVENT_NOT_ON_SALE")
    assert refused.json()["details"] == {"reason": "SUSPENDED"}
    db_session.refresh(on_sale_event)
    assert on_sale_event.reserved_quantity == 0
    assert db_session.scalars(select(Payment)).all() == []

    occurrence(shop_admin, on_sale_event, "scheduled", version=suspended["version"])
    assert buy(shop_admin, on_sale_event).status_code == 200


def test_a_postponed_event_sells_only_after_the_date_is_confirmed(shop_admin, on_sale_event):
    postponed = occurrence(shop_admin, on_sale_event, "postponed").json()
    refused = buy(shop_admin, on_sale_event)
    assert (refused.status_code, refused.json()["code"]) == (409, "EVENT_NOT_ON_SALE")
    assert refused.json()["details"] == {"reason": "POSTPONED"}

    occurrence(
        shop_admin, on_sale_event, "postponed", version=postponed["version"], event_date="2030-03-02"
    )
    assert buy(shop_admin, on_sale_event).status_code == 200


def test_a_past_event_sells_nothing(shop, db_session, on_sale_event):
    today = datetime.now(ARGENTINA).date()
    on_sale_event.event_date = today - timedelta(days=2)
    db_session.commit()
    refused = buy(shop, on_sale_event)
    assert (refused.status_code, refused.json()["code"]) == (409, "EVENT_NOT_ON_SALE")
    assert refused.json()["details"] == {"reason": "SALE_ENDED"}

    on_sale_event.event_date = today - timedelta(days=1)  # the link still works today
    db_session.commit()
    assert buy(shop, on_sale_event).status_code == 200


# --- Access cut-off (D-16, P-04) --------------------------------------------------------------


def test_access_ends_at_the_end_of_the_next_day_in_the_event_timezone():
    event = make_event(event_date=date(2030, 1, 15), timezone="America/Argentina/Buenos_Aires")
    # 2030-01-17 00:00 in Buenos Aires (UTC-3) is the first instant without access.
    assert access_ends_at(event) == datetime(2030, 1, 17, 3, 0, tzinfo=UTC)
    assert not access_ended(event, datetime(2030, 1, 17, 2, 59, 59, tzinfo=UTC))
    assert access_ended(event, datetime(2030, 1, 17, 3, 0, tzinfo=UTC))


def test_access_without_date_never_ends():
    event = make_event(event_date=None)
    assert access_ends_at(event) is None
    assert not access_ended(event, datetime(2099, 1, 1, tzinfo=UTC))


def test_ticket_and_qr_stop_working_after_the_cut_off(shop, db_session, on_sale_event):
    ticket = sold_ticket(db_session, on_sale_event)
    today = datetime.now(ARGENTINA).date()
    paths = [f"/v1/tickets/{ticket.access_token}", f"/v1/tickets/{ticket.access_token}/qr.png"]

    on_sale_event.event_date = today - timedelta(days=1)
    db_session.commit()
    assert [shop.get(path).status_code for path in paths] == [200, 200]

    on_sale_event.event_date = today - timedelta(days=2)
    db_session.commit()
    for path in paths:
        response = shop.get(path)
        assert response.status_code == 410
        assert response.json()["code"] == "TICKET_ACCESS_ENDED"
        assert response.json()["details"] == {"reason": "EVENT_ENDED"}
        assert response.headers["Cache-Control"] == "no-store"
        assert response.headers["Referrer-Policy"] == "no-referrer"


def test_the_link_survives_a_postponement_until_the_new_date(admin, db_session, on_sale_event):
    ticket = sold_ticket(db_session, on_sale_event)
    on_sale_event.event_date = datetime.now(ARGENTINA).date() - timedelta(days=2)
    db_session.commit()
    path = f"/v1/tickets/{ticket.access_token}"
    assert admin.get(path).status_code == 410

    occurrence(admin, on_sale_event, "postponed")
    body = admin.get(path).json()
    assert body["status"] == "active"
    assert body["event"]["event_date"] is None
    assert body["event"]["occurrence_status"] == "postponed"


def test_tickets_stay_readable_on_a_suspended_event(admin, db_session, on_sale_event):
    ticket = sold_ticket(db_session, on_sale_event)
    occurrence(admin, on_sale_event, "suspended")
    body = admin.get(f"/v1/tickets/{ticket.access_token}").json()
    assert body["event"]["occurrence_status"] == "suspended"

