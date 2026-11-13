"""Secure configuration and APP_ENV profiles (T018, FR-124, FR-125)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from src.config import ConfigurationError, Settings, load_settings

BACKEND_DIR = Path(__file__).resolve().parents[1]

# Synthetic, syntactically plausible values. None of them is a real credential.
ARGON2_HASH = "$argon2id$v=19$m=65536,t=3,p=4$c29tZXNhbHRzb21lc2FsdA$wSuPzKYPxCHmpMfKGlIxoTnL4bXyp3fJ6s9P7d0wQ9Q"
BCRYPT_12_HASH = "$2b$12$abcdefghijklmnopqrstuuJ8zM4f5yb6a1v6h0e3m8uFQK3hT8l1e"
PROD_TOKEN = "APP_USR-1111111111111111-010101-synthetictokenvalue000000000000-123456789"
PROD_PUBLIC_KEY = "APP_USR-00000000-1111-2222-3333-444444444444"
SANDBOX_TOKEN = "TEST-1111111111111111-010101-synthetictokenvalue000000000000-123456789"
SANDBOX_PUBLIC_KEY = "TEST-00000000-1111-2222-3333-444444444444"
WEBHOOK_SECRET = "synthetic-webhook-secret-0123456789abcdef"
SMTP_PASSWORD = "synthetic-smtp-password-42"


def _strict_env(app_env: str = "production") -> dict[str, str]:
    sandbox = app_env != "production"
    return {
        "APP_ENV": app_env,
        "DATABASE_URL": "postgresql+psycopg2://app:db-password-42@db.internal:5432/ticketing",
        "BACKEND_PUBLIC_URL": "https://api.tickets.test-domain.ar",
        "FRONTEND_PUBLIC_URL": "https://tickets.test-domain.ar",
        "CORS_ORIGINS": '["https://tickets.test-domain.ar"]',
        "MERCADO_PAGO_ACCESS_TOKEN": SANDBOX_TOKEN if sandbox else PROD_TOKEN,
        "MERCADO_PAGO_PUBLIC_KEY": SANDBOX_PUBLIC_KEY if sandbox else PROD_PUBLIC_KEY,
        "MERCADO_PAGO_WEBHOOK_SECRET": WEBHOOK_SECRET,
        "MP_ALLOWED_PAYMENT_TYPES": "credit_card,debit_card",
        "ADMIN_USER": "owner",
        "ADMIN_CREDENTIAL_HASH": ARGON2_HASH,
        "SMTP_HOST": "smtp.mail-provider.ar",
        "SMTP_PORT": "587",
        "SMTP_USER": "tickets-sender",
        "SMTP_PASSWORD": SMTP_PASSWORD,
        "SMTP_FROM": "tickets@tickets-domain.ar",
    }


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch):
    """Start from an environment without any application variable."""
    for name in Settings.model_fields:
        monkeypatch.delenv(name, raising=False)

    def apply(values: dict[str, str]) -> None:
        for key, value in values.items():
            monkeypatch.setenv(key, value)

    return apply


def _error() -> str:
    with pytest.raises(ConfigurationError) as info:
        load_settings(env_file=None)
    return str(info.value)


def test_local_profile_boots_with_minimal_configuration(env) -> None:
    env({"APP_ENV": "local", "DATABASE_URL": "postgresql+psycopg2://postgres@127.0.0.1:54329/fw_dev"})
    settings = load_settings(env_file=None)
    assert settings.APP_ENV == "local"
    assert settings.RESERVATION_TTL_MINUTES == 15
    assert settings.MAX_TICKETS_PER_PURCHASE == 5
    assert settings.SCANNER_SECRET is None
    assert settings.MERCADO_PAGO_ACCESS_TOKEN is None
    assert settings.ADMIN_CREDENTIAL_HASH is None
    assert settings.CORS_ORIGINS == []


def test_test_profile_allows_sqlite_for_pure_unit_tests(env) -> None:
    env({"APP_ENV": "test", "DATABASE_URL": "sqlite+pysqlite:///:memory:"})
    assert load_settings(env_file=None).is_strict_profile is False


def test_app_env_is_required(env) -> None:
    env({"DATABASE_URL": "postgresql+psycopg2://postgres@127.0.0.1/fw_dev"})
    assert "APP_ENV" in _error()


@pytest.mark.parametrize("value", ["development", "prod", "", "PRODUCTION"])
def test_app_env_must_be_one_of_the_four_profiles(env, value: str) -> None:
    env({"APP_ENV": value, "DATABASE_URL": "postgresql+psycopg2://postgres@127.0.0.1/fw_dev"})
    assert "APP_ENV" in _error()


def test_database_url_has_no_default(env) -> None:
    env({"APP_ENV": "local"})
    assert "DATABASE_URL" in _error()


@pytest.mark.parametrize("value", ["0", "-5", "abc", "1.5"])
def test_reservation_ttl_is_validated(env, value: str) -> None:
    env({"APP_ENV": "local", "DATABASE_URL": "postgresql+psycopg2://x@h/d", "RESERVATION_TTL_MINUTES": value})
    assert "RESERVATION_TTL_MINUTES" in _error()


def test_reservation_ttl_and_max_tickets_are_configurable(env) -> None:
    env(
        {
            "APP_ENV": "local",
            "DATABASE_URL": "postgresql+psycopg2://x@h/d",
            "RESERVATION_TTL_MINUTES": "30",
            "MAX_TICKETS_PER_PURCHASE": "8",
        }
    )
    settings = load_settings(env_file=None)
    assert (settings.RESERVATION_TTL_MINUTES, settings.MAX_TICKETS_PER_PURCHASE) == (30, 8)


@pytest.mark.parametrize("value", ["0", "21", "x"])
def test_max_tickets_per_purchase_is_validated(env, value: str) -> None:
    env({"APP_ENV": "local", "DATABASE_URL": "postgresql+psycopg2://x@h/d", "MAX_TICKETS_PER_PURCHASE": value})
    assert "MAX_TICKETS_PER_PURCHASE" in _error()


@pytest.mark.parametrize("profile", ["staging", "production"])
def test_strict_profile_boots_with_complete_configuration(env, profile: str) -> None:
    env(_strict_env(profile))
    settings = load_settings(env_file=None)
    assert settings.APP_ENV == profile
    assert settings.is_strict_profile is True
    assert settings.SCANNER_SECRET is None  # scanner disabled in the MVP (D-20)
    assert settings.CORS_ORIGINS == ["https://tickets.test-domain.ar"]
    assert settings.MP_ALLOWED_PAYMENT_TYPES == ["credit_card", "debit_card"]


REQUIRED_STRICT = [
    "DATABASE_URL",
    "BACKEND_PUBLIC_URL",
    "FRONTEND_PUBLIC_URL",
    "CORS_ORIGINS",
    "MERCADO_PAGO_ACCESS_TOKEN",
    "MERCADO_PAGO_PUBLIC_KEY",
    "MERCADO_PAGO_WEBHOOK_SECRET",
    "MP_ALLOWED_PAYMENT_TYPES",
    "ADMIN_USER",
    "ADMIN_CREDENTIAL_HASH",
    "SMTP_HOST",
    "SMTP_PORT",
    "SMTP_USER",
    "SMTP_PASSWORD",
    "SMTP_FROM",
]


@pytest.mark.parametrize("profile", ["staging", "production"])
@pytest.mark.parametrize("missing", REQUIRED_STRICT)
def test_strict_profile_refuses_missing_variable(env, monkeypatch, profile: str, missing: str) -> None:
    env(_strict_env(profile))
    monkeypatch.delenv(missing)
    assert missing in _error()


@pytest.mark.parametrize("profile", ["staging", "production"])
@pytest.mark.parametrize(
    "missing",
    [name for name in REQUIRED_STRICT if name not in ("DATABASE_URL", "SMTP_PORT")],
)
def test_strict_profile_refuses_empty_variable(env, profile: str, missing: str) -> None:
    env({**_strict_env(profile), missing: ""})
    assert missing in _error()


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("MERCADO_PAGO_WEBHOOK_SECRET", "changeme"),
        ("MERCADO_PAGO_WEBHOOK_SECRET", "<webhook-secret>"),
        ("SMTP_PASSWORD", "your_smtp_password"),
        ("SMTP_USER", "test"),
        ("SMTP_HOST", "smtp.example.com"),
        ("ADMIN_USER", "<admin-user>"),
        ("BACKEND_PUBLIC_URL", "<backend-public-url>"),
        ("CORS_ORIGINS", '["<frontend-origin>"]'),
        ("MP_ALLOWED_PAYMENT_TYPES", "<test-values>"),
        ("SCANNER_SECRET", "changeme"),
    ],
)
def test_production_refuses_example_values_without_leaking_them(
    env, name: str, value: str
) -> None:
    env({**_strict_env("production"), name: value})
    message = _error()
    assert name in message
    assert value not in message


def test_production_refuses_sandbox_access_token(env) -> None:
    env({**_strict_env("production"), "MERCADO_PAGO_ACCESS_TOKEN": SANDBOX_TOKEN})
    message = _error()
    assert "MERCADO_PAGO_ACCESS_TOKEN" in message and "sandbox" in message
    assert SANDBOX_TOKEN not in message


def test_production_refuses_sandbox_public_key(env) -> None:
    env({**_strict_env("production"), "MERCADO_PAGO_PUBLIC_KEY": SANDBOX_PUBLIC_KEY})
    message = _error()
    assert "MERCADO_PAGO_PUBLIC_KEY" in message and "sandbox" in message
    assert SANDBOX_PUBLIC_KEY not in message


def test_production_requires_production_credential_format(env) -> None:
    env({**_strict_env("production"), "MERCADO_PAGO_ACCESS_TOKEN": "some-unknown-token-format-123456"})
    assert "MERCADO_PAGO_ACCESS_TOKEN" in _error()


def test_staging_accepts_sandbox_credentials(env) -> None:
    env(_strict_env("staging"))
    settings = load_settings(env_file=None)
    assert settings.MERCADO_PAGO_ACCESS_TOKEN.get_secret_value() == SANDBOX_TOKEN


@pytest.mark.parametrize("profile", ["staging", "production"])
@pytest.mark.parametrize("url", ["sqlite+pysqlite:///./prod.db", "sqlite:///:memory:"])
def test_strict_profiles_refuse_sqlite(env, profile: str, url: str) -> None:
    env({**_strict_env(profile), "DATABASE_URL": url})
    assert "DATABASE_URL" in _error()


@pytest.mark.parametrize(
    "value",
    [
        "$2b$10$abcdefghijklmnopqrstuuJ8zM4f5yb6a1v6h0e3m8uFQK3hT8l1e",
        "$argon2i$v=19$m=65536,t=3,p=4$c29tZXNhbHQ$abcdefghijklmnop",
        "plain-text-password",
    ],
)
def test_admin_credential_hash_must_be_argon2id_or_bcrypt_12(env, value: str) -> None:
    env({**_strict_env("production"), "ADMIN_CREDENTIAL_HASH": value})
    message = _error()
    assert "ADMIN_CREDENTIAL_HASH" in message
    assert value not in message


def test_admin_credential_hash_accepts_bcrypt_cost_12(env) -> None:
    env({**_strict_env("production"), "ADMIN_CREDENTIAL_HASH": BCRYPT_12_HASH})
    assert load_settings(env_file=None).ADMIN_CREDENTIAL_HASH.get_secret_value() == BCRYPT_12_HASH


def test_admin_credential_hash_is_validated_in_local_profile_too(env) -> None:
    env({"APP_ENV": "local", "DATABASE_URL": "postgresql+psycopg2://x@h/d", "ADMIN_CREDENTIAL_HASH": "plain"})
    assert "ADMIN_CREDENTIAL_HASH" in _error()


def test_scanner_secret_is_separate_and_optional(env) -> None:
    env({**_strict_env("production"), "SCANNER_SECRET": "synthetic-scanner-credential-987"})
    settings = load_settings(env_file=None)
    assert settings.SCANNER_SECRET.get_secret_value() == "synthetic-scanner-credential-987"


def test_settings_repr_never_contains_secret_values(env) -> None:
    env(_strict_env("production"))
    settings = load_settings(env_file=None)
    rendered = repr(settings) + str(settings.model_dump())
    for secret in (PROD_TOKEN, WEBHOOK_SECRET, SMTP_PASSWORD, ARGON2_HASH, "db-password-42"):
        assert secret not in rendered


def _run_import(extra_env: dict[str, str], tmp_path: Path) -> subprocess.CompletedProcess[str]:
    child_env = {
        key: value
        for key, value in os.environ.items()
        if key not in Settings.model_fields
    }
    child_env.update(extra_env)
    child_env["PYTHONPATH"] = str(BACKEND_DIR)
    return subprocess.run(
        [sys.executable, "-c", "import src.main; print('APP-OK', src.main.app.title)"],
        cwd=tmp_path,  # no .env file here
        env=child_env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_production_process_refuses_to_start_with_sandbox_credentials(tmp_path: Path) -> None:
    result = _run_import(
        {**_strict_env("production"), "MERCADO_PAGO_ACCESS_TOKEN": SANDBOX_TOKEN}, tmp_path
    )
    assert result.returncode != 0
    assert "APP-OK" not in result.stdout
    assert "ConfigurationError" in result.stderr
    assert "MERCADO_PAGO_ACCESS_TOKEN" in result.stderr
    for secret in (SANDBOX_TOKEN, WEBHOOK_SECRET, SMTP_PASSWORD, ARGON2_HASH, "db-password-42"):
        assert secret not in result.stderr + result.stdout


def test_production_process_refuses_to_start_without_credentials(tmp_path: Path) -> None:
    result = _run_import({"APP_ENV": "production", "DATABASE_URL": "postgresql+psycopg2://x@h/d"}, tmp_path)
    assert result.returncode != 0
    assert "ConfigurationError" in result.stderr
    assert "MERCADO_PAGO_ACCESS_TOKEN" in result.stderr


def test_local_process_boots(tmp_path: Path) -> None:
    result = _run_import(
        {"APP_ENV": "local", "DATABASE_URL": "postgresql+psycopg2://postgres@127.0.0.1:54329/fw_dev"},
        tmp_path,
    )
    assert result.returncode == 0, result.stderr
    assert "APP-OK" in result.stdout
