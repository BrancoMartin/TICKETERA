"""Idempotent reservation cleanup command (T022, data-model.md §4.4).

Usage (from ``backend/``, with ``APP_ENV`` and ``DATABASE_URL`` configured)::

    python -m src.jobs.expire_reservations

Prints ``expired=<n> incidents=<m>``. Exit code 1 when a counter incident was found
(the affected payments stay ``held`` and must be investigated). Safe to run
concurrently and repeatedly; its schedule is an operational decision
(operations.md §6).
"""

from __future__ import annotations

import sys

from ..services.expiry import expire_due_reservations


def main() -> int:
    result = expire_due_reservations()
    print(f"expired={result.expired} incidents={result.incidents}")
    return 1 if result.incidents else 0


if __name__ == "__main__":
    sys.exit(main())
