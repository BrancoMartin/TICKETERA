"""Purchase integration tests (T047) and the public contracts of T045/T046.

T047: purchase -> webhook -> tickets -> outbox -> ticket view, without concurrency
(spec.md US1 scenarios 1-6; SC-003, SC-004, SC-014; SC-012 partially, no sandbox),
including several events on sale at once (D-24).
T045: contracts.md §5.1-§5.3 and FR-062..FR-068.
T046: contracts.md §3.2 public states and their evaluation order.
Every value is TEST DATA.
"""

from __future__ import annotations

import io
import uuid
from datetime import UTC, datetime, timedelta

import pytest
import qrcode
from factories import make_event, make_payment
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from test_payment_flow import RecordingSender, deliver, reload, start, tickets_of
from test_reconciliation import expire_now, login

from src.models import EmailOutbox, Event, Payment, PaymentEvent, WebhookEvent
from src.services import webhooks
from src.services.expiry import expire_payment
from src.services.outbox import send_pending

START = "/v1/payments/start"
STATUS_KEYS = {
    "payment_id",
    "status",
    "quantity",
    "total",
    "currency",
    "created_at",
    "expires_at",
    "approved_at",
}


def buyer(event: Event | None = None, **overrides) -> dict:
    values = {
        "buyer_name": "Ana",
        "buyer_lastname": "Test",
        "buyer_email": "ana@example.com",
        "quantity": 2,
    }
    if event is not None:
        values["event_slug"] = event.slug
    values.update(overrides)
    return values


def post_start(shop, payload: dict, key: str | None = None):
    return shop.post(START, json=payload, headers={"Idempotency-Key": key or str(uuid.uuid4())})


def counters(db: Session, event: Event) -> tuple[int, int]:
    db.expire_all()
    current = db.get(Event, event.id)
    return current.reserved_quantity, current.sold_quantity


def public_status(shop, payment_id) -> str:
    response = shop.get(f"/v1/payments/{payment_id}/status")
    assert response.status_code == 200, response.text
    return response.json()["status"]


def same_session_factory(db: Session):
    connection = db.connection()
    return lambda: Session(bind=connection, join_transaction_mode="create_savepoint")


def age_history(db: Session, payment_id) -> None:
    """Move the payment history one minute back.

    Each test runs inside one outer transaction, so PostgreSQL ``now()`` is frozen; in
    production every notification is its own transaction and later rows are newer.
    """
    shift = timedelta(minutes=1)
    db.execute(
        update(WebhookEvent)
        .where(WebhookEvent.external_reference == str(payment_id))
        .values(last_attempt_at=WebhookEvent.last_attempt_at - shift)
    )
    db.execute(
        update(PaymentEvent)
        .where(PaymentEvent.payment_id == payment_id)
        .values(created_at=PaymentEvent.created_at - shift)
    )
    db.commit()


def make_processing_fail(monkeypatch) -> None:
    def boom(*args, **kwargs):
        raise RuntimeError("synthetic processing failure")

    monkeypatch.setattr(webhooks, "process_provider_payment", boom)


# --- T047: purchase flow end to end ------------------------------------------------------


def test_full_purchase_flow_issues_tickets_sends_email_and_shows_them(
    shop, db_session, on_sale_event, fake_provider, shop_settings
):
    # US1-1 and SC-004: the backend computes the total; the buyer cannot send prices.
    rejected = post_start(shop, buyer(on_sale_event, total="1.00"))
    assert rejected.status_code == 400
    assert counters(db_session, on_sale_event) == (0, 0)

    key = str(uuid.uuid4())
    response = post_start(shop, buyer(on_sale_event), key)
    assert response.status_code == 200, response.text
    data = response.json()
    assert (data["quantity"], data["unit_price"], data["total"]) == (2, "1000.00", "2000.00")
    assert data["payment_url"].startswith("https://checkout.test.invalid/")
    payment_id = uuid.UUID(data["payment_id"])
    assert counters(db_session, on_sale_event) == (2, 0)
    assert public_status(shop, payment_id) == "pending"

    # US1-6: the same key reuses the purchase; no second reservation nor preference.
    replay = post_start(shop, buyer(on_sale_event), key)
    assert replay.status_code == 200
    assert replay.json()["payment_id"] == str(payment_id)
    assert counters(db_session, on_sale_event) == (2, 0)
    assert len(fake_provider.preferences) == 1

    # US1-2: approved and confirmed against the provider -> exactly 2 active tickets.
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    assert deliver(shop, "mp-1").json() == {"status": "success"}
    tickets = tickets_of(db_session, payment_id)
    assert [(t.ticket_sequence, t.status) for t in tickets] == [(1, "active"), (2, "active")]
    assert counters(db_session, on_sale_event) == (0, 2)
    assert public_status(shop, payment_id) == "approved"
    outbox = db_session.scalars(select(EmailOutbox).where(EmailOutbox.payment_id == payment_id)).all()
    assert len(outbox) == 1

    # The email carries one access link per ticket; each link opens its own ticket.
    sender = RecordingSender()
    assert send_pending(same_session_factory(db_session), shop_settings, sender).sent == 1
    body = sender.messages[0].get_body(("plain",)).get_content()
    for ticket in tickets:
        assert f"https://shop.test.invalid/ticket/{ticket.access_token}" in body
        view = shop.get(f"/v1/tickets/{ticket.access_token}")
        assert view.status_code == 200
        assert view.json()["ticket_sequence"] == ticket.ticket_sequence
        assert view.json()["event"]["slug"] == on_sale_event.slug


