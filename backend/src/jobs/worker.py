"""Periodic worker of the production stack (FR-119, FR-120; operations.md §6).

Usage (from ``backend/``, with the same environment as the API)::

    python -m src.jobs.worker          # until it receives SIGTERM or Ctrl+C
    python -m src.jobs.worker --once   # one round, for a system scheduler

Every round, in this order: ask Mercado Pago about the reservations that are about to
end, release the ones that ended, ask Mercado Pago for the queued refunds and send the
pending emails. Every ``RECONCILIATION_INTERVAL_SECONDS`` it also runs the reconciliation
sweep, checks the capacity counters and queues the refunds a cancelled event still owes. A failure in one step is logged and never stops the others. Several
workers can run at once: every step is idempotent and takes its own locks.
"""

from __future__ import annotations

import logging
import signal
import sys
import threading
import time
from collections.abc import Callable
from contextlib import AbstractContextManager

from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..database import get_sessionmaker
from ..observability import configure_logging, describe_exception
from ..services.capacity import count_capacity_mismatches
from ..services.expiry import expire_due_reservations
from ..services.mercadopago import PaymentProvider, provider_from_settings
from ..services.outbox import EmailSender, send_pending
from ..services.reconciliation import reconcile_expiring, sweep
from ..services.refunds import process_refunds, queue_missing_cancellation_refunds

logger = logging.getLogger(__name__)

# Shorter than the window of the last check (60 s), so no reservation escapes it.
ROUND_INTERVAL_SECONDS = 20.0
RECONCILIATION_INTERVAL_SECONDS = 600.0


class Worker:
    def __init__(
        self,
        session_factory: Callable[[], AbstractContextManager[Session]],
        settings: Settings,
        *,
        provider: PaymentProvider | None = None,
        sender: EmailSender | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._sessions = session_factory
        self._settings = settings
        self._provider = provider
        self._sender = sender
        self._clock = clock
        self._last_sweep: float | None = None

    def run_round(self) -> None:
        # Without credentials (local profile) only the steps that need the provider are skipped.
        with_provider = self._provider is not None or self._settings.MERCADO_PAGO_ACCESS_TOKEN is not None
        if with_provider:
            self._step(
                "last check",
                lambda: reconcile_expiring(
                    self._sessions, provider=self._get_provider(), settings=self._settings
                ),
            )
        self._step("expiry", lambda: expire_due_reservations(self._sessions))
        now = self._clock()
        if self._last_sweep is None or now - self._last_sweep >= RECONCILIATION_INTERVAL_SECONDS:
            self._last_sweep = now
            if with_provider:
                self._step(
                    "reconciliation",
                    lambda: sweep(self._sessions, provider=self._get_provider(), settings=self._settings),
                )
            self._step("capacity check", lambda: count_capacity_mismatches(self._sessions))
            self._step("cancellation refunds", lambda: queue_missing_cancellation_refunds(self._sessions))
        if with_provider:
            self._step(
                "refunds",
                lambda: process_refunds(self._sessions, self._settings, self._get_provider()),
            )
        # Last: it delivers the tickets that the previous steps may have issued.
        self._step("emails", lambda: send_pending(self._sessions, self._settings, self._sender))

    def run_forever(self, stop: threading.Event, interval: float = ROUND_INTERVAL_SECONDS) -> None:
        while not stop.is_set():
            self.run_round()
            stop.wait(interval)

    def _get_provider(self) -> PaymentProvider:
        if self._provider is None:
            self._provider = provider_from_settings(self._settings)
        return self._provider

    @staticmethod
    def _step(name: str, action: Callable[[], object]) -> None:
        try:
            action()
        except Exception as exc:  # noqa: BLE001 - the next round tries again
            logger.error("Worker step failed: step=%s %s", name, describe_exception(exc))


def main(argv: list[str]) -> int:
    configure_logging()
    worker = Worker(get_sessionmaker(), get_settings())
    if "--once" in argv:
        worker.run_round()
        return 0
    stop = threading.Event()
    for name in ("SIGTERM", "SIGINT"):
        signal.signal(getattr(signal, name), lambda *_: stop.set())
    logger.info("Worker started: interval=%ss", ROUND_INTERVAL_SECONDS)
    worker.run_forever(stop)
    logger.info("Worker stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
