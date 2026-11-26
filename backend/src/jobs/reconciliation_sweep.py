"""Idempotent reconciliation sweep command (T049, FR-119).

Usage (from ``backend/``, with ``APP_ENV``, ``DATABASE_URL`` and the Mercado Pago
access token configured)::

    python -m src.jobs.reconciliation_sweep

Reprocesses notifications left in ``error`` and reconciles ``pending``,
``in_process`` and ``expired`` purchases created inside
``RECONCILIATION_WINDOW_HOURS``. Prints one line of counts. Exit code 1 when a
notification could not be reprocessed, the provider failed or a capacity counter
incident was found. Safe to run repeatedly and concurrently; its schedule is an
operational decision (operations.md §6).
"""

from __future__ import annotations

import sys

from ..services.reconciliation import sweep


def main() -> int:
    result = sweep()
    print(
        f"webhooks_reprocessed={result.webhooks_reprocessed} webhooks_failed={result.webhooks_failed} "
        f"payments_reconciled={result.payments_reconciled} payments_changed={result.payments_changed} "
        f"provider_errors={result.provider_errors} incidents={result.incidents}"
    )
    return 1 if (result.webhooks_failed or result.provider_errors or result.incidents) else 0


if __name__ == "__main__":
    sys.exit(main())
