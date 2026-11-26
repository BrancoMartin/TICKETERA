"""Administrative payment actions: resend email (T042), review resolution (T048) and
ticket correction (T064).

Covers contracts.md §3.4-§3.7 and data-model.md §3.6, §4.5, §4.8 with the owner
decisions D-06 and B-08 (2026-11-26): ``issue_tickets`` is never enabled and a refund
request never cancels tickets nor releases capacity. Every value is TEST DATA.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from conftest import ADMIN_TEST_USER
from sqlalchemy import select
from sqlalchemy.orm import Session
from test_payment_flow import deliver, reload, start, tickets_of
from test_reconciliation import counters, expire_now, login

from src.models import EmailOutbox, Event, EventAuditLog, PaymentEvent, Ticket

REASON = "El comprador informó que no recibió el email"


def approved_purchase(shop, db: Session, event, fake_provider, *, quantity=2, mp_id="mp-1") -> uuid.UUID:
    payment_id = start(shop, event, quantity=quantity)
    fake_provider.set_payment(mp_id, "approved", payment_id, str(1000 * quantity) + ".00")
    assert deliver(shop, mp_id).json() == {"status": "success"}
    return payment_id


def late_purchase(shop, db: Session, event, fake_provider) -> uuid.UUID:
    payment_id = start(shop, event)
    expire_now(db, payment_id)
    fake_provider.set_payment("mp-late", "approved", payment_id, "2000.00")
    assert deliver(shop, "mp-late").status_code == 200
    assert reload(db, payment_id).status == "late_approved"
    return payment_id


def outbox_of(db: Session, payment_id) -> EmailOutbox:
    db.expire_all()
    return db.scalars(select(EmailOutbox).where(EmailOutbox.payment_id == payment_id)).one()


def set_outbox(db: Session, payment_id, **values) -> None:
    row = outbox_of(db, payment_id)
    for key, value in values.items():
        setattr(row, key, value)
    db.commit()


def admin_events(db: Session, payment_id, prefix: str):
    db.expire_all()
    return db.execute(
        select(PaymentEvent.actor_label, PaymentEvent.reason, PaymentEvent.source)
        .where(PaymentEvent.payment_id == payment_id, PaymentEvent.reason.like(f"{prefix}%"))
        .order_by(PaymentEvent.created_at)
    ).all()


def resend(shop, payment_id, *, force=False, reason=REASON):
    return shop.post(
        f"/v1/admin/payments/{payment_id}/resend-email", json={"reason": reason, "force": force}
    )


def review(shop, payment_id, action, reason="Revisión administrativa"):
    return shop.post(f"/v1/admin/payments/{payment_id}/review", json={"action": action, "reason": reason})


# --- T042: controlled resend ------------------------------------------------------------


def test_resend_pending_is_an_idempotent_no_op(shop, db_session, on_sale_event, fake_provider):
    payment_id = approved_purchase(shop, db_session, on_sale_event, fake_provider)
    login(shop)

    response = resend(shop, payment_id)

    assert response.status_code == 200, response.text
    assert response.json() == {"payment_id": str(payment_id), "email_status": "pending", "changed": False}
    assert outbox_of(db_session, payment_id).resent_count == 0
    assert admin_events(db_session, payment_id, "EMAIL_RESENT") == []


def test_resend_failed_requeues_audits_and_counts(shop, db_session, on_sale_event, fake_provider):
    payment_id = approved_purchase(shop, db_session, on_sale_event, fake_provider)
    set_outbox(db_session, payment_id, status="failed_permanent", attempts=8, last_error_code="SMTP")
    login(shop)

    response = resend(shop, payment_id)

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["email_status"], body["changed"]) == ("pending", True)
    assert body["requeued_at"].endswith("Z")
    assert "@" not in response.text
    row = outbox_of(db_session, payment_id)
    assert (row.status, row.attempts, row.resent_count, row.sent_by) == ("pending", 0, 1, ADMIN_TEST_USER)
    assert row.next_attempt_at is None
    assert admin_events(db_session, payment_id, "EMAIL_RESENT") == [
        (ADMIN_TEST_USER, f"EMAIL_RESENT: {REASON}", "admin")
    ]
    assert db_session.scalar(select(EmailOutbox.id).where(EmailOutbox.payment_id == payment_id)) == row.id


def test_resend_while_sending_with_live_lease_is_409(shop, db_session, on_sale_event, fake_provider):
    payment_id = approved_purchase(shop, db_session, on_sale_event, fake_provider)
    set_outbox(db_session, payment_id, status="sending", locked_until=datetime.now(UTC) + timedelta(minutes=5))
    login(shop)

    response = resend(shop, payment_id)

    assert (response.status_code, response.json()["code"]) == (409, "EMAIL_IN_PROGRESS")
    assert outbox_of(db_session, payment_id).status == "sending"


def test_resend_with_expired_lease_requeues(shop, db_session, on_sale_event, fake_provider):
    payment_id = approved_purchase(shop, db_session, on_sale_event, fake_provider)
    set_outbox(db_session, payment_id, status="sending", locked_until=datetime.now(UTC) - timedelta(minutes=5))
    login(shop)

    body = resend(shop, payment_id).json()

    assert (body["email_status"], body["changed"]) == ("pending", True)
    row = outbox_of(db_session, payment_id)
    assert (row.status, row.locked_until, row.resent_count) == ("pending", None, 0)
    assert len(admin_events(db_session, payment_id, "EMAIL_RESENT")) == 1


def test_resend_sent_requires_force(shop, db_session, on_sale_event, fake_provider):
    payment_id = approved_purchase(shop, db_session, on_sale_event, fake_provider)
    set_outbox(db_session, payment_id, status="sent", sent_at=datetime.now(UTC))
    login(shop)

    refused = resend(shop, payment_id)
    forced = resend(shop, payment_id, force=True)

    assert (refused.status_code, refused.json()["code"]) == (409, "EMAIL_ALREADY_SENT")
    assert (forced.status_code, forced.json()["changed"]) == (200, True)
    row = outbox_of(db_session, payment_id)
    assert (row.status, row.resent_count) == ("pending", 1)


def test_resend_without_tickets_is_409(shop, db_session, on_sale_event, fake_provider):
    payment_id = start(shop, on_sale_event)
    login(shop)

    response = resend(shop, payment_id)

    assert (response.status_code, response.json()["code"]) == (409, "PAYMENT_STATE_CONFLICT")


def test_resend_requires_session_and_reason(shop, db_session, on_sale_event, fake_provider):
    payment_id = approved_purchase(shop, db_session, on_sale_event, fake_provider)

    assert resend(shop, payment_id).status_code == 401
    login(shop)
    missing = shop.post(f"/v1/admin/payments/{payment_id}/resend-email", json={})
    assert (missing.status_code, missing.json()["code"]) == (400, "MISSING_REASON")
    assert resend(shop, uuid.uuid4()).status_code == 404


# --- T048: review resolution ------------------------------------------------------------


def test_list_reviews_shows_open_reviews_without_personal_data(shop, db_session, on_sale_event, fake_provider):
    late = late_purchase(shop, db_session, on_sale_event, fake_provider)
    approved_purchase(shop, db_session, on_sale_event, fake_provider, mp_id="mp-ok")
    login(shop)

    response = shop.get("/v1/admin/payments?review_required=true")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["payment_id"] == str(late)
    assert item["event_slug"] == on_sale_event.slug
    assert (item["status"], item["review_reason"]) == ("late_approved", "LATE_APPROVAL")
    assert item["amount"] == "2000.00"
    assert item["review_flags"] == []
    assert item["review_opened_at"].endswith("Z")
    for key in ("buyer_email", "buyer_name", "access_token", "qr_token"):
        assert key not in item
    assert "@" not in response.text


def test_issue_tickets_is_never_enabled(shop, db_session, on_sale_event, fake_provider):
    """B-08: a late approval never issues tickets, even with capacity available."""
    payment_id = late_purchase(shop, db_session, on_sale_event, fake_provider)
    login(shop)

    response = review(shop, payment_id, "issue_tickets")

    assert (response.status_code, response.json()["code"]) == (409, "PAYMENT_STATE_CONFLICT")
    assert tickets_of(db_session, payment_id) == []
    assert counters(db_session, on_sale_event.id) == (0, 0)
    assert reload(db_session, payment_id).review_required is True


def test_annotate_adds_one_note_per_call(shop, db_session, on_sale_event, fake_provider):
    payment_id = late_purchase(shop, db_session, on_sale_event, fake_provider)
    login(shop)

    first = review(shop, payment_id, "annotate", "Primera nota")
    second = review(shop, payment_id, "annotate", "Primera nota")

    assert (first.status_code, first.json()["changed"]) == (200, True)
    assert (second.status_code, second.json()["changed"]) == (200, True)
    assert [row.reason for row in admin_events(db_session, payment_id, "NOTE")] == [
        "NOTE: Primera nota",
        "NOTE: Primera nota",
    ]
    assert reload(db_session, payment_id).review_required is True


def test_annotate_requires_an_open_review(shop, db_session, on_sale_event, fake_provider):
    payment_id = approved_purchase(shop, db_session, on_sale_event, fake_provider)
    login(shop)

    response = review(shop, payment_id, "annotate")

    assert (response.status_code, response.json()["code"]) == (409, "PAYMENT_STATE_CONFLICT")


def test_close_review_closes_once(shop, db_session, on_sale_event, fake_provider):
    payment_id = late_purchase(shop, db_session, on_sale_event, fake_provider)
    login(shop)

    first = review(shop, payment_id, "close_review", "Pago tardío; se gestiona devolución")
    second = review(shop, payment_id, "close_review", "Pago tardío; se gestiona devolución")

    assert first.status_code == 200, first.text
    assert first.json()["changed"] is True
    assert (second.status_code, second.json()["changed"]) == (200, False)
    payment = reload(db_session, payment_id)
    assert (payment.review_required, payment.review_resolution) == (False, "CLOSED")
    assert payment.review_resolved_at is not None
    assert payment.status == "late_approved"
    assert tickets_of(db_session, payment_id) == []
    assert len(admin_events(db_session, payment_id, "REVIEW_CLOSED")) == 1


def test_close_review_without_open_review_is_409(shop, db_session, on_sale_event, fake_provider):
    payment_id = approved_purchase(shop, db_session, on_sale_event, fake_provider)
    login(shop)

    response = review(shop, payment_id, "close_review")

    assert (response.status_code, response.json()["code"]) == (409, "PAYMENT_STATE_CONFLICT")


def test_close_review_waits_for_the_duplicate_charge_refund(shop, db_session, on_sale_event, fake_provider):
    payment_id = approved_purchase(shop, db_session, on_sale_event, fake_provider)
    fake_provider.set_payment("mp-2", "approved", payment_id, "2000.00")
    assert deliver(shop, "mp-2").status_code == 200
    login(shop)

    blocked = review(shop, payment_id, "close_review")
    fake_provider.set_payment("mp-2", "refunded", payment_id, "2000.00", refunded="2000.00")
    assert deliver(shop, "mp-2").status_code == 200
    allowed = review(shop, payment_id, "close_review")

    assert (blocked.status_code, blocked.json()["code"]) == (409, "DUPLICATE_CHARGE_UNRESOLVED")
    assert (allowed.status_code, allowed.json()["changed"]) == (200, True)
    assert len(tickets_of(db_session, payment_id)) == 2


def test_mark_refund_requested_on_late_approval_is_idempotent(shop, db_session, on_sale_event, fake_provider):
    payment_id = late_purchase(shop, db_session, on_sale_event, fake_provider)
    login(shop)

    first = review(shop, payment_id, "mark_refund_requested", "Devolución iniciada en Mercado Pago")
    second = review(shop, payment_id, "mark_refund_requested", "Devolución iniciada en Mercado Pago")

    assert (first.status_code, first.json()["changed"]) == (200, True)
    assert (second.status_code, second.json()["changed"]) == (200, False)
    assert [row.reason for row in admin_events(db_session, payment_id, "REFUND_REQUESTED")] == ["REFUND_REQUESTED"]
    assert counters(db_session, on_sale_event.id) == (0, 0)
    assert reload(db_session, payment_id).status == "late_approved"


def test_refund_detected_allows_a_new_refund_request(shop, db_session, on_sale_event, fake_provider):
    payment_id = late_purchase(shop, db_session, on_sale_event, fake_provider)
    login(shop)
    assert review(shop, payment_id, "mark_refund_requested").json()["changed"] is True

    fake_provider.set_payment("mp-late", "refunded", payment_id, "2000.00", refunded="2000.00")
    assert deliver(shop, "mp-late").status_code == 200

    assert reload(db_session, payment_id).status == "refunded"
    assert len(admin_events(db_session, payment_id, "REFUND_DETECTED")) == 1
    assert counters(db_session, on_sale_event.id) == (0, 0)


def test_mark_refund_requested_with_tickets_needs_a_suspended_or_postponed_event(
    shop, db_session, on_sale_event, fake_provider
):
    """D-06: an event that takes place admits no refund; T110 adds the occurrence mark."""
    payment_id = approved_purchase(shop, db_session, on_sale_event, fake_provider)
    login(shop)

    response = review(shop, payment_id, "mark_refund_requested")

    assert (response.status_code, response.json()["code"]) == (409, "PAYMENT_STATE_CONFLICT")
    assert admin_events(db_session, payment_id, "REFUND_REQUESTED") == []
    assert {ticket.status for ticket in tickets_of(db_session, payment_id)} == {"active"}
    assert counters(db_session, on_sale_event.id) == (0, 2)


def test_review_policy_pending_is_never_answered(shop, db_session, on_sale_event, fake_provider):
    payment_id = late_purchase(shop, db_session, on_sale_event, fake_provider)
    login(shop)

    codes = {review(shop, payment_id, action).json().get("code") for action in ("issue_tickets", "annotate")}

    assert "REVIEW_POLICY_PENDING" not in codes


def test_review_rejects_unknown_action_and_missing_reason(shop, db_session, on_sale_event, fake_provider):
    payment_id = late_purchase(shop, db_session, on_sale_event, fake_provider)
    login(shop)

    unknown = review(shop, payment_id, "approve_anyway")
    missing = shop.post(f"/v1/admin/payments/{payment_id}/review", json={"action": "close_review"})

    assert (unknown.status_code, unknown.json()["code"]) == (400, "BAD_REQUEST")
    assert (missing.status_code, missing.json()["code"]) == (400, "MISSING_REASON")
    assert reload(db_session, payment_id).review_required is True


# --- T064: administrative ticket correction ---------------------------------------------


def cancel(shop, payment_id, tickets, reason="Corrección por contracargo revisado"):
    return shop.post(
        "/v1/admin/tickets/cancel",
        json={"payment_id": str(payment_id), "tickets": tickets, "reason": reason},
    )


def test_cancel_tickets_with_explicit_capacity_decision(shop, db_session, on_sale_event, fake_provider):
    payment_id = approved_purchase(shop, db_session, on_sale_event, fake_provider)
    first, second = tickets_of(db_session, payment_id)
    login(shop)

    response = cancel(
        shop,
        payment_id,
        [
            {"ticket_id": str(first.id), "release_capacity": True},
            {"ticket_id": str(second.id), "release_capacity": False},
        ],
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["released_units"] == 1
    assert body["cancellation_reason"] == "Corrección por contracargo revisado"
    assert body["cancelled_at"].endswith("Z")
    assert [(item["ticket_id"], item["capacity_released"]) for item in body["cancelled"]] == [
        (str(first.id), True),
        (str(second.id), False),
    ]
    db_session.expire_all()
    rows = tickets_of(db_session, payment_id)
    assert [(row.status, row.capacity_released) for row in rows] == [("cancelled", True), ("cancelled", False)]
    assert all(row.cancelled_at is not None for row in rows)
    assert counters(db_session, on_sale_event.id) == (0, 1)
    audit = db_session.scalars(select(EventAuditLog).where(EventAuditLog.action == "tickets.cancel")).one()
    assert (audit.actor_label, audit.event_id) == (ADMIN_TEST_USER, on_sale_event.id)
    assert "access_token" not in str(audit.after)


def test_cancel_is_idempotent_for_already_cancelled_tickets(shop, db_session, on_sale_event, fake_provider):
    payment_id = approved_purchase(shop, db_session, on_sale_event, fake_provider)
    ticket = tickets_of(db_session, payment_id)[0]
    login(shop)
    payload = [{"ticket_id": str(ticket.id), "release_capacity": True}]

    first = cancel(shop, payment_id, payload).json()
    second = cancel(shop, payment_id, payload).json()

    assert first["released_units"] == 1
    assert (second["cancelled"], second["released_units"]) == ([], 0)
    assert counters(db_session, on_sale_event.id) == (0, 1)
    db_session.expire_all()
    assert len(db_session.scalars(select(EventAuditLog).where(EventAuditLog.action == "tickets.cancel")).all()) == 1


def test_cancel_requires_an_explicit_capacity_decision(shop, db_session, on_sale_event, fake_provider):
    payment_id = approved_purchase(shop, db_session, on_sale_event, fake_provider)
    ticket = tickets_of(db_session, payment_id)[0]
    login(shop)

    response = cancel(shop, payment_id, [{"ticket_id": str(ticket.id)}])

    assert (response.status_code, response.json()["code"]) == (400, "BAD_REQUEST")
    assert tickets_of(db_session, payment_id)[0].status == "active"


def test_cancel_rejects_a_ticket_of_another_purchase_atomically(shop, db_session, on_sale_event, fake_provider):
    payment_id = approved_purchase(shop, db_session, on_sale_event, fake_provider)
    other_id = approved_purchase(shop, db_session, on_sale_event, fake_provider, mp_id="mp-other")
    own = tickets_of(db_session, payment_id)[0]
    foreign = tickets_of(db_session, other_id)[0]
    login(shop)

    response = cancel(
        shop,
        payment_id,
        [
            {"ticket_id": str(own.id), "release_capacity": True},
            {"ticket_id": str(foreign.id), "release_capacity": True},
        ],
    )

    assert (response.status_code, response.json()["code"]) == (400, "BAD_REQUEST")
    db_session.expire_all()
    assert db_session.get(Ticket, own.id).status == "active"
    assert db_session.get(Ticket, foreign.id).status == "active"
    assert counters(db_session, on_sale_event.id) == (0, 4)


def test_cancel_counter_incident_rolls_back(shop, db_session, on_sale_event, fake_provider):
    payment_id = approved_purchase(shop, db_session, on_sale_event, fake_provider)
    ticket = tickets_of(db_session, payment_id)[0]
    event = db_session.get(Event, on_sale_event.id)
    event.sold_quantity = 0
    db_session.commit()
    login(shop)

    response = cancel(shop, payment_id, [{"ticket_id": str(ticket.id), "release_capacity": True}])

    assert response.status_code == 500
    db_session.expire_all()
    assert db_session.get(Ticket, ticket.id).status == "active"


def test_cancel_requires_session_reason_and_existing_purchase(shop, db_session, on_sale_event, fake_provider):
    payment_id = approved_purchase(shop, db_session, on_sale_event, fake_provider)
    ticket = tickets_of(db_session, payment_id)[0]
    payload = [{"ticket_id": str(ticket.id), "release_capacity": False}]

    assert cancel(shop, payment_id, payload).status_code == 401
    login(shop)
    missing = shop.post(
        "/v1/admin/tickets/cancel", json={"payment_id": str(payment_id), "tickets": payload}
    )
    assert (missing.status_code, missing.json()["code"]) == (400, "MISSING_REASON")
    assert cancel(shop, uuid.uuid4(), payload).status_code == 404
