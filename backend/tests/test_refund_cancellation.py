"""Cancelling an event refunds every charged purchase automatically (S1, T3; A4, A7, A8).

Every value here is TEST DATA.
"""

from __future__ import annotations

from contextlib import nullcontext
from decimal import Decimal

import pytest
from refund_helpers import (
    OWNER,
    TOTAL,
    buy,
    cancel,
    disputed,
    history,
    late_approved,
    outbox,
    paid,
    partially_refunded,
    payment,
    refund_of,
    refunds,
    sold,
    ticket_statuses,
    worker_for,
)
from sqlalchemy import select
from test_payment_flow import deliver, tickets_of
from test_reconciliation import expire_now, login

from src.models import EventAuditLog
from src.services.expiry import expire_due_reservations
from src.services.outbox import TEMPLATE_PURCHASE, TEMPLATE_REVIEW_ALERT


@pytest.fixture
def alerts_on(shop):
    shop.app.state.settings.ALERT_EMAIL = OWNER
    shop.app.state.settings.RATE_LIMIT_PURCHASE_EMAIL = 1000
    return shop.app.state.settings


def test_cancel_queues_a_full_refund_for_every_charged_purchase(
    shop, db_session, on_sale_event, fake_provider, alerts_on
):
    approved = paid(shop, on_sale_event, fake_provider, "mp-1")
    partial = partially_refunded(shop, on_sale_event, fake_provider, "mp-2")
    late = late_approved(shop, db_session, on_sale_event, fake_provider, "mp-3")
    waiting = buy(shop, on_sale_event, quantity=1)
    abandoned = buy(shop, on_sale_event, quantity=1)
    expire_now(db_session, abandoned)
    expire_due_reservations(lambda: nullcontext(db_session))
    assert payment(db_session, abandoned).status == "expired"
    login(shop)

    response = cancel(shop, on_sale_event)

    assert response.status_code == 200, response.text
    assert (response.json()["sales_status"], response.json()["changed"]) == ("cancelled", True)
    queued = {row.payment_id: row for row in refunds(db_session)}
    assert set(queued) == {approved, partial, late}
    assert {row.origin for row in queued.values()} == {"event_cancelled"}
    assert {row.status for row in queued.values()} == {"pending"}
    assert queued[approved].amount == Decimal(TOTAL)
    assert queued[partial].amount == Decimal("1500.00")  # only what is left
    assert queued[late].amount == Decimal(TOTAL)
    assert all(row.event_id == on_sale_event.id and row.attempts == 0 for row in queued.values())
    for payment_id in (approved, partial, late):
        assert history(db_session, payment_id, "REFUND_REQUESTED") == 1
    for payment_id in (waiting, abandoned):
        assert history(db_session, payment_id, "REFUND_REQUESTED") == 0
    # D-06: tickets and capacity change only when Mercado Pago confirms the refund.
    assert ticket_statuses(db_session, approved) == ["active", "active"]
    assert sold(db_session, on_sale_event) == (1, 4)
    assert payment(db_session, approved).status == "approved"
    assert fake_provider.refunds == []  # the worker sends them, never the request

    again = cancel(shop, on_sale_event)
    assert (again.status_code, again.json()["changed"]) == (200, False)
    assert len(refunds(db_session)) == 3
    assert history(db_session, approved, "REFUND_REQUESTED") == 1


def test_disputed_purchases_open_a_review_and_alert_instead_of_refunding(
    shop, db_session, on_sale_event, fake_provider, alerts_on
):
    mediation = disputed(shop, on_sale_event, fake_provider, "mp-1", "in_mediation")
    chargeback = disputed(shop, on_sale_event, fake_provider, "mp-2", "charged_back")
    before = {row.payment_id: row.updated_at for row in outbox(db_session, TEMPLATE_REVIEW_ALERT)}
    assert set(before) == {mediation, chargeback}
    login(shop)

    assert cancel(shop, on_sale_event).status_code == 200

    assert refunds(db_session) == []
    for payment_id, status in ((mediation, "in_mediation"), (chargeback, "charged_back")):
        row = payment(db_session, payment_id)
        assert (row.status, row.review_required, row.review_reason) == (status, True, "DISPUTE_NOT_REFUNDED")
        assert {"code": "DISPUTE_NOT_REFUNDED"} in row.review_flags
        assert history(db_session, payment_id, "DISPUTE_NOT_REFUNDED") == 1
    alerts = {row.payment_id: row for row in outbox(db_session, TEMPLATE_REVIEW_ALERT)}
    assert {row.payload["reason"] for row in alerts.values()} == {"DISPUTE_NOT_REFUNDED"}
    assert {(row.recipient, row.status) for row in alerts.values()} == {(OWNER, "pending")}


def test_an_approval_after_the_cancellation_issues_no_tickets_and_is_refunded(
    shop, db_session, on_sale_event, fake_provider, alerts_on
):
    payment_id = buy(shop, on_sale_event)
    assert sold(db_session, on_sale_event) == (2, 0)
    login(shop)
    assert cancel(shop, on_sale_event).status_code == 200
    assert refunds(db_session) == []

    fake_provider.set_payment("mp-1", "approved", payment_id, TOTAL)
    for _ in range(3):
        assert deliver(shop, "mp-1").status_code == 200

    row = payment(db_session, payment_id)
    assert (row.status, row.reservation_status) == ("late_approved", "released")
    assert (row.review_required, row.review_reason) == (True, "EVENT_CANCELLED")
    assert row.merchant_payment_id == "mp-1"
    assert tickets_of(db_session, payment_id) == []
    assert sold(db_session, on_sale_event) == (0, 0)
    assert outbox(db_session, TEMPLATE_PURCHASE) == []
    (alert,) = outbox(db_session, TEMPLATE_REVIEW_ALERT)
    assert alert.payload["reason"] == "EVENT_CANCELLED"
    (refund,) = refunds(db_session)
    assert (refund.payment_id, refund.origin, refund.amount) == (payment_id, "event_cancelled", Decimal(TOTAL))
    assert history(db_session, payment_id, "REFUND_REQUESTED") == 1


