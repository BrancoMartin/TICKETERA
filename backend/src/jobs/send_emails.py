"""Email outbox sender (T038, FR-120).

Usage (from ``backend/``)::

    python -m src.jobs.send_emails

Sends one batch and prints ``sent=<n> failed=<m> failed_permanent=<k>``. Safe to run
concurrently: each message is taken with a lease (``FOR UPDATE SKIP LOCKED``).
Without ``SMTP_HOST`` in the ``local`` profile, messages are written as ``.eml``
files under ``<tmp>/festival-mails``.
"""

from __future__ import annotations

import sys

from ..config import get_settings
from ..database import get_sessionmaker
from ..services.outbox import send_pending


def main() -> int:
    result = send_pending(get_sessionmaker(), get_settings())
    print(f"sent={result.sent} failed={result.failed} failed_permanent={result.failed_permanent}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
