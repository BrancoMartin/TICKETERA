"""Every (local state, provider state) pair of data-model.md §3.3.2 (T053; SC-007, SC-021).

Each case reaches the local state through real notifications, delivers one more and
checks the resulting state, the review, the tickets and the capacity counters. Every
value here is TEST DATA.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select
from test_payment_flow import deliver, reload, start, tickets_of
from test_reconciliation import expire_now, login

from src.models import Event, PaymentEvent
from src.services.expiry import expire_payment

TOTAL = "2000.00"
IN_PROGRESS = ("pending", "in_process", "authorized")
FAILED = ("rejected", "cancelled")
DISPUTES = ("in_mediation", "charged_back")
UNMAPPED, REGRESSION = "UNMAPPED_TRANSITION", "PROVIDER_REGRESSION"


def same(state, reason, events) -> dict:
    return {event: (state, reason) for event in events}


# local state -> provider state -> (new local state, reason of the open review or None)
MATRIX: dict[str, dict[str, tuple[str, str | None]]] = {
    "pending": {
        **same("in_process", None, IN_PROGRESS),
        **same("pending", None, FAILED),
        "approved": ("approved", None),
        **same("pending", UNMAPPED, ("partial", "refunded", *DISPUTES)),
    },
    "in_process": {
        **same("in_process", None, (*IN_PROGRESS, *FAILED)),
        "approved": ("approved", None),
        **same("in_process", UNMAPPED, ("partial", "refunded", *DISPUTES)),
    },
    "approved": {
        **same("approved", REGRESSION, (*IN_PROGRESS, *FAILED)),
        "approved": ("approved", None),
        "partial": ("partially_refunded", "PARTIAL_REFUND"),
        "refunded": ("refunded", "FULL_REFUND"),
        "in_mediation": ("in_mediation", "IN_MEDIATION"),
        "charged_back": ("charged_back", "CHARGEBACK"),
    },
    "partially_refunded": {
        **same("partially_refunded", REGRESSION, (*IN_PROGRESS, *FAILED)),
        "approved": ("partially_refunded", UNMAPPED),
        "partial": ("partially_refunded", "PARTIAL_REFUND"),
        "refunded": ("refunded", "FULL_REFUND"),
        "in_mediation": ("in_mediation", "IN_MEDIATION"),
        "charged_back": ("charged_back", "CHARGEBACK"),
    },
    "refunded": {
        **same("refunded", REGRESSION, (*IN_PROGRESS, *FAILED)),
        **same("refunded", UNMAPPED, ("approved", "partial", *DISPUTES)),
        "refunded": ("refunded", "FULL_REFUND"),
    },
    "in_mediation": {
        **same("in_mediation", REGRESSION, (*IN_PROGRESS, *FAILED)),
        "approved": ("approved", None),
        "partial": ("in_mediation", UNMAPPED),
        # FR-116: a dispute that ends in a confirmed refund has the effects of any refund.
        "refunded": ("refunded", "FULL_REFUND"),
        "in_mediation": ("in_mediation", "IN_MEDIATION"),
        "charged_back": ("charged_back", "CHARGEBACK"),
    },
    "charged_back": {
        **same("charged_back", REGRESSION, (*IN_PROGRESS, *FAILED)),
        **same("charged_back", UNMAPPED, ("approved", "partial", "in_mediation")),
        "refunded": ("refunded", "FULL_REFUND"),
        "charged_back": ("charged_back", "CHARGEBACK"),
    },
    "expired": {
        **same("expired", None, (*IN_PROGRESS, *FAILED)),
        "approved": ("late_approved", "LATE_APPROVAL"),
        **same("expired", UNMAPPED, ("partial", "refunded", *DISPUTES)),
    },
    "late_approved": {
        **same("late_approved", UNMAPPED, (*IN_PROGRESS, *FAILED)),
        "approved": ("late_approved", "LATE_APPROVAL"),
        "partial": ("partially_refunded", "PARTIAL_REFUND"),
        "refunded": ("refunded", None),
        "in_mediation": ("in_mediation", "IN_MEDIATION"),
        "charged_back": ("charged_back", "CHARGEBACK"),
    },
}
for _local, _row in MATRIX.items():
    _row["something_new"] = (_local, "UNKNOWN_PROVIDER_STATUS")

SETUP = {
    "pending": (),
    "in_process": ("in_process",),
    "approved": ("approved",),
    "partially_refunded": ("approved", "partial"),
    "refunded": ("approved", "refunded"),
    "in_mediation": ("approved", "in_mediation"),
    "charged_back": ("approved", "charged_back"),
    "expired": ("EXPIRE",),
    "late_approved": ("EXPIRE", "approved"),
}
CASES = [(local, event, *result) for local, row in MATRIX.items() for event, result in row.items()]


def notify(shop, provider, payment_id, event: str) -> None:
    status, refunded = {"partial": ("approved", "500.00"), "refunded": ("refunded", TOTAL)}.get(
        event, (event, "0")
    )
    provider.set_payment("mp-1", status, payment_id, TOTAL, refunded=refunded)
    assert deliver(shop, "mp-1").json() == {"status": "success"}


def counters(db, event) -> tuple[int, int]:
    return tuple(
        db.execute(select(Event.reserved_quantity, Event.sold_quantity).where(Event.id == event.id)).one()
    )


def reach(shop, db, event, provider, local):
    payment_id = start(shop, event)
    for step in SETUP[local]:
        if step == "EXPIRE":
            expire_now(db, payment_id)
            expire_payment(db, payment_id)
            db.commit()
        else:
            notify(shop, provider, payment_id, step)
    assert reload(db, payment_id).status == local
    return payment_id


def test_the_matrix_covers_every_pair():
    assert {frozenset(row) for row in MATRIX.values()} == {
        frozenset((*IN_PROGRESS, *FAILED, *DISPUTES, "approved", "partial", "refunded", "something_new"))
    }


@pytest.mark.parametrize(("local", "event", "state", "reason"), CASES)
def test_transition(shop, db_session, on_sale_event, fake_provider, local, event, state, reason):
    payment_id = reach(shop, db_session, on_sale_event, fake_provider, local)

    for _ in range(2):  # a repeated notification changes nothing else
        notify(shop, fake_provider, payment_id, event)

    payment = reload(db_session, payment_id)
    assert payment.status == state
    assert (payment.review_reason if payment.review_required else None) == reason

    tickets = tickets_of(db_session, payment_id)
    sold_once = payment.reservation_status == "converted"
    assert len(tickets) == (2 if sold_once else 0)
    expected_ticket = "cancelled" if state == "refunded" else "active"
    assert {t.status for t in tickets} <= {expected_ticket}
    held = 2 if payment.reservation_status == "held" else 0
    sold = 2 if sold_once and state != "refunded" else 0
    assert counters(db_session, on_sale_event) == (held, sold)


@pytest.mark.parametrize("dispute", DISPUTES)
def test_a_dispute_that_ends_in_a_refund_applies_the_effects_once(
    shop, db_session, on_sale_event, fake_provider, dispute
):
    payment_id = reach(shop, db_session, on_sale_event, fake_provider, dispute)
    for _ in range(3):
        notify(shop, fake_provider, payment_id, "refunded")
    applied = db_session.scalar(
        select(func.count())
        .select_from(PaymentEvent)
        .where(PaymentEvent.payment_id == payment_id, PaymentEvent.reason == "REFUND_EFFECTS_APPLIED")
    )
    assert applied == 1


@pytest.mark.parametrize("path", [("partial",), ("in_mediation",), ("charged_back",)])
def test_a_late_approval_refunded_after_a_dispute_never_touches_capacity(
    shop, db_session, on_sale_event, fake_provider, path
):
    payment_id = reach(shop, db_session, on_sale_event, fake_provider, "late_approved")
    for event in (*path, "refunded"):
        notify(shop, fake_provider, payment_id, event)
    assert reload(db_session, payment_id).status == "refunded"
    assert tickets_of(db_session, payment_id) == []
    assert counters(db_session, on_sale_event) == (0, 0)


def test_a_second_charge_on_a_late_approval_is_a_duplicate_and_never_issues(
    shop, db_session, on_sale_event, fake_provider
):
    payment_id = reach(shop, db_session, on_sale_event, fake_provider, "late_approved")
    fake_provider.set_payment("mp-2", "approved", payment_id, TOTAL)
    deliver(shop, "mp-2")
    payment = reload(db_session, payment_id)
    assert (payment.status, payment.merchant_payment_id) == ("late_approved", "mp-1")
    assert {"code": "DUPLICATE_CHARGE"} in payment.review_flags
    login(shop)
    refused = shop.post(
        f"/v1/admin/payments/{payment_id}/review", json={"action": "issue_tickets", "reason": "Try"}
    )
    assert (refused.status_code, refused.json()["code"]) == (409, "PAYMENT_STATE_CONFLICT")
    assert tickets_of(db_session, payment_id) == []


def test_an_approval_that_arrives_after_the_deadline_is_late_even_without_the_cleanup(
    shop, db_session, on_sale_event, fake_provider
):
    payment_id = start(shop, on_sale_event)
    payment = reload(db_session, payment_id)
    payment.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db_session.commit()
    notify(shop, fake_provider, payment_id, "approved")
    assert reload(db_session, payment_id).status == "late_approved"
    assert counters(db_session, on_sale_event) == (0, 0)