def test_unconfirmed_or_non_approved_notifications_never_issue(shop, db_session, on_sale_event, fake_provider):
    # US1-3: pending, rejected, unsigned or unknown-to-the-provider notifications.
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "pending", payment_id, "2000.00")
    assert deliver(shop, "mp-1").status_code == 200
    fake_provider.set_payment("mp-1", "rejected", payment_id, "2000.00")
    assert deliver(shop, "mp-1").status_code == 200
    fake_provider.set_payment("mp-2", "approved", payment_id, "2000.00")
    assert deliver(shop, "mp-2", secret="not-the-secret").status_code == 400
    assert deliver(shop, "mp-missing").json() == {"status": "ignored"}

    # data-model.md §3.3.2: provider pending maps to local in_process; rejected keeps it.
    assert tickets_of(db_session, payment_id) == []
    assert counters(db_session, on_sale_event) == (2, 0)
    assert reload(db_session, payment_id).status == "in_process"
    assert public_status(shop, payment_id) == "processing"


def test_event_without_date_or_capacity_cannot_be_sold(shop, db_session):
    # US1-4: an event with pending data cannot be published, so it cannot be bought.
    draft = make_event(is_published=False, event_date=None, capacity=None)
    db_session.add(draft)
    db_session.commit()
    response = post_start(shop, buyer(draft))
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"
    assert db_session.scalar(select(Payment).where(Payment.event_id == draft.id)) is None

    draft.is_published = True
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_six_tickets_are_rejected_without_reserving(shop, db_session, on_sale_event):
    # US1-5 and SC-003, also with a manipulated client.
    response = post_start(shop, buyer(on_sale_event, quantity=6))
    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_QUANTITY"
    assert counters(db_session, on_sale_event) == (0, 0)


def test_amount_mismatch_never_issues_and_is_audited(shop, db_session, on_sale_event, fake_provider):
    # SC-014: review flagged, no tickets, an audit row with the reason.
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "1999.99")
    assert deliver(shop, "mp-1").status_code == 200
    assert tickets_of(db_session, payment_id) == []
    payment = reload(db_session, payment_id)
    assert (payment.review_required, payment.review_reason) == (True, "AMOUNT_MISMATCH")
    assert payment.review_opened_at is not None
    assert payment.review_flags == [{"code": "AMOUNT_MISMATCH"}]
    observed = db_session.scalars(
        select(PaymentEvent).where(
            PaymentEvent.payment_id == payment_id, PaymentEvent.merchant_payment_id == "mp-1"
        )
    ).all()
    assert [(row.provider_status, row.source) for row in observed] == [("approved", "webhook")]
    assert public_status(shop, payment_id) == "under_review"


