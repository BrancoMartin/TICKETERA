"""Administrative reconciliation (T041) and reconciliation sweep (T049).

Covers contracts.md §3.3, data-model.md §4.3 and §4.7, FR-101, FR-119 and B-08
(an expired purchase is never approved normally). Every value is TEST DATA; the
payment provider is the in-memory fake of ``conftest.py`` (no network).
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

from conftest import ADMIN_TEST_PASSWORD, ADMIN_TEST_USER, TEST_DATABASE_URL
from sqlalchemy import select
from sqlalchemy.orm import Session
from test_payment_flow import deliver, reload, start, tickets_of

from src.models import Event, Payment, PaymentEvent, Ticket, WebhookEvent
from src.services.reconciliation import sweep

BACKEND_DIR = Path(__file__).resolve().parents[1]
REASON = "Webhook no recibido; verificación solicitada"


def login(shop) -> None:
    response = shop.post(
        "/v1/admin/session", json={"username": ADMIN_TEST_USER, "password": ADMIN_TEST_PASSWORD}
    )
    assert response.status_code == 200, response.text


def reconcile(shop, payment_id, reason=REASON):
    body = {} if reason is None else {"reason": reason}
    return shop.post(f"/v1/admin/payments/{payment_id}/reconcile", json=body)


def counters(db: Session, event_id) -> tuple[int, int]:
    db.expire_all()
    event = db.get(Event, event_id)
    return event.reserved_quantity, event.sold_quantity


def history(db: Session, payment_id, source: str):
    return db.execute(
        select(PaymentEvent.actor_label, PaymentEvent.reason)
        .where(PaymentEvent.payment_id == payment_id, PaymentEvent.source == source)
        .order_by(PaymentEvent.created_at)
    ).all()


def expire_now(db: Session, payment_id) -> None:
    payment = db.get(Payment, payment_id)
    payment.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db.commit()


# --- T041: administrative reconciliation -------------------------------------------------


def test_reconcile_recovers_a_lost_webhook(shop, db_session, on_sale_event, fake_provider):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    login(shop)

    response = reconcile(shop, payment_id)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["payment_id"] == str(payment_id)
    assert body["status"] == "approved"
    assert body["provider_status"] == "approved"
    assert body["review_required"] is False
    assert body["review_reason"] is None
    assert body["tickets_issued"] == 2
    assert body["changed"] is True
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T[\d:.]+Z", body["reconciled_at"])
    assert len(tickets_of(db_session, payment_id)) == 2
    assert counters(db_session, on_sale_event.id) == (0, 2)
    assert reload(db_session, payment_id).last_reconciled_at is not None
    assert (ADMIN_TEST_USER, REASON) in history(db_session, payment_id, "reconciliation")


def test_reconcile_twice_never_duplicates(shop, db_session, on_sale_event, fake_provider):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    login(shop)

    first = reconcile(shop, payment_id).json()
    second = reconcile(shop, payment_id).json()

    assert (first["changed"], first["tickets_issued"]) == (True, 2)
    assert (second["changed"], second["tickets_issued"]) == (False, 0)
    assert second["status"] == "approved"
    assert len(tickets_of(db_session, payment_id)) == 2
    assert counters(db_session, on_sale_event.id) == (0, 2)


def test_reconcile_after_webhook_already_processed_is_a_no_op(shop, db_session, on_sale_event, fake_provider):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    assert deliver(shop, "mp-1").json() == {"status": "success"}
    login(shop)

    body = reconcile(shop, payment_id).json()

    assert (body["status"], body["changed"], body["tickets_issued"]) == ("approved", False, 0)
    assert len(tickets_of(db_session, payment_id)) == 2
    assert counters(db_session, on_sale_event.id) == (0, 2)


def test_reconcile_with_amount_mismatch_never_approves(shop, db_session, on_sale_event, fake_provider):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "1.00")
    login(shop)

    body = reconcile(shop, payment_id).json()

    assert body["status"] == "pending"
    assert (body["review_required"], body["review_reason"]) == (True, "AMOUNT_MISMATCH")
    assert body["tickets_issued"] == 0
    assert tickets_of(db_session, payment_id) == []
    assert counters(db_session, on_sale_event.id) == (2, 0)


def test_reconcile_of_expired_purchase_is_late_approved_without_tickets(
    shop, db_session, on_sale_event, fake_provider
):
    """B-08: an expired purchase never issues tickets nor takes capacity again."""
    payment_id = start(shop, on_sale_event)
    expire_now(db_session, payment_id)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    login(shop)

    first = reconcile(shop, payment_id).json()
    second = reconcile(shop, payment_id).json()

    assert first["status"] == "late_approved"
    assert (first["review_required"], first["review_reason"]) == (True, "LATE_APPROVAL")
    assert (first["changed"], first["tickets_issued"]) == (True, 0)
    assert (second["status"], second["changed"], second["tickets_issued"]) == ("late_approved", False, 0)
    assert tickets_of(db_session, payment_id) == []
    assert counters(db_session, on_sale_event.id) == (0, 0)
    assert reload(db_session, payment_id).reservation_status == "released"


def test_reconcile_without_provider_payment_records_the_attempt(
    shop, db_session, on_sale_event, fake_provider
):
    payment_id = start(shop, on_sale_event)
    login(shop)

    response = reconcile(shop, payment_id)

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["status"], body["provider_status"], body["changed"]) == ("pending", None, False)
    assert history(db_session, payment_id, "reconciliation") == [(ADMIN_TEST_USER, REASON)]
    assert counters(db_session, on_sale_event.id) == (2, 0)


def test_reconcile_uses_the_known_provider_payment_when_search_misses_it(
    shop, db_session, on_sale_event, fake_provider
):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    assert deliver(shop, "mp-1").json() == {"status": "success"}
    fake_provider.set_payment("mp-1", "refunded", payment_id, "2000.00", refunded="2000.00")
    fake_provider.search_payments = lambda external_reference: []
    login(shop)

    body = reconcile(shop, payment_id).json()

    assert (body["status"], body["changed"]) == ("refunded", True)


def test_reconcile_provider_outage_answers_502_without_changes(
    shop, db_session, on_sale_event, fake_provider
):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    fake_provider.fail_lookup = True
    login(shop)

    response = reconcile(shop, payment_id)

    assert response.status_code == 502
    assert response.json()["code"] == "PAYMENT_PROVIDER_ERROR"
    assert reload(db_session, payment_id).status == "pending"
    assert history(db_session, payment_id, "reconciliation") == []
    assert tickets_of(db_session, payment_id) == []


def test_reconcile_requires_an_admin_session(shop, on_sale_event):
    payment_id = start(shop, on_sale_event)

    response = reconcile(shop, payment_id)

    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"


def test_reconcile_requires_a_reason(shop, db_session, on_sale_event):
    payment_id = start(shop, on_sale_event)
    login(shop)

    missing = reconcile(shop, payment_id, reason=None)
    blank = reconcile(shop, payment_id, reason="   ")

    assert (missing.status_code, missing.json()["code"]) == (400, "MISSING_REASON")
    assert (blank.status_code, blank.json()["code"]) == (400, "INVALID_REASON")
    assert history(db_session, payment_id, "reconciliation") == []


def test_reconcile_unknown_payment_is_404(shop):
    login(shop)

    response = reconcile(shop, uuid.uuid4())

    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"


# --- T049: reconciliation sweep ----------------------------------------------------------


@contextmanager
def _same_session(db: Session):
    yield db


def run_sweep(db_session, fake_provider, shop_settings, **kwargs):
    return sweep(
        lambda: _same_session(db_session), provider=fake_provider, settings=shop_settings, **kwargs
    )


def test_sweep_recovers_pending_and_expired_purchases(
    shop, db_session, on_sale_event, fake_provider, shop_settings
):
    lost = start(shop, on_sale_event)
    late = start(shop, on_sale_event)
    untouched = start(shop, on_sale_event, quantity=1)
    expire_now(db_session, late)
    fake_provider.set_payment("mp-1", "approved", lost, "2000.00")
    fake_provider.set_payment("mp-2", "approved", late, "2000.00")

    result = run_sweep(db_session, fake_provider, shop_settings)

    assert result.payments_reconciled == 3
    assert result.payments_changed == 2
    assert (result.provider_errors, result.incidents) == (0, 0)
    assert reload(db_session, lost).status == "approved"
    assert len(tickets_of(db_session, lost)) == 2
    assert reload(db_session, late).status == "late_approved"
    assert tickets_of(db_session, late) == []
    assert reload(db_session, untouched).status == "pending"
    assert counters(db_session, on_sale_event.id) == (1, 2)
    assert history(db_session, lost, "reconciliation_sweep")
    assert reload(db_session, lost).last_reconciled_at is not None


def test_sweep_twice_gives_the_same_result(shop, db_session, on_sale_event, fake_provider, shop_settings):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")

    first = run_sweep(db_session, fake_provider, shop_settings)
    second = run_sweep(db_session, fake_provider, shop_settings)

    assert first.payments_changed == 1
    assert second.payments_changed == 0
    assert reload(db_session, payment_id).status == "approved"
    assert len(tickets_of(db_session, payment_id)) == 2
    assert counters(db_session, on_sale_event.id) == (0, 2)


def test_sweep_reprocesses_notifications_in_error(
    shop, db_session, on_sale_event, fake_provider, shop_settings
):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    fake_provider.fail_lookup = True
    event_id = str(uuid.uuid4())
    assert deliver(shop, "mp-1", event_id=event_id).status_code == 500
    fake_provider.fail_lookup = False

    result = run_sweep(db_session, fake_provider, shop_settings)

    assert (result.webhooks_reprocessed, result.webhooks_failed) == (1, 0)
    db_session.expire_all()
    row = db_session.scalars(select(WebhookEvent).where(WebhookEvent.provider_event_id == event_id)).one()
    assert row.result == "processed"
    assert reload(db_session, payment_id).status == "approved"
    assert len(tickets_of(db_session, payment_id)) == 2


def test_sweep_ignores_purchases_outside_the_window(
    shop, db_session, on_sale_event, fake_provider, shop_settings
):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")

    result = run_sweep(
        db_session, fake_provider, shop_settings, now=datetime.now(UTC) + timedelta(hours=25)
    )

    assert result.payments_reconciled == 0
    assert reload(db_session, payment_id).status == "pending"


def test_sweep_skips_resolved_purchases(shop, db_session, on_sale_event, fake_provider, shop_settings):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    assert deliver(shop, "mp-1").json() == {"status": "success"}

    result = run_sweep(db_session, fake_provider, shop_settings)

    assert result.payments_reconciled == 0
    assert history(db_session, payment_id, "reconciliation_sweep") == []


def test_sweep_continues_after_a_provider_outage(
    shop, db_session, on_sale_event, fake_provider, shop_settings
):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    fake_provider.fail_lookup = True

    result = run_sweep(db_session, fake_provider, shop_settings)

    assert result.provider_errors == 1
    assert result.payments_changed == 0
    assert reload(db_session, payment_id).status == "pending"
    assert db_session.scalar(select(Ticket.id).where(Ticket.payment_id == payment_id)) is None


def test_sweep_cli_runs_and_reports_counts(migrated_engine, tmp_path):
    from src.config import Settings

    env = {key: value for key, value in os.environ.items() if key not in Settings.model_fields}
    env.update(
        {
            "APP_ENV": "test",
            "DATABASE_URL": TEST_DATABASE_URL,
            "PYTHONPATH": str(BACKEND_DIR),
            # TEST DATA: a sandbox-looking token; the empty test database needs no lookup.
            "MERCADO_PAGO_ACCESS_TOKEN": "TEST-0000-synthetic",
        }
    )

    result = subprocess.run(
        [sys.executable, "-m", "src.jobs.reconciliation_sweep"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert re.fullmatch(
        r"webhooks_reprocessed=\d+ webhooks_failed=\d+ payments_reconciled=\d+ "
        r"payments_changed=\d+ provider_errors=\d+ incidents=\d+\n",
        result.stdout,
    )
