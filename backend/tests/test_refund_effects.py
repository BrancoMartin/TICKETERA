"""Effects of a refund confirmed by Mercado Pago (T058, D-06, FR-116; data-model.md §4.5).

Only a confirmed full refund cancels tickets and releases capacity, exactly once. A
partial refund, a mediation, a chargeback and a late approval change neither. Every
value here is TEST DATA.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select
from test_payment_flow import deliver, reload, start, tickets_of
from test_reconciliation import login

from src.models import EmailOutbox, Event, PaymentEvent

TOTAL = "2000.00"


def buy_and_pay(shop, event, provider, charge="mp-1"):
    payment_id = start(shop, event)
    provider.set_payment(charge, "approved", payment_id, TOTAL)
    assert deliver(shop, charge).status_code == 200
    return payment_id


def sold(db, event) -> int:
    return db.scalar(select(Event.sold_quantity).where(Event.id == event.id))


def effects(db, payment_id) -> int:
    return db.scalar(
        select(func.count())
        .select_from(PaymentEvent)
        .where(PaymentEvent.payment_id == payment_id, PaymentEvent.reason == "REFUND_EFFECTS_APPLIED")
    )


def test_confirmed_refund_cancels_tickets_and_releases_capacity_once(
    shop, db_session, on_sale_event, fake_provider
):
    payment_id = buy_and_pay(shop, on_sale_event, fake_provider)
    assert sold(db_session, on_sale_event) == 2

    fake_provider.set_payment("mp-1", "refunded", payment_id, TOTAL, refunded=TOTAL)
    for _ in range(3):
        assert deliver(shop, "mp-1").status_code == 200

    payment = reload(db_session, payment_id)
    assert (payment.status, payment.review_required, payment.review_reason) == ("refunded", True, "FULL_REFUND")
    tickets = tickets_of(db_session, payment_id)
    assert [t.status for t in tickets] == ["cancelled", "cancelled"]
    assert {t.cancellation_reason for t in tickets} == {"REFUND_CONFIRMED"}
    assert all(t.capacity_released and t.cancelled_at for t in tickets)
    assert sold(db_session, on_sale_event) == 0
    assert effects(db_session, payment_id) == 1
    assert shop.get(f"/v1/events/{on_sale_event.slug}").json()["available"] == 10


def test_the_links_of_refunded_tickets_stop_working(shop, db_session, on_sale_event, fake_provider):
    payment_id = buy_and_pay(shop, on_sale_event, fake_provider)
    token = tickets_of(db_session, payment_id)[0].access_token
    fake_provider.set_payment("mp-1", "refunded", payment_id, TOTAL, refunded=TOTAL)
    deliver(shop, "mp-1")
    for path in (f"/v1/tickets/{token}", f"/v1/tickets/{token}/qr.png"):
        response = shop.get(path)
        assert response.status_code == 410
        assert response.json()["code"] == "TICKET_ACCESS_ENDED"
        assert response.json()["details"] == {"reason": "REFUNDED"}


def test_used_and_already_cancelled_tickets_are_not_touched(shop, db_session, on_sale_event, fake_provider):
    payment_id = start(shop, on_sale_event, quantity=3)
    fake_provider.set_payment("mp-1", "approved", payment_id, "3000.00")
    deliver(shop, "mp-1")
    first, second, third = tickets_of(db_session, payment_id)
    first.status, first.used_at = "used", func.now()
    second.status, second.cancellation_reason = "cancelled", "Correction without release"
    db_session.commit()

    fake_provider.set_payment("mp-1", "refunded", payment_id, "3000.00", refunded="3000.00")
    deliver(shop, "mp-1")

    statuses = [(t.status, t.capacity_released) for t in tickets_of(db_session, payment_id)]
    assert statuses == [("used", False), ("cancelled", False), ("cancelled", True)]
    assert sold(db_session, on_sale_event) == 2  # only the active one was released


@pytest.mark.parametrize(
    ("status", "refunded", "local"),
    [
        ("approved", "1000.00", "partially_refunded"),
        ("in_mediation", "0", "in_mediation"),
        ("charged_back", "0", "charged_back"),
    ],
)
def test_other_post_approval_states_keep_tickets_and_capacity(
    shop, db_session, on_sale_event, fake_provider, status, refunded, local
):
    payment_id = buy_and_pay(shop, on_sale_event, fake_provider)
    fake_provider.set_payment("mp-1", status, payment_id, TOTAL, refunded=refunded)
    deliver(shop, "mp-1")
    payment = reload(db_session, payment_id)
    assert (payment.status, payment.review_required) == (local, True)
    assert [t.status for t in tickets_of(db_session, payment_id)] == ["active", "active"]
    assert sold(db_session, on_sale_event) == 2
    assert effects(db_session, payment_id) == 0


def test_total_refund_after_a_partial_one_applies_the_effects(shop, db_session, on_sale_event, fake_provider):
    payment_id = buy_and_pay(shop, on_sale_event, fake_provider)
    fake_provider.set_payment("mp-1", "approved", payment_id, TOTAL, refunded="1000.00")
    deliver(shop, "mp-1")
    fake_provider.set_payment("mp-1", "refunded", payment_id, TOTAL, refunded=TOTAL)
    deliver(shop, "mp-1")
    assert {t.status for t in tickets_of(db_session, payment_id)} == {"cancelled"}
    assert sold(db_session, on_sale_event) == 0


def test_refund_of_a_late_approval_never_touches_capacity(shop, db_session, on_sale_event, fake_provider):
    payment_id = start(shop, on_sale_event)
    payment = reload(db_session, payment_id)
    payment.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.commit()
    fake_provider.set_payment("mp-1", "approved", payment_id, TOTAL)
    deliver(shop, "mp-1")
    assert reload(db_session, payment_id).status == "late_approved"

    fake_provider.set_payment("mp-1", "refunded", payment_id, TOTAL, refunded=TOTAL)
    deliver(shop, "mp-1")
    payment = reload(db_session, payment_id)
    assert (payment.status, payment.review_resolution) == ("refunded", "LATE_REFUNDED")
    assert effects(db_session, payment_id) == 0
    counters = db_session.execute(
        select(Event.reserved_quantity, Event.sold_quantity).where(Event.id == on_sale_event.id)
    ).one()
    assert tuple(counters) == (0, 0)


def test_a_counter_incident_leaves_the_refund_retryable(shop, db_session, on_sale_event, fake_provider):
    payment_id = buy_and_pay(shop, on_sale_event, fake_provider)
    event = db_session.get(Event, on_sale_event.id, populate_existing=True)
    event.sold_quantity = 1  # drift: two tickets are active
    db_session.commit()
    fake_provider.set_payment("mp-1", "refunded", payment_id, TOTAL, refunded=TOTAL)
    assert deliver(shop, "mp-1").status_code == 500
    assert reload(db_session, payment_id).status == "approved"
    assert [t.status for t in tickets_of(db_session, payment_id)] == ["active", "active"]


# --- The manual request that precedes the refund (D-06) ---------------------------------------


@pytest.mark.parametrize("occurrence", ["suspended", "postponed"])
def test_refund_can_be_requested_once_the_event_is_suspended_or_postponed(
    shop, db_session, on_sale_event, fake_provider, occurrence
):
    payment_id = buy_and_pay(shop, on_sale_event, fake_provider)
    login(shop)
    body = {"action": "mark_refund_requested", "reason": "Buyer asked"}
    path = f"/v1/admin/payments/{payment_id}/review"
    assert shop.post(path, json=body).status_code == 409

    event = db_session.get(Event, on_sale_event.id, populate_existing=True)
    event.occurrence_status = occurrence
    db_session.commit()
    accepted = shop.post(path, json=body)
    assert (accepted.status_code, accepted.json()["changed"]) == (200, True)
    # Until Mercado Pago confirms, the ticket and its capacity stay as they were.
    assert [t.status for t in tickets_of(db_session, payment_id)] == ["active", "active"]
    assert sold(db_session, on_sale_event) == 2


def test_refund_request_is_refused_when_a_ticket_was_used(shop, db_session, on_sale_event, fake_provider):
    payment_id = buy_and_pay(shop, on_sale_event, fake_provider)
    event = db_session.get(Event, on_sale_event.id, populate_existing=True)
    event.occurrence_status = "suspended"
    ticket = tickets_of(db_session, payment_id)[0]
    ticket.status, ticket.used_at = "used", func.now()
    db_session.commit()
    login(shop)
    response = shop.post(
        f"/v1/admin/payments/{payment_id}/review",
        json={"action": "mark_refund_requested", "reason": "Buyer asked"},
    )
    assert (response.status_code, response.json()["code"]) == (409, "PAYMENT_STATE_CONFLICT")


# --- The resent email tells the current state ---------------------------------------------------


def test_resent_email_uses_the_current_date_and_valid_tickets(shop, db_session, on_sale_event, fake_provider):
    payment_id = buy_and_pay(shop, on_sale_event, fake_provider)
    row = db_session.scalars(select(EmailOutbox).where(EmailOutbox.payment_id == payment_id)).one()
    row.status = "sent"
    event = db_session.get(Event, on_sale_event.id, populate_existing=True)
    event.occurrence_status, event.event_date = "postponed", None
    tickets_of(db_session, payment_id)[0].status = "cancelled"
    db_session.commit()
    login(shop)

    response = shop.post(
        f"/v1/admin/payments/{payment_id}/resend-email", json={"reason": "Postponed", "force": True}
    )

    assert response.status_code == 200, response.text
    db_session.expire_all()
    payload = db_session.scalars(
        select(EmailOutbox.payload).where(EmailOutbox.payment_id == payment_id)
    ).one()
    assert payload["event"]["date"] == "a confirmar"
    assert [t["sequence"] for t in payload["tickets"]] == [2]


def test_resend_is_refused_when_no_ticket_is_valid(shop, db_session, on_sale_event, fake_provider):
    payment_id = buy_and_pay(shop, on_sale_event, fake_provider)
    fake_provider.set_payment("mp-1", "refunded", payment_id, TOTAL, refunded=TOTAL)
    deliver(shop, "mp-1")
    login(shop)
    response = shop.post(
        f"/v1/admin/payments/{payment_id}/resend-email", json={"reason": "Again", "force": True}
    )
    assert (response.status_code, response.json()["code"]) == (409, "PAYMENT_STATE_CONFLICT")
