"""Administrative authentication, D-11 option 1 (T023; contracts.md §1.5, §7.10;
data-model.md §3.9; operations.md §2.4).

* Single credential: ``ADMIN_USER`` + ``ADMIN_CREDENTIAL_HASH`` (Argon2id, or bcrypt
  with cost >= 12). No user or session tables.
* Username comparison is constant time and the password hash is always verified,
  even for an unknown username, so both failures look the same.
* Stateless session cookie ``admin_session``: ``base64url(claims).base64url(mac)``,
  HMAC-SHA256 with a key derived from ``ADMIN_CREDENTIAL_HASH`` through HKDF-SHA256
  (``info = "admin-session"``). Rotating the credential invalidates every session.
  Claims: ``sub`` (= ``ADMIN_USER``), ``sid`` (renewed on every login), ``iat``,
  ``exp`` (absolute, 12 h) and ``last`` (activity; 30 min inactivity limit).
* Nothing here logs passwords, hashes or cookie values.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from ..config import Settings

SESSION_COOKIE = "admin_session"
SESSION_ABSOLUTE_TTL = timedelta(hours=12)
SESSION_IDLE_TTL = timedelta(minutes=30)
HKDF_INFO = b"admin-session"
MAX_CLOCK_SKEW = timedelta(minutes=1)

_password_hasher = PasswordHasher()


class SessionInvalid(Exception):
    """The session cookie is missing, malformed, forged, expired or idle."""


# --- Passwords ---------------------------------------------------------------------


def hash_password(password: str) -> str:
    """Argon2id hash with the library's recommended parameters."""
    return _password_hasher.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify against an Argon2id or bcrypt hash; any malformed input is a mismatch."""
    try:
        if stored_hash.startswith("$argon2id$"):
            return _password_hasher.verify(stored_hash, password)
        if stored_hash.startswith("$2"):
            import bcrypt

            return bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("ascii"))
    except (VerifyMismatchError, VerificationError, InvalidHashError, ValueError, UnicodeError):
        return False
    return False


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    """Hash verified when no credential applies, to keep failures uniform in time."""
    return _password_hasher.hash(secrets.token_urlsafe(24))


def _configured(settings: Settings) -> tuple[str, str] | None:
    if not settings.ADMIN_USER or settings.ADMIN_CREDENTIAL_HASH is None:
        return None
    return settings.ADMIN_USER, settings.ADMIN_CREDENTIAL_HASH.get_secret_value()


def authenticate(settings: Settings, username: str, password: str) -> str | None:
    """Return the actor label when the credential matches, otherwise ``None``."""
    configured = _configured(settings)
    if configured is None:
        verify_password(password, _dummy_hash())
        return None
    admin_user, admin_hash = configured
    user_ok = hmac.compare_digest(username.encode("utf-8"), admin_user.encode("utf-8"))
    password_ok = verify_password(password, admin_hash)
    return admin_user if (user_ok and password_ok) else None


def is_scanner_credential(settings: Settings, authorization: str | None) -> bool:
    """True when the request presents the scanner credential (refused on admin routes)."""
    if not authorization or settings.SCANNER_SECRET is None:
        return False
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return False
    return hmac.compare_digest(
        token.strip().encode("utf-8"), settings.SCANNER_SECRET.get_secret_value().encode("utf-8")
    )


# --- Session cookie ------------------------------------------------------------------


def _hkdf_sha256(ikm: bytes, info: bytes, length: int = 32) -> bytes:
    """RFC 5869 HKDF with an all-zero salt."""
    prk = hmac.new(b"\x00" * hashlib.sha256().digest_size, ikm, hashlib.sha256).digest()
    okm, block, counter = b"", b"", 1
    while len(okm) < length:
        block = hmac.new(prk, block + info + bytes([counter]), hashlib.sha256).digest()
        okm += block
        counter += 1
    return okm[:length]


def _session_key(settings: Settings) -> bytes:
    configured = _configured(settings)
    if configured is None:
        raise SessionInvalid("administrative credential not configured")
    return _hkdf_sha256(configured[1].encode("utf-8"), HKDF_INFO)


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64decode(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def new_claims(settings: Settings, now: datetime) -> dict[str, Any]:
    issued = int(now.timestamp())
    return {
        "sub": settings.ADMIN_USER,
        "sid": secrets.token_urlsafe(16),
        "iat": issued,
        "exp": issued + int(SESSION_ABSOLUTE_TTL.total_seconds()),
        "last": issued,
    }


def sign_claims(settings: Settings, claims: dict[str, Any]) -> str:
    payload = _b64encode(json.dumps(claims, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    mac = hmac.new(_session_key(settings), payload.encode("ascii"), hashlib.sha256).digest()
    return f"{payload}.{_b64encode(mac)}"


def read_session(settings: Settings, token: str | None, now: datetime) -> dict[str, Any]:
    """Validate signature, subject, absolute expiry and inactivity; return the claims."""
    if not token:
        raise SessionInvalid("missing")
    key = _session_key(settings)
    payload, _, mac = token.partition(".")
    if not payload or not mac:
        raise SessionInvalid("malformed")
    try:
        expected = hmac.new(key, payload.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _b64decode(mac)):
            raise SessionInvalid("signature")
        claims = json.loads(_b64decode(payload))
    except (ValueError, UnicodeError) as exc:
        raise SessionInvalid("malformed") from exc
    if not isinstance(claims, dict):
        raise SessionInvalid("malformed")
    try:
        sub, iat, exp, last = claims["sub"], int(claims["iat"]), int(claims["exp"]), int(claims["last"])
    except (KeyError, TypeError, ValueError) as exc:
        raise SessionInvalid("malformed") from exc
    if not isinstance(sub, str) or not hmac.compare_digest(
        sub.encode("utf-8"), (settings.ADMIN_USER or "").encode("utf-8")
    ):
        raise SessionInvalid("subject")
    current = int(now.timestamp())
    skew = int(MAX_CLOCK_SKEW.total_seconds())
    if exp - iat > SESSION_ABSOLUTE_TTL.total_seconds() or iat > current + skew:
        raise SessionInvalid("claims")
    if current >= exp:
        raise SessionInvalid("expired")
    if current - last > SESSION_IDLE_TTL.total_seconds() or last > current + skew:
        raise SessionInvalid("idle")
    return claims


def touch(claims: dict[str, Any], now: datetime) -> dict[str, Any]:
    """Return the claims with ``last`` updated to ``now`` (cookie re-issue)."""
    return {**claims, "last": int(now.timestamp())}


def expires_at(claims: dict[str, Any]) -> datetime:
    return datetime.fromtimestamp(int(claims["exp"]), tz=UTC)


def cookie_max_age(claims: dict[str, Any], now: datetime) -> int:
    return max(0, int(claims["exp"]) - int(now.timestamp()))
