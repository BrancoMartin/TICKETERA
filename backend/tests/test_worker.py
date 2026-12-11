"""Periodic worker: cleanup, emails and reconciliation (FR-119, FR-120, operations.md §6).

Every value here is TEST DATA.
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from conftest import TEST_DATABASE_URL
from test_payment_flow import RecordingSender, reload, start, tickets_of
from test_reconciliation import expire_now

from src.jobs.worker import Worker
from src.models import Event, Payment
from src.services.capacity import count_capacity_mismatches
from src.services.reconciliation import reconcile_expiring, sweep

BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture
def worker(shop, db_session, shop_settings, fake_provider):
    clock = [0.0]
    sender = RecordingSender()
    worker = Worker(
        lambda: nullcontext(db_session), shop_settings, provider=fake_provider, sender=sender, clock=lambda: clock[0]
    )
    worker.test_clock, worker.test_sender = clock, sender
    return worker


def test_one_round_expires_reservations_and_sends_emails(
    worker, shop, db_session, on_sale_event, fake_provider
):
    paid, abandoned = start(shop, on_sale_event), start(shop, on_sale_event)
    expire_now(db_session, abandoned)
    fake_provider.set_payment("mp-1", "approved", paid, "2000.00")
    worker.run_round()
    assert reload(db_session, paid).status == "approved"  # its notification never arrived
    assert reload(db_session, abandoned).status == "expired"
    assert len(tickets_of(db_session, paid)) == 2
    assert [message["To"] for message in worker.test_sender.messages] == ["ana@example.com"]


def test_the_reconciliation_runs_less_often_than_the_rest(worker, shop, on_sale_event, fake_provider):
    start(shop, on_sale_event)
    searches = []
    original = fake_provider.search_payments
    fake_provider.search_payments = lambda reference: searches.append(reference) or original(reference)
    for seconds in (0, 20, 300, 599):
        worker.test_clock[0] = float(seconds)
        worker.run_round()
    assert len(searches) == 1
    worker.test_clock[0] = 600.0
    worker.run_round()
    assert len(searches) == 2


def test_a_failing_step_does_not_stop_the_others(
    worker, shop, db_session, on_sale_event, fake_provider, monkeypatch, caplog
):
    from src.jobs import worker as module

    abandoned = start(shop, on_sale_event)
    expire_now(db_session, abandoned)

    def explode(*args, **kwargs):
        raise RuntimeError("ana@example.com")

    monkeypatch.setattr(module, "send_pending", explode)
    monkeypatch.setattr(module, "reconcile_expiring", explode)
    worker.run_round()
    assert reload(db_session, abandoned).status == "expired"
    assert "RuntimeError at " in caplog.text and "ana@example.com" not in caplog.text


def test_the_loop_stops_when_asked(worker, monkeypatch):
    stop = threading.Event()
    rounds = []
    monkeypatch.setattr(worker, "run_round", lambda: rounds.append(1) or (len(rounds) == 3 and stop.set()))
    worker.run_forever(stop, interval=0.001)
    assert len(rounds) == 3


def test_without_provider_credentials_the_rest_still_runs(shop, db_session, on_sale_event, shop_settings):
    abandoned = start(shop, on_sale_event)
    expire_now(db_session, abandoned)
    assert shop_settings.MERCADO_PAGO_ACCESS_TOKEN is None
    Worker(lambda: nullcontext(db_session), shop_settings, sender=RecordingSender()).run_round()
    assert reload(db_session, abandoned).status == "expired"


# --- Last check before releasing a reservation ----------------------------------------------------------


def due_in(db, payment_id, seconds: float) -> None:
    db.get(Payment, payment_id).expires_at = datetime.now(UTC) + timedelta(seconds=seconds)
    db.commit()


def test_a_purchase_paid_in_time_is_approved_before_its_reservation_ends(
    shop, db_session, on_sale_event, fake_provider, shop_settings
):
    """A lost notification must not turn a punctual payment into a late one."""
    paid, waiting = start(shop, on_sale_event), start(shop, on_sale_event)
    due_in(db_session, paid, 30)
    due_in(db_session, waiting, 600)
    fake_provider.set_payment("mp-1", "approved", paid, "2000.00")
    fake_provider.set_payment("mp-2", "approved", waiting, "2000.00")
    result = reconcile_expiring(lambda: nullcontext(db_session), provider=fake_provider, settings=shop_settings)
    assert (result.reconciled, result.changed) == (1, 1)
    assert reload(db_session, paid).status == "approved"
    assert reload(db_session, waiting).status == "pending"


def test_the_last_check_asks_the_provider_once(shop, db_session, on_sale_event, fake_provider, shop_settings):
    payment_id = start(shop, on_sale_event)
    due_in(db_session, payment_id, 30)

    def run():
        return reconcile_expiring(
            lambda: nullcontext(db_session), provider=fake_provider, settings=shop_settings
        ).reconciled

    assert [run(), run()] == [1, 0]


def test_the_last_check_survives_a_provider_outage(
    shop, db_session, on_sale_event, fake_provider, shop_settings
):
    payment_id = start(shop, on_sale_event)
    due_in(db_session, payment_id, 30)
    fake_provider.fail_lookup = True
    result = reconcile_expiring(lambda: nullcontext(db_session), provider=fake_provider, settings=shop_settings)
    assert (result.reconciled, result.provider_errors) == (0, 1)
    assert reload(db_session, payment_id).status == "pending"


# --- Sweep order and capacity check -----------------------------------------------------------------------


def test_the_sweep_takes_first_what_it_has_not_checked(
    shop, db_session, on_sale_event, fake_provider, shop_settings
):
    """With more purchases than the batch, the newest ones must not wait forever."""
    ids = [start(shop, on_sale_event, quantity=1) for _ in range(3)]

    def run():
        sweep(lambda: nullcontext(db_session), provider=fake_provider, settings=shop_settings, limit=1)

    for _ in range(3):
        run()
    assert all(reload(db_session, payment_id).last_reconciled_at for payment_id in ids)


def test_a_capacity_mismatch_is_reported(db_session, on_sale_event, caplog):
    def check() -> int:
        return count_capacity_mismatches(lambda: nullcontext(db_session))

    assert check() == 0
    db_session.get(Event, on_sale_event.id).sold_quantity = 1
    db_session.commit()
    assert check() == 1
    assert "Capacity reconciliation mismatch" in caplog.text and str(on_sale_event.id) in caplog.text


def test_worker_command_runs_one_round(migrated_engine, tmp_path):
    from src.config import Settings

    env = {key: value for key, value in os.environ.items() if key not in Settings.model_fields}
    env.update({"APP_ENV": "test", "DATABASE_URL": TEST_DATABASE_URL, "PYTHONPATH": str(BACKEND_DIR)})
    result = subprocess.run(
        [sys.executable, "-m", "src.jobs.worker", "--once"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stderr

