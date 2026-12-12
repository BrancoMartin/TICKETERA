"""Refund engine: the worker asks Mercado Pago for each queued refund (A5, A8; T2).

The fake provider stands in for ``POST /v1/payments/{id}/refunds``; no test reaches the
network. Every value here is TEST DATA.
"""

from __future__ import annotations

from contextlib import nullcontext
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from refund_helpers import (
    OWNER,
    TOTAL,
    cancel,
    history,
    make_due,
    outbox,
    paid,
    partially_refunded,
    payment,
    refund_of,
    sold,
    ticket_statuses,
    worker_for,
)
from test_payment_flow import deliver
from test_reconciliation import login

from src.jobs.worker import Worker
from src.services.mercadopago import ProviderError, ProviderHTTPError
from src.services.outbox import TEMPLATE_REVIEW_ALERT
from src.services.refunds import MAX_ATTEMPTS


@pytest.fixture
def settings(shop, shop_settings):
    shop_settings.ALERT_EMAIL = OWNER
    shop_settings.RATE_LIMIT_PURCHASE_EMAIL = 1000
    return shop_settings


@pytest.fixture
def worker(db_session, settings, fake_provider) -> Worker:
    return worker_for(db_session, settings, fake_provider)


def cancelled_purchase(shop, event, provider, charge="mp-1"):
    payment_id = paid(shop, event, provider, charge)
    login(shop)
    assert cancel(shop, event).status_code == 200
    return payment_id


def http_error(status: int, *codes: str) -> ProviderHTTPError:
    return ProviderHTTPError(f"provider answered HTTP {status}", status_code=status, codes=codes)


def test_the_worker_refunds_a_cancelled_purchase_and_applies_the_effects_once(
    shop, db_session, on_sale_event, fake_provider, worker
):
    payment_id = cancelled_purchase(shop, on_sale_event, fake_provider)
    refund = refund_of(db_session, payment_id)

    worker.run_round()

    # Full refund: no amount, the refund id is the idempotency key (A8).
    assert fake_provider.refunds == [("mp-1", None, str(refund.id))]
    refund = refund_of(db_session, payment_id)
    assert (refund.status, refund.attempts, refund.provider_refund_id) == ("completed", 1, "refund-1")
    assert refund.completed_at is not None and refund.locked_until is None
    row = payment(db_session, payment_id)
    assert (row.status, row.refunded_amount) == ("refunded", Decimal(TOTAL))
    # A refund the system asked for is expected: no review, no owner alert.
    assert row.review_required is False
    assert outbox(db_session, TEMPLATE_REVIEW_ALERT) == []
    assert ticket_statuses(db_session, payment_id) == ["cancelled", "cancelled"]
    assert sold(db_session, on_sale_event) == (0, 0)
    assert history(db_session, payment_id, "REFUND_EFFECTS_APPLIED") == 1
    assert history(db_session, payment_id, "REFUND_DETECTED") == 1

    worker.run_round()
    deliver(shop, "mp-1")  # the provider may also notify the refund

    assert len(fake_provider.refunds) == 1
    assert history(db_session, payment_id, "REFUND_EFFECTS_APPLIED") == 1
    assert sold(db_session, on_sale_event) == (0, 0)
    assert refund_of(db_session, payment_id).status == "completed"


def test_a_partially_refunded_purchase_is_refunded_by_what_is_left(
    shop, db_session, on_sale_event, fake_provider, worker
):
    payment_id = partially_refunded(shop, on_sale_event, fake_provider, "mp-1", refunded="500.00")
    login(shop)
    assert cancel(shop, on_sale_event).status_code == 200

    worker.run_round()

    ((charge, amount, _),) = fake_provider.refunds
    assert (charge, amount) == ("mp-1", Decimal("1500.00"))
    assert refund_of(db_session, payment_id).status == "completed"
    row = payment(db_session, payment_id)
    assert (row.status, row.refunded_amount) == ("refunded", Decimal(TOTAL))
    assert ticket_statuses(db_session, payment_id) == ["cancelled", "cancelled"]


def test_a_submitted_refund_is_completed_by_polling(shop, db_session, on_sale_event, fake_provider, worker):
    payment_id = cancelled_purchase(shop, on_sale_event, fake_provider)
    fake_provider.refund_settles = False

    worker.run_round()

    refund = refund_of(db_session, payment_id)
    assert (refund.status, refund.submitted_at is not None) == ("submitted", True)
    assert refund.next_attempt_at > datetime.now(UTC)
    assert payment(db_session, payment_id).status == "approved"
    assert ticket_statuses(db_session, payment_id) == ["active", "active"]

    worker.run_round()  # not due yet: nothing is asked
    fake_provider.set_payment("mp-1", "refunded", payment_id, TOTAL, refunded=TOTAL)
    make_due(db_session, refund.id)
    worker.run_round()

    assert len(fake_provider.refunds) == 1
    assert refund_of(db_session, payment_id).status == "completed"
    assert payment(db_session, payment_id).status == "refunded"
    assert ticket_statuses(db_session, payment_id) == ["cancelled", "cancelled"]
    assert sold(db_session, on_sale_event) == (0, 0)
    assert history(db_session, payment_id, "REFUND_EFFECTS_APPLIED") == 1