def test_a_late_approval_after_the_cancellation_is_refunded_too(
    shop, db_session, on_sale_event, fake_provider, alerts_on
):
    payment_id = buy(shop, on_sale_event)
    expire_now(db_session, payment_id)
    login(shop)
    assert cancel(shop, on_sale_event).status_code == 200

    fake_provider.set_payment("mp-1", "approved", payment_id, TOTAL)
    assert deliver(shop, "mp-1").status_code == 200

    row = payment(db_session, payment_id)
    assert (row.status, row.review_reason) == ("late_approved", "EVENT_CANCELLED")
    assert refund_of(db_session, payment_id).origin == "event_cancelled"
    assert sold(db_session, on_sale_event) == (0, 0)


def test_the_other_sales_actions_keep_their_behavior(shop, db_session, on_sale_event, fake_provider):
    """Only ``cancel`` refunds: open, pause, resume and close never touch the money."""
    payment_id = paid(shop, on_sale_event, fake_provider, "mp-1")
    login(shop)
    url = f"/v1/admin/events/{on_sale_event.slug}/sales"

    statuses = []
    for action in ("pause", "resume", "close"):
        response = shop.post(url, json={"action": action, "reason": "ops"})
        assert response.status_code == 200, response.text
        statuses.append((response.json()["sales_status"], response.json()["changed"]))
    repeated = shop.post(url, json={"action": "close", "reason": "ops"})

    assert statuses == [("paused", True), ("on_sale", True), ("closed", True)]
    assert (repeated.status_code, repeated.json()["changed"]) == (200, False)
    assert refunds(db_session) == []
    assert history(db_session, payment_id, "REFUND_REQUESTED") == 0
    assert payment(db_session, payment_id).review_required is False
    audits = db_session.scalars(
        select(EventAuditLog.after).where(
            EventAuditLog.event_id == on_sale_event.id, EventAuditLog.action == "event.sales"
        )
    ).all()
    assert len(audits) == 3


def test_a_cancelled_event_refuses_purchases_with_reason_cancelled(shop, on_sale_event):
    login(shop)
    assert cancel(shop, on_sale_event).status_code == 200
    response = shop.post(
        "/v1/payments/start",
        json={
            "event_slug": on_sale_event.slug,
            "buyer_name": "Ana",
            "buyer_lastname": "Test",
            "buyer_email": "ana@example.com",
            "quantity": 1,
        },
        headers={"Idempotency-Key": "c0ffee00-0000-4000-8000-000000000001"},
    )
    assert response.status_code == 409
    assert response.json()["code"] == "EVENT_NOT_ON_SALE"
    assert response.json()["details"] == {"reason": "CANCELLED"}


def test_a_cancelled_event_stays_listed_without_refund_requests(shop, on_sale_event):
    login(shop)
    assert cancel(shop, on_sale_event).status_code == 200

    detail = shop.get(f"/v1/events/{on_sale_event.slug}").json()
    (item,) = shop.get("/v1/events").json()["items"]

    assert (detail["sales_status"], detail["refund_requests_open"]) == ("cancelled", False)
    assert (item["slug"], item["refund_requests_open"]) == (on_sale_event.slug, False)


def test_the_admin_event_shows_the_refund_summary(shop, db_session, on_sale_event, fake_provider, alerts_on):
    login(shop)
    url = f"/v1/admin/events/{on_sale_event.slug}"
    empty = shop.get(url).json()["refund_summary"]
    paid(shop, on_sale_event, fake_provider, "mp-1")
    paid(shop, on_sale_event, fake_provider, "mp-2")
    assert cancel(shop, on_sale_event).status_code == 200

    summary = shop.get(url).json()["refund_summary"]

    assert empty == {"pending": 0, "submitted": 0, "completed": 0, "failed": 0}
    assert summary == {"pending": 2, "submitted": 0, "completed": 0, "failed": 0}


def test_the_worker_refunds_a_purchase_that_the_cancellation_could_not_refund(
    shop, db_session, on_sale_event, fake_provider, shop_settings, alerts_on
):
    """A mediation resolved for the seller after the cancellation leaves money taken."""
    payment_id = disputed(shop, on_sale_event, fake_provider, "mp-1", "in_mediation")
    login(shop)
    assert cancel(shop, on_sale_event).status_code == 200
    fake_provider.set_payment("mp-1", "approved", payment_id, "1000.00")
    assert deliver(shop, "mp-1").status_code == 200
    assert payment(db_session, payment_id).status == "approved"
    assert refund_of(db_session, payment_id) is None
    fake_provider.refund_settles = False

    worker = worker_for(db_session, shop_settings, fake_provider)
    worker.run_round()
    worker.run_round()

    refund = refund_of(db_session, payment_id)
    assert (refund.origin, refund.amount, refund.status) == ("event_cancelled", Decimal("1000.00"), "submitted")
    assert history(db_session, payment_id, "REFUND_REQUESTED") == 1
    assert len(fake_provider.refunds) == 1