def test_two_events_on_sale_keep_purchases_apart(shop, db_session, fake_provider):
    # D-24: several published events on sale at once.
    first = make_event(is_published=True, sales_status="on_sale", capacity=10, max_tickets_per_purchase=5)
    second = make_event(
        is_published=True, sales_status="on_sale", capacity=10, max_tickets_per_purchase=5, price=500
    )
    db_session.add_all([first, second])
    db_session.commit()

    response = post_start(shop, buyer())
    assert response.status_code == 409
    assert response.json()["code"] == "EVENT_REQUIRED"
    assert counters(db_session, first) == (0, 0)
    assert counters(db_session, second) == (0, 0)

    first_payment = start(shop, first, quantity=2)
    second_payment = start(shop, second, quantity=3)
    assert reload(db_session, second_payment).amount == 1500
    fake_provider.set_payment("mp-a", "approved", first_payment, "2000.00")
    fake_provider.set_payment("mp-b", "approved", second_payment, "1500.00")
    deliver(shop, "mp-a")
    deliver(shop, "mp-b")

    assert counters(db_session, first) == (0, 2)
    assert counters(db_session, second) == (0, 3)
    for payment_id, event in ((first_payment, first), (second_payment, second)):
        tickets = tickets_of(db_session, payment_id)
        assert {t.event_id for t in tickets} == {event.id}
        view = shop.get(f"/v1/tickets/{tickets[0].access_token}").json()
        assert view["event"]["slug"] == event.slug


# --- T046: public payment status (contracts.md §3.2) ------------------------------------


def test_status_response_exposes_only_public_fields(shop, db_session, on_sale_event):
    payment_id = start(shop, on_sale_event)
    response = shop.get(f"/v1/payments/{payment_id}/status")
    assert response.status_code == 200
    assert set(response.json()) == STATUS_KEYS
    payment = reload(db_session, payment_id)
    for secret in (payment.buyer_email, payment.buyer_name, payment.preference_id, str(payment.idempotency_key)):
        assert secret not in response.text


def test_expired_purchase_shows_expired(shop, db_session, on_sale_event):
    payment_id = start(shop, on_sale_event)
    expire_now(db_session, payment_id)
    assert expire_payment(db_session, payment_id) is True
    db_session.commit()
    assert public_status(shop, payment_id) == "expired"
    assert counters(db_session, on_sale_event) == (0, 0)


def test_legacy_rejected_payment_shows_rejected(shop, db_session, on_sale_event):
    # The new flow never reaches local "rejected"; this fixture seeds a legacy row.
    legacy = make_payment(
        on_sale_event, status="rejected", reservation_status="released", rejected_at=datetime.now(UTC)
    )
    db_session.add(legacy)
    db_session.commit()
    assert public_status(shop, legacy.id) == "rejected"


def test_failed_webhook_shows_error_until_a_verified_state_arrives(
    shop, db_session, on_sale_event, fake_provider, monkeypatch
):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "in_process", payment_id, "2000.00")
    deliver(shop, "mp-1")
    assert public_status(shop, payment_id) == "processing"
    age_history(db_session, payment_id)

    # `error` precedes `processing`: the last notification for the payment failed.
    event_id = str(uuid.uuid4())
    with monkeypatch.context() as patch:
        make_processing_fail(patch)
        assert deliver(shop, "mp-1", event_id=event_id).status_code == 500
    row = db_session.scalars(select(WebhookEvent).where(WebhookEvent.provider_event_id == event_id)).one()
    assert (row.result, row.external_reference) == ("error", str(payment_id))
    assert public_status(shop, payment_id) == "error"
    assert tickets_of(db_session, payment_id) == []

    # The retry is verified against the provider and leaves the error behind.
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    assert deliver(shop, "mp-1", event_id=event_id).json() == {"status": "success"}
    assert public_status(shop, payment_id) == "approved"


def test_under_review_precedes_error(shop, db_session, on_sale_event, fake_provider, monkeypatch):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "1.00")
    deliver(shop, "mp-1")
    age_history(db_session, payment_id)
    event_id = str(uuid.uuid4())
    with monkeypatch.context() as patch:
        make_processing_fail(patch)
        assert deliver(shop, "mp-1", event_id=event_id).status_code == 500
    row = db_session.scalars(select(WebhookEvent).where(WebhookEvent.provider_event_id == event_id)).one()
    assert (row.result, row.external_reference) == ("error", str(payment_id))
    assert reload(db_session, payment_id).status == "pending"
    assert public_status(shop, payment_id) == "under_review"


