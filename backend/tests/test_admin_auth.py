"""Administrative authentication (T023, D-11, contracts.md §1.5, §7.10, operations.md §2.4)."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from conftest import ADMIN_TEST_PASSWORD, ADMIN_TEST_USER, SCANNER_TEST_SECRET
from sqlalchemy import select

from src.config import is_valid_admin_hash
from src.models import EventAuditLog
from src.services import admin_auth

BACKEND_DIR = Path(__file__).resolve().parents[1]
LOGIN = {"username": ADMIN_TEST_USER, "password": ADMIN_TEST_PASSWORD}


def _auth_audit(db, action: str):
    return db.scalars(select(EventAuditLog).where(EventAuditLog.action == action)).all()


def _set_cookie_headers(response) -> list[str]:
    return response.headers.get_list("set-cookie")


def _forge(settings, **claims_override) -> str:
    now = datetime.now(UTC)
    claims = admin_auth.new_claims(settings, now)
    claims.update(claims_override)
    return admin_auth.sign_claims(settings, claims)


# --- Login ---------------------------------------------------------------------------


def test_login_sets_hardened_cookie_and_audits(admin_client, db_session):
    response = admin_client.post("/v1/admin/session", json=LOGIN)

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"actor", "expires_at"}
    assert body["actor"] == ADMIN_TEST_USER
    assert body["expires_at"].endswith("Z")
    [cookie] = _set_cookie_headers(response)
    lowered = cookie.lower()
    assert cookie.startswith("admin_session=")
    assert "httponly" in lowered
    assert "secure" in lowered
    assert "samesite=strict" in lowered
    assert "path=/" in lowered
    assert "max-age=" in lowered
    [audit] = _auth_audit(db_session, "admin.login")
    assert audit.event_id is None
    assert audit.actor_label == ADMIN_TEST_USER
    assert audit.reason == "authentication"
    assert audit.before is None and audit.after is None


def test_session_identifier_is_renewed_on_each_login(admin_client):
    first = admin_client.post("/v1/admin/session", json=LOGIN).cookies["admin_session"]
    second = admin_client.post("/v1/admin/session", json=LOGIN).cookies["admin_session"]

    assert first != second


@pytest.mark.parametrize(
    "payload",
    [
        {"username": ADMIN_TEST_USER, "password": "wrong-password-value"},
        {"username": "someone-else", "password": ADMIN_TEST_PASSWORD},
        {"username": ADMIN_TEST_USER, "password": SCANNER_TEST_SECRET},
    ],
)
def test_invalid_credentials_get_a_uniform_401(admin_client, db_session, payload):
    response = admin_client.post("/v1/admin/session", json=payload)

    assert response.status_code == 401
    assert response.json() == {
        "error": "Invalid credentials",
        "code": "INVALID_CREDENTIALS",
    }
    assert _set_cookie_headers(response) == []
    assert _auth_audit(db_session, "admin.login") == []


def test_login_with_missing_fields_is_bad_request(admin_client):
    response = admin_client.post("/v1/admin/session", json={"username": ADMIN_TEST_USER})

    assert response.status_code == 400
    assert response.json()["code"] == "BAD_REQUEST"


def test_login_is_rejected_when_no_credential_is_configured(client):
    response = client.post("/v1/admin/session", json=LOGIN)

    assert response.status_code == 401
    assert response.json()["code"] == "INVALID_CREDENTIALS"


# --- Session -------------------------------------------------------------------------


def test_session_without_cookie_is_unauthorized(admin_client):
    response = admin_client.get("/v1/admin/session")

    assert response.status_code == 401
    assert response.json() == {"error": "Authentication required", "code": "UNAUTHORIZED"}


def test_valid_session_is_reported_and_cookie_refreshed(admin):
    response = admin.get("/v1/admin/session")

    assert response.status_code == 200
    body = response.json()
    assert body["authenticated"] is True
    assert body["expires_at"].endswith("Z")
    [cookie] = _set_cookie_headers(response)
    assert "samesite=strict" in cookie.lower()
    assert response.headers["cache-control"] == "no-store"


def test_tampered_cookie_is_unauthorized_and_cleared(admin):
    token = admin.cookies["admin_session"]
    admin.cookies.set("admin_session", token[:-2] + ("AA" if not token.endswith("AA") else "BB"))

    response = admin.get("/v1/admin/session")

    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"
    [cookie] = _set_cookie_headers(response)
    assert cookie.startswith('admin_session=""') or "max-age=0" in cookie.lower()


def test_absolute_expiration_is_enforced(admin_client, admin_settings):
    past = datetime.now(UTC) - timedelta(hours=13)
    token = _forge(
        admin_settings,
        iat=int(past.timestamp()),
        exp=int((past + timedelta(hours=12)).timestamp()),
        last=int(datetime.now(UTC).timestamp()),
    )
    admin_client.cookies.set("admin_session", token)

    assert admin_client.get("/v1/admin/session").status_code == 401


def test_inactivity_over_thirty_minutes_is_enforced(admin_client, admin_settings):
    token = _forge(admin_settings, last=int((datetime.now(UTC) - timedelta(minutes=31)).timestamp()))
    admin_client.cookies.set("admin_session", token)

    assert admin_client.get("/v1/admin/session").status_code == 401


def test_recent_activity_keeps_the_session(admin_client, admin_settings):
    token = _forge(admin_settings, last=int((datetime.now(UTC) - timedelta(minutes=29)).timestamp()))
    admin_client.cookies.set("admin_session", token)

    assert admin_client.get("/v1/admin/session").status_code == 200


def test_rotating_the_credential_invalidates_sessions(admin_client, admin_settings):
    from argon2 import PasswordHasher

    rotated = admin_settings.model_copy(
        update={
            "ADMIN_CREDENTIAL_HASH": type(admin_settings.ADMIN_CREDENTIAL_HASH)(
                PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1).hash("other-password-0000")
            )
        }
    )
    admin_client.cookies.set("admin_session", _forge(rotated))

    assert admin_client.get("/v1/admin/session").status_code == 401


def test_scanner_credential_is_forbidden_on_admin_routes(admin_client):
    headers = {"Authorization": f"Bearer {SCANNER_TEST_SECRET}"}

    session = admin_client.get("/v1/admin/session", headers=headers)
    events = admin_client.get("/v1/admin/events", headers=headers)

    assert session.status_code == events.status_code == 403
    assert session.json() == {"error": "Forbidden", "code": "FORBIDDEN"}


def test_unknown_bearer_is_unauthorized(admin_client):
    response = admin_client.get(
        "/v1/admin/events", headers={"Authorization": "Bearer not-the-scanner-secret"}
    )

    assert response.status_code == 401


# --- Logout --------------------------------------------------------------------------


def test_logout_clears_cookie_and_audits(admin, db_session):
    response = admin.delete("/v1/admin/session")

    assert response.status_code == 204
    assert response.content == b""
    [cookie] = _set_cookie_headers(response)
    assert cookie.startswith("admin_session=")
    assert "max-age=0" in cookie.lower()
    [audit] = _auth_audit(db_session, "admin.logout")
    assert (audit.event_id, audit.actor_label, audit.reason) == (
        None,
        ADMIN_TEST_USER,
        "authentication",
    )
    assert admin.get("/v1/admin/session").status_code == 401


def test_logout_without_session_is_unauthorized(admin_client, db_session):
    response = admin_client.delete("/v1/admin/session")

    assert response.status_code == 401
    assert _auth_audit(db_session, "admin.logout") == []


# --- Secrets never logged ------------------------------------------------------------


def test_credentials_and_cookie_never_reach_the_logs(admin_client, admin_settings, caplog):
    caplog.set_level(logging.DEBUG)

    admin_client.post("/v1/admin/session", json={"username": ADMIN_TEST_USER, "password": "bad-pass"})
    ok = admin_client.post("/v1/admin/session", json=LOGIN)
    admin_client.get("/v1/admin/session")
    admin_client.delete("/v1/admin/session")

    text = caplog.text
    secret_hash = admin_settings.ADMIN_CREDENTIAL_HASH.get_secret_value()
    for secret in (ADMIN_TEST_PASSWORD, "bad-pass", secret_hash, ok.cookies["admin_session"]):
        assert secret not in text


# --- Password verification and hash CLI ---------------------------------------------


def test_bcrypt_hash_with_cost_12_is_accepted():
    import bcrypt

    hashed = bcrypt.hashpw(b"synthetic-bcrypt-password", bcrypt.gensalt(rounds=12)).decode()

    assert admin_auth.verify_password("synthetic-bcrypt-password", hashed) is True
    assert admin_auth.verify_password("other", hashed) is False


def test_verify_password_rejects_malformed_hash():
    assert admin_auth.verify_password("anything", "$argon2id$garbage") is False
    assert admin_auth.verify_password("anything", "not-a-hash") is False


def _run_hash_cli(tmp_path: Path, *args: str, stdin: str):
    from src.config import Settings

    env = {key: value for key, value in os.environ.items() if key not in Settings.model_fields}
    env["PYTHONPATH"] = str(BACKEND_DIR)
    return subprocess.run(
        [sys.executable, "-m", "src.cli.hash_admin_password", *args],
        cwd=tmp_path,
        env=env,
        input=stdin,
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_hash_cli_reads_password_from_stdin_and_prints_a_valid_hash(tmp_path):
    password = "synthetic-cli-password-123456"

    result = _run_hash_cli(tmp_path, stdin=password + "\n")

    assert result.returncode == 0, result.stderr
    hashed = result.stdout.strip()
    assert is_valid_admin_hash(hashed)
    assert hashed.startswith("$argon2id$")
    assert admin_auth.verify_password(password, hashed)
    assert password not in result.stdout + result.stderr


def test_hash_cli_refuses_password_in_argv(tmp_path):
    result = _run_hash_cli(tmp_path, "synthetic-cli-password-123456", stdin="")

    assert result.returncode == 2
    assert result.stdout == ""
    assert "synthetic-cli-password-123456" not in result.stderr


def test_hash_cli_refuses_short_password(tmp_path):
    result = _run_hash_cli(tmp_path, stdin="short\n")

    assert result.returncode == 1
    assert result.stdout == ""
    assert "at least 16 characters" in result.stderr


def test_login_is_throttled_after_repeated_failures(admin_client):
    bad = {"username": ADMIN_TEST_USER, "password": "wrong-password-value"}
    for _ in range(5):
        assert admin_client.post("/v1/admin/session", json=bad).status_code == 401

    blocked = admin_client.post("/v1/admin/session", json=LOGIN)

    assert blocked.status_code == 429
    assert blocked.json()["code"] == "RATE_LIMITED"
