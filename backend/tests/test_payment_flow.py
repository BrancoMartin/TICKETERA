"""Webhook, provider processing, issuance, outbox, status and ticket view.

Covers T035-T040, T045, T046 (backend) and T102 against contracts.md §3.2, §4.1, §5
and data-model.md §3.3.2, §4.3, §4.9. Every value is TEST DATA.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage

from conftest import WEBHOOK_TEST_SECRET
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.models import EmailOutbox, Event, Payment, PaymentEvent, Ticket, WebhookEvent
from src.services.outbox import send_pending
from src.services.webhooks import sign

WEBHOOK = "/v1/webhooks/mercado-pago"


def start(shop, event, quantity=2) -> uuid.UUID:
    response = shop.post(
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
    assert response.status_code == 200, response.text
    return uuid.UUID(response.json()["payment_id"])


def deliver(shop, provider_payment_id: str, *, event_id: str | None = None, secret=WEBHOOK_TEST_SECRET):
    request_id = str(uuid.uuid4())
    ts = "1700000000"
    signature = sign(secret, provider_payment_id, request_id, ts)
    return shop.post(
        f"{WEBHOOK}?data.id={provider_payment_id}&type=payment",
        json={"id": event_id or str(uuid.uuid4()), "type": "payment", "data": {"id": provider_payment_id}},
        headers={"x-signature": f"ts={ts},v1={signature}", "x-request-id": request_id},
    )


def reload(db: Session, payment_id: uuid.UUID) -> Payment:
    db.expire_all()
    return db.get(Payment, payment_id)


def tickets_of(db: Session, payment_id: uuid.UUID) -> list[Ticket]:
    return list(
        db.scalars(select(Ticket).where(Ticket.payment_id == payment_id).order_by(Ticket.ticket_sequence))
    )


def test_invalid_signature_is_rejected(shop, on_sale_event, fake_provider):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    response = deliver(shop, "mp-1", secret="wrong-secret")
    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_SIGNATURE"


def test_missing_request_id_is_rejected(shop, db_session, on_sale_event, fake_provider):
    # contracts.md §4.1: x-request-id is mandatory unless profile local with an empty secret.
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    ts = "1700000000"
    signature = sign(WEBHOOK_TEST_SECRET, "mp-1", None, ts)  # manifest without request-id
    response = shop.post(
        f"{WEBHOOK}?data.id=mp-1&type=payment",
        json={"id": str(uuid.uuid4()), "type": "payment", "data": {"id": "mp-1"}},
        headers={"x-signature": f"ts={ts},v1={signature}"},
    )
    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_SIGNATURE"
    assert reload(db_session, payment_id).status == "pending"
    assert tickets_of(db_session, payment_id) == []
    assert db_session.scalar(select(func.count()).select_from(WebhookEvent)) == 0


def test_missing_or_malformed_signature_is_rejected(shop, db_session, on_sale_event, fake_provider):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    body = {"id": str(uuid.uuid4()), "type": "payment", "data": {"id": "mp-1"}}
    for headers in ({"x-request-id": "r-1"}, {"x-signature": "garbage", "x-request-id": "r-1"}):
        response = shop.post(f"{WEBHOOK}?data.id=mp-1&type=payment", json=body, headers=headers)
        assert response.status_code == 400
        assert response.json()["code"] == "INVALID_SIGNATURE"
    assert tickets_of(db_session, payment_id) == []
    assert db_session.scalar(select(func.count()).select_from(WebhookEvent)) == 0


def test_issue_tickets_called_twice_never_duplicates(shop, db_session, on_sale_event):
    from src.services.issuance import issue_tickets

    payment_id = start(shop, on_sale_event, quantity=3)
    payment = db_session.get(Payment, payment_id)
    assert issue_tickets(db_session, payment) == 3
    assert issue_tickets(db_session, payment) == 0
    assert [t.ticket_sequence for t in tickets_of(db_session, payment_id)] == [1, 2, 3]


def test_approved_webhook_issues_tickets_once(shop, db_session, on_sale_event, fake_provider):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    event_id = str(uuid.uuid4())

    first = deliver(shop, "mp-1", event_id=event_id)
    assert first.status_code == 200
    assert first.json() == {"status": "success"}
    payment = reload(db_session, payment_id)
    assert payment.status == "approved"
    assert payment.reservation_status == "converted"
    assert payment.merchant_payment_id == "mp-1"
    tickets = tickets_of(db_session, payment_id)
    assert [t.ticket_sequence for t in tickets] == [1, 2]
    assert all(t.event_id == on_sale_event.id for t in tickets)
    event = db_session.get(Event, on_sale_event.id)
    assert (event.reserved_quantity, event.sold_quantity) == (0, 2)
    outbox = db_session.scalars(select(EmailOutbox).where(EmailOutbox.payment_id == payment_id)).all()
    assert len(outbox) == 1
    assert "qr_token" not in str(outbox[0].payload)

    duplicate = deliver(shop, "mp-1", event_id=event_id)
    assert duplicate.json() == {"status": "duplicate"}
    redelivered = deliver(shop, "mp-1")  # new notification, same provider state
    assert redelivered.status_code == 200
    assert len(tickets_of(db_session, payment_id)) == 2
    event = db_session.get(Event, on_sale_event.id)
    assert event.sold_quantity == 2


def test_amount_mismatch_opens_review_without_tickets(shop, db_session, on_sale_event, fake_provider):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "1.00")
    assert deliver(shop, "mp-1").status_code == 200
    payment = reload(db_session, payment_id)
    assert payment.status == "pending"
    assert payment.review_required is True
    assert payment.review_reason == "AMOUNT_MISMATCH"
    assert payment.review_flags == [{"code": "AMOUNT_MISMATCH"}]
    assert payment.provider_status == "approved"
    assert tickets_of(db_session, payment_id) == []
    status = shop.get(f"/v1/payments/{payment_id}/status").json()["status"]
    assert status == "under_review"


def test_late_approval_after_expiry_never_issues(shop, db_session, on_sale_event, fake_provider):
    payment_id = start(shop, on_sale_event)
    payment = db_session.get(Payment, payment_id)
    payment.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.commit()
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    assert deliver(shop, "mp-1").status_code == 200
    payment = reload(db_session, payment_id)
    assert payment.status == "late_approved"
    assert payment.reservation_status == "released"
    assert payment.review_reason == "LATE_APPROVAL"
    assert tickets_of(db_session, payment_id) == []
    event = db_session.get(Event, on_sale_event.id)
    assert (event.reserved_quantity, event.sold_quantity) == (0, 0)


def test_provider_outage_marks_error_and_retry_recovers(shop, db_session, on_sale_event, fake_provider):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    fake_provider.fail_lookup = True
    event_id = str(uuid.uuid4())
    assert deliver(shop, "mp-1", event_id=event_id).status_code == 500
    row = db_session.scalars(select(WebhookEvent).where(WebhookEvent.provider_event_id == event_id)).one()
    assert row.result == "error"

    fake_provider.fail_lookup = False
    retry = deliver(shop, "mp-1", event_id=event_id)
    assert retry.json() == {"status": "success"}
    db_session.expire_all()
    row = db_session.scalars(select(WebhookEvent).where(WebhookEvent.provider_event_id == event_id)).one()
    assert (row.result, row.attempts) == ("processed", 2)
    assert reload(db_session, payment_id).status == "approved"


def test_unknown_reference_is_ignored(shop, fake_provider):
    fake_provider.set_payment("mp-x", "approved", uuid.uuid4(), "10.00")
    response = deliver(shop, "mp-x")
    assert response.json() == {"status": "ignored"}


def test_full_refund_and_duplicate_charge(shop, db_session, on_sale_event, fake_provider):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    deliver(shop, "mp-1")

    fake_provider.set_payment("mp-2", "approved", payment_id, "2000.00")
    deliver(shop, "mp-2")
    payment = reload(db_session, payment_id)
    assert payment.status == "approved"
    assert payment.review_reason == "DUPLICATE_CHARGE"
    assert {"code": "DUPLICATE_CHARGE"} in payment.review_flags
    assert len(tickets_of(db_session, payment_id)) == 2

    fake_provider.set_payment("mp-1", "refunded", payment_id, "2000.00", refunded="2000.00")
    deliver(shop, "mp-1")
    payment = reload(db_session, payment_id)
    assert payment.status == "refunded"
    assert payment.refunded_amount == payment.amount
    assert shop.get(f"/v1/payments/{payment_id}/status").json()["status"] == "refunded"


def test_pending_then_rejected_keeps_reservation(shop, db_session, on_sale_event, fake_provider):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "in_process", payment_id, "2000.00")
    deliver(shop, "mp-1")
    assert reload(db_session, payment_id).status == "in_process"
    assert shop.get(f"/v1/payments/{payment_id}/status").json()["status"] == "processing"
    fake_provider.set_payment("mp-1", "rejected", payment_id, "2000.00")
    deliver(shop, "mp-1")
    payment = reload(db_session, payment_id)
    assert payment.reservation_status == "held"
    assert payment.provider_status == "rejected"
    history = db_session.scalar(
        select(func.count()).select_from(PaymentEvent).where(PaymentEvent.payment_id == payment_id)
    )
    assert history >= 3


def test_ticket_view_and_qr_do_not_leak_secrets(shop, db_session, on_sale_event, fake_provider):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    deliver(shop, "mp-1")
    ticket = tickets_of(db_session, payment_id)[0]

    view = shop.get(f"/v1/tickets/{ticket.access_token}")
    assert view.status_code == 200
    assert view.headers["cache-control"] == "no-store"
    text = view.text
    assert str(ticket.qr_token) not in text
    assert str(ticket.id) not in text
    assert str(payment_id) not in text
    assert view.json()["buyer_email_masked"] == "a***@example.com"

    qr = shop.get(f"/v1/tickets/{ticket.access_token}/qr.png")
    assert qr.status_code == 200
    assert qr.headers["content-type"] == "image/png"
    assert shop.get(f"/v1/tickets/{uuid.uuid4()}").status_code == 404
    assert shop.get("/v1/tickets/not-a-token").status_code == 400


class RecordingSender:
    def __init__(self) -> None:
        self.messages: list[EmailMessage] = []

    def send(self, message: EmailMessage) -> None:
        self.messages.append(message)


def test_outbox_sends_once_with_access_links(shop, db_session, on_sale_event, fake_provider, shop_settings):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    deliver(shop, "mp-1")
    connection = db_session.connection()

    def factory() -> Session:
        return Session(bind=connection, join_transaction_mode="create_savepoint")

    sender = RecordingSender()
    result = send_pending(factory, shop_settings, sender)
    assert (result.sent, result.failed) == (1, 0)
    body = sender.messages[0].get_body(("plain",)).get_content()
    for ticket in tickets_of(db_session, payment_id):
        assert f"https://shop.test.invalid/ticket/{ticket.access_token}" in body
        assert str(ticket.qr_token) not in body
    assert send_pending(factory, shop_settings, sender).sent == 0
    db_session.expire_all()
    row = db_session.scalars(select(EmailOutbox).where(EmailOutbox.payment_id == payment_id)).one()
    assert row.status == "sent"


def test_outbox_failure_is_retried_with_backoff(shop, db_session, on_sale_event, fake_provider, shop_settings):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    deliver(shop, "mp-1")
    connection = db_session.connection()

    class Failing:
        def send(self, message):
            raise ConnectionError("smtp down")

    result = send_pending(
        lambda: Session(bind=connection, join_transaction_mode="create_savepoint"), shop_settings, Failing()
    )
    assert result.failed == 1
    db_session.expire_all()
    row = db_session.scalars(select(EmailOutbox).where(EmailOutbox.payment_id == payment_id)).one()
    assert row.status == "failed"
    assert row.next_attempt_at is not None


def test_status_of_unknown_payment(shop):
    assert shop.get(f"/v1/payments/{uuid.uuid4()}/status").status_code == 404
    assert shop.get("/v1/payments/nope/status").status_code == 400