def test_late_approval_in_mediation_stays_under_review_and_never_approved(
    shop, db_session, on_sale_event, fake_provider
):
    # Mandatory case of §3.2: late_approved -> in_mediation (zero tickets) is under_review,
    # never refunded; closing the review without issuance is still not approved.
    payment_id = start(shop, on_sale_event)
    expire_now(db_session, payment_id)
    fake_provider.set_payment("mp-late", "approved", payment_id, "2000.00")
    deliver(shop, "mp-late")
    assert reload(db_session, payment_id).status == "late_approved"
    assert public_status(shop, payment_id) == "under_review"

    fake_provider.set_payment("mp-late", "in_mediation", payment_id, "2000.00")
    assert deliver(shop, "mp-late").status_code == 200
    assert tickets_of(db_session, payment_id) == []
    assert public_status(shop, payment_id) == "under_review"

    login(shop)
    closed = shop.post(
        f"/v1/admin/payments/{payment_id}/review",
        json={"action": "close_review", "reason": "Revisión cerrada sin emisión"},
    )
    assert closed.status_code == 200, closed.text
    payment = reload(db_session, payment_id)
    assert (payment.status, payment.review_required) == ("in_mediation", False)
    # §3.2 table: in_mediation without an open review belongs to the refunded family.
    assert public_status(shop, payment_id) == "refunded"
    assert tickets_of(db_session, payment_id) == []


# --- T045: ticket view and QR (contracts.md §5, FR-062..FR-068) ---------------------------


def approved_tickets(shop, db_session, event, fake_provider, quantity=2):
    payment_id = start(shop, event, quantity=quantity)
    fake_provider.set_payment("mp-1", "approved", payment_id, f"{1000 * quantity}.00")
    deliver(shop, "mp-1")
    return payment_id, tickets_of(db_session, payment_id)


def test_each_ticket_has_distinct_access_and_qr_tokens(shop, db_session, on_sale_event, fake_provider):
    # FR-062, FR-063.
    _, tickets = approved_tickets(shop, db_session, on_sale_event, fake_provider, quantity=3)
    tokens = [t.access_token for t in tickets] + [t.qr_token for t in tickets]
    assert len(set(tokens)) == 6
    assert len({t.id for t in tickets}) == 3


def test_ticket_view_uses_the_same_access_token_and_private_headers(
    shop, db_session, on_sale_event, fake_provider
):
    # FR-066..FR-068 and §5.1 headers.
    _, tickets = approved_tickets(shop, db_session, on_sale_event, fake_provider)
    ticket = tickets[0]
    view = shop.get(f"/v1/tickets/{ticket.access_token}")
    assert view.status_code == 200
    assert view.json()["qr_code_url"] == f"https://api.test.invalid/v1/tickets/{ticket.access_token}/qr.png"
    assert "ana@example.com" not in view.text
    assert str(tickets[1].access_token) not in view.text
    for response in (
        view,
        shop.get(f"/v1/tickets/{ticket.access_token}/qr.png"),
        shop.get(f"/v1/tickets/{uuid.uuid4()}"),
        shop.get("/v1/tickets/not-a-token"),
    ):
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["referrer-policy"] == "no-referrer"


def test_qr_image_encodes_only_the_qr_token(shop, db_session, on_sale_event, fake_provider):
    # FR-064, FR-068: the image is the QR of the opaque qr_token and nothing else.
    _, tickets = approved_tickets(shop, db_session, on_sale_event, fake_provider)
    ticket = tickets[0]
    png = shop.get(f"/v1/tickets/{ticket.access_token}/qr.png").content

    def qr_png(text: str) -> bytes:
        buffer = io.BytesIO()
        qrcode.make(text, box_size=10, border=2).save(buffer, format="PNG")
        return buffer.getvalue()

    assert png == qr_png(str(ticket.qr_token))
    assert png != qr_png(str(ticket.access_token))
    assert shop.get(f"/v1/tickets/{uuid.uuid4()}/qr.png").status_code == 404


def test_ticket_of_an_unpublished_event_stays_accessible(shop, db_session, on_sale_event, fake_provider):
    # §5.1: the buyer already holds the link, so unpublishing never hides the ticket.
    _, tickets = approved_tickets(shop, db_session, on_sale_event, fake_provider)
    event = db_session.get(Event, on_sale_event.id)
    event.sales_status = "closed"
    event.is_published = False
    db_session.commit()
    assert shop.get(f"/v1/tickets/{tickets[0].access_token}").status_code == 200
    assert shop.get(f"/v1/tickets/{tickets[0].access_token}/qr.png").status_code == 200


def test_legacy_qr_token_route_is_not_implemented(shop, db_session, on_sale_event, fake_provider):
    # §5.3: the platform never serves a QR by qr_token.
    _, tickets = approved_tickets(shop, db_session, on_sale_event, fake_provider)
    response = shop.get(f"/v1/tickets/qr/{tickets[0].qr_token}.png")
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"

