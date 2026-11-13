"""Generate ``ADMIN_CREDENTIAL_HASH`` (Argon2id) for the administrative credential.

Usage (from ``backend/``)::

    python -m src.cli.hash_admin_password

The password is read with a hidden prompt (asked twice) or, when stdin is not a
terminal, from the first line of stdin. It is never accepted as a command-line
argument (it would end up in shell history and process listings). Only the hash is
printed to stdout; operations.md §2.4 requires at least 16 characters.

Docker Compose interpolates ``$``: escape each ``$`` of the hash as ``$$`` there.
"""

from __future__ import annotations

import getpass
import sys

from ..services.admin_auth import hash_password

MIN_PASSWORD_LENGTH = 16


def _read_password() -> str:
    if sys.stdin is not None and sys.stdin.isatty():
        first = getpass.getpass("Admin password: ")
        second = getpass.getpass("Repeat password: ")
        if first != second:
            raise ValueError("The passwords do not match")
        return first
    line = sys.stdin.readline() if sys.stdin is not None else ""
    return line.rstrip("\r\n")


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args:
        print(
            "This command takes no arguments; the password is read from a prompt or stdin.",
            file=sys.stderr,
        )
        return 2
    try:
        password = _read_password()
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if len(password) < MIN_PASSWORD_LENGTH:
        print(f"The password must have at least {MIN_PASSWORD_LENGTH} characters.", file=sys.stderr)
        return 1
    print(hash_password(password))
    return 0


if __name__ == "__main__":
    sys.exit(main())