@pytest.mark.parametrize("code", ["2063", "4293", "2024", "15016", "3024"])
def test_a_permanent_provider_error_fails_at_once_opens_a_review_and_alerts(
    shop, db_session, on_sale_event, fake_provider, worker, code
):
    payment_id = cancelled_purchase(shop, on_sale_event, fake_provider)
    fake_provider.refund_failures = [http_error(400, code)]

    worker.run_round()
    worker.run_round()

    assert len(fake_provider.refunds) == 1
    refund = refund_of(db_session, payment_id)
    assert (refund.status, refund.last_error_code, refund.attempts) == ("failed", code, 1)
    row = payment(db_session, payment_id)
    assert (row.status, row.review_required, row.review_reason) == ("approved", True, "REFUND_FAILED")
    assert {"code": "REFUND_FAILED", "error": code} in row.review_flags
    assert ticket_statuses(db_session, payment_id) == ["active", "active"]
    (alert,) = outbox(db_session, TEMPLATE_REVIEW_ALERT)
    assert (alert.recipient, alert.payload["reason"]) == (OWNER, "REFUND_FAILED")


def test_an_already_refunded_answer_waits_for_the_provider_state(
    shop, db_session, on_sale_event, fake_provider, worker
):
    payment_id = cancelled_purchase(shop, on_sale_event, fake_provider)
    fake_provider.refund_failures = [http_error(400, "4296")]

    worker.run_round()

    refund = refund_of(db_session, payment_id)
    assert (refund.status, refund.last_error_code) == ("submitted", "4296")
    fake_provider.set_payment("mp-1", "refunded", payment_id, TOTAL, refunded=TOTAL)
    make_due(db_session, refund.id)
    worker.run_round()
    assert refund_of(db_session, payment_id).status == "completed"
    assert payment(db_session, payment_id).review_required is False


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (ProviderError("provider unreachable"), "PROVIDER_UNREACHABLE"),
        (http_error(500), "HTTP_500"),
        (http_error(400, "9999"), "9999"),  # a rejection, for example without balance
    ],
)
def test_transient_errors_retry_with_backoff_and_fail_after_the_last_attempt(
    shop, db_session, on_sale_event, fake_provider, worker, error, code
):
    payment_id = cancelled_purchase(shop, on_sale_event, fake_provider)
    fake_provider.refund_failures = [error] * MAX_ATTEMPTS

    worker.run_round()

    refund = refund_of(db_session, payment_id)
    assert (refund.status, refund.attempts, refund.last_error_code) == ("pending", 1, code)
    assert refund.next_attempt_at > datetime.now(UTC)
    worker.run_round()  # backoff: not retried before its time
    assert len(fake_provider.refunds) == 1

    for attempt in range(2, MAX_ATTEMPTS + 1):
        make_due(db_session, refund.id)
        worker.run_round()
        assert refund_of(db_session, payment_id).attempts == attempt

    refund = refund_of(db_session, payment_id)
    assert (refund.status, refund.last_error_code) == ("failed", code)
    keys = {key for _, _, key in fake_provider.refunds}
    assert (len(fake_provider.refunds), keys) == (MAX_ATTEMPTS, {str(refund.id)})
    row = payment(db_session, payment_id)
    assert (row.status, row.review_reason) == ("approved", "REFUND_FAILED")
    assert [alert.payload["reason"] for alert in outbox(db_session, TEMPLATE_REVIEW_ALERT)] == ["REFUND_FAILED"]
    make_due(db_session, refund.id)
    worker.run_round()
    assert len(fake_provider.refunds) == MAX_ATTEMPTS


def test_a_rejected_refund_answer_is_retried(shop, db_session, on_sale_event, fake_provider, worker):
    payment_id = cancelled_purchase(shop, on_sale_event, fake_provider)
    fake_provider.refund_status = "rejected"

    worker.run_round()

    refund = refund_of(db_session, payment_id)
    assert (refund.status, refund.last_error_code, refund.attempts) == ("pending", "REFUND_REJECTED", 1)
    fake_provider.refund_status = "approved"
    make_due(db_session, refund.id)
    worker.run_round()
    assert refund_of(db_session, payment_id).status == "completed"


def test_a_purchase_that_entered_a_dispute_is_not_sent_to_the_provider(
    shop, db_session, on_sale_event, fake_provider, worker
):
    payment_id = cancelled_purchase(shop, on_sale_event, fake_provider)
    fake_provider.set_payment("mp-1", "in_mediation", payment_id, TOTAL)
    deliver(shop, "mp-1")

    worker.run_round()

    assert fake_provider.refunds == []
    refund = refund_of(db_session, payment_id)
    assert (refund.status, refund.last_error_code) == ("failed", "PAYMENT_NOT_REFUNDABLE")
    assert payment(db_session, payment_id).review_reason == "REFUND_FAILED"


def test_without_provider_credentials_refunds_wait(shop, db_session, on_sale_event, fake_provider, settings):
    payment_id = cancelled_purchase(shop, on_sale_event, fake_provider)
    assert settings.MERCADO_PAGO_ACCESS_TOKEN is None

    Worker(lambda: nullcontext(db_session), settings).run_round()

    assert refund_of(db_session, payment_id).status == "pending"
    assert fake_provider.refunds == []
    assert history(db_session, payment_id, "REFUND_REQUESTED") == 1
