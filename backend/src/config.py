"""Application configuration and APP_ENV profiles (FR-124, FR-125, operations.md §2.2-§2.3).

Rules enforced at startup:

* ``APP_ENV`` and ``DATABASE_URL`` are always required; there are no usable defaults
  for credentials.
* In ``staging``/``production`` every mandatory variable must be present, non-empty
  and not an example/placeholder value; SQLite is refused.
* ``production`` only accepts production Mercado Pago credentials (``APP_USR-``);
  sandbox credentials (``TEST-``) are refused.
* Error messages name the offending variables but never include their values.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Annotated, Any, Literal

from pydantic import EmailStr, Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

AppEnv = Literal["local", "test", "staging", "production"]
STRICT_PROFILES: frozenset[str] = frozenset({"staging", "production"})

# Variables that must be configured in staging/production (operations.md §2.2).
REQUIRED_IN_STRICT_PROFILES: tuple[str, ...] = (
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
)
# Optional variables that, when set in staging/production, must not be examples.
OPTIONAL_CHECKED_IN_STRICT_PROFILES: tuple[str, ...] = ("SCANNER_SECRET",)

MP_PRODUCTION_PREFIX = "APP_USR-"
MP_SANDBOX_PREFIX = "TEST-"

_EXAMPLE_EXACT = frozenset(
    {
        "changeme",
        "change-me",
        "change_me",
        "test",
        "example",
        "placeholder",
        "secret",
        "password",
        "dummy",
        "todo",
        "xxx",
        "none",
        "null",
    }
)
_EXAMPLE_MARKERS = (
    "changeme",
    "change-me",
    "change_me",
    "placeholder",
    "your_",
    "your-",
    "example.com",
    "example.org",
    "<",
    ">",
)
_BCRYPT_RE = re.compile(r"^\$2[aby]\$(\d{2})\$[./A-Za-z0-9]{53}$")
_ARGON2ID_RE = re.compile(r"^\$argon2id\$v=\d+\$m=\d+,t=\d+,p=\d+\$[A-Za-z0-9+/]+\$[A-Za-z0-9+/]+$")
MIN_BCRYPT_COST = 12


class ConfigurationError(RuntimeError):
    """Raised when the configuration is invalid for the selected profile."""


def is_example_value(value: str) -> bool:
    """Return True for empty, placeholder or well-known example values."""
    normalized = value.strip().lower()
    if not normalized:
        return True
    if normalized in _EXAMPLE_EXACT:
        return True
    return any(marker in normalized for marker in _EXAMPLE_MARKERS)


def is_valid_admin_hash(value: str) -> bool:
    """Argon2id, or bcrypt with cost >= 12 (D-11, operations.md §2.4)."""
    if _ARGON2ID_RE.match(value):
        return True
    match = _BCRYPT_RE.match(value)
    return bool(match) and int(match.group(1)) >= MIN_BCRYPT_COST


def _split_list(value: Any) -> Any:
    """Accept a JSON array or a comma-separated string for list variables."""
    if value is None:
        return []
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return []
        if text.startswith("["):
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError as exc:
                raise ValueError("must be a JSON array or a comma-separated list") from exc
            return parsed
        return [item.strip() for item in text.split(",") if item.strip()]
    return value


def _empty_to_none(value: Any) -> Any:
    if isinstance(value, str) and not value.strip():
        return None
    return value


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    # Profile
    APP_ENV: AppEnv
    APP_NAME: str = "Festival Wachin API"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False

    # Database (no default: credentials must come from the environment)
    DATABASE_URL: SecretStr

    # Public URLs and CORS
    BACKEND_PUBLIC_URL: str | None = None
    FRONTEND_PUBLIC_URL: str | None = None
    CORS_ORIGINS: Annotated[list[str], NoDecode] = Field(default_factory=list)

    # Mercado Pago
    MERCADO_PAGO_ACCESS_TOKEN: SecretStr | None = None
    MERCADO_PAGO_PUBLIC_KEY: str | None = None
    MERCADO_PAGO_WEBHOOK_SECRET: SecretStr | None = None
    MP_ALLOWED_PAYMENT_TYPES: Annotated[list[str], NoDecode] = Field(default_factory=list)

    # Purchase rules
    RESERVATION_TTL_MINUTES: int = Field(default=15, ge=1)
    # Default applied to new events; each event stores its own limit (1..20).
    MAX_TICKETS_PER_PURCHASE: int = Field(default=5, ge=1, le=20)
    # Reconciliation sweep window (FR-119, operations.md §2.2). Technical default: the
    # reservation lasts 15 minutes and only immediate-credit methods are enabled (D-18).
    RECONCILIATION_WINDOW_HOURS: int = Field(default=24, ge=1, le=720)

    # Scanner credential (contracts.md §6): without it every validation answers 401.
    SCANNER_SECRET: SecretStr | None = None

    # Requests per minute and process (contracts.md §1.6; owner decision of 2026-12-11).
    # People on the same mobile network or venue Wi-Fi share one public IP.
    RATE_LIMIT_PURCHASE_IP: int = Field(default=60, ge=1)
    RATE_LIMIT_PURCHASE_EMAIL: int = Field(default=5, ge=1)
    RATE_LIMIT_PUBLIC_IP: int = Field(default=300, ge=1)
    RATE_LIMIT_ADMIN: int = Field(default=60, ge=1)
    RATE_LIMIT_SCANNER: int = Field(default=120, ge=1)
    # Buyer refund requests (S2, A6): per IP and minute, per email and HOUR, and the
    # view/confirmation of a refund link per IP and minute.
    RATE_LIMIT_REFUND_REQUEST_IP: int = Field(default=5, ge=1)
    RATE_LIMIT_REFUND_REQUEST_EMAIL: int = Field(default=3, ge=1)
    RATE_LIMIT_REFUND_CONFIRM_IP: int = Field(default=30, ge=1)
    # Lifetime of the single-use refund link sent by email (A1).
    REFUND_LINK_TTL_HOURS: int = Field(default=24, ge=1, le=168)

    # Administrative credential (D-11): single credential, hash only.
    ADMIN_USER: str | None = None
    ADMIN_CREDENTIAL_HASH: SecretStr | None = None

    # Email
    SMTP_HOST: str | None = None
    SMTP_PORT: int | None = Field(default=None, ge=1, le=65535)
    SMTP_USER: str | None = None
    SMTP_PASSWORD: SecretStr | None = None
    SMTP_FROM: str | None = None
    # Owner mailbox for purchases that need attention (NFR-006). Optional: the panel
    # and the logs show them anyway.
    ALERT_EMAIL: EmailStr | None = None

    @field_validator("CORS_ORIGINS", "MP_ALLOWED_PAYMENT_TYPES", mode="before")
    @classmethod
    def _parse_list(cls, value: Any) -> Any:
        return _split_list(value)

    @field_validator(
        "BACKEND_PUBLIC_URL",
        "FRONTEND_PUBLIC_URL",
        "MERCADO_PAGO_ACCESS_TOKEN",
        "MERCADO_PAGO_PUBLIC_KEY",
        "MERCADO_PAGO_WEBHOOK_SECRET",
        "SCANNER_SECRET",
        "ADMIN_USER",
        "ADMIN_CREDENTIAL_HASH",
        "SMTP_HOST",
        "SMTP_PORT",
        "SMTP_USER",
        "SMTP_PASSWORD",
        "SMTP_FROM",
        "ALERT_EMAIL",
        mode="before",
    )
    @classmethod
    def _blank_is_missing(cls, value: Any) -> Any:
        return _empty_to_none(value)

    @property
    def is_strict_profile(self) -> bool:
        return self.APP_ENV in STRICT_PROFILES

    @property
    def database_url(self) -> str:
        return self.DATABASE_URL.get_secret_value()


def _plain(value: Any) -> Any:
    if isinstance(value, SecretStr):
        return value.get_secret_value()
    return value


def profile_problems(settings: Settings) -> list[str]:
    """Return human-readable problems (variable names only, never values)."""
    problems: list[str] = []

    admin_hash = _plain(settings.ADMIN_CREDENTIAL_HASH)
    if admin_hash is not None and not is_valid_admin_hash(admin_hash):
        problems.append(
            "ADMIN_CREDENTIAL_HASH must be an Argon2id hash or a bcrypt hash with cost >= 12"
        )

    if not settings.is_strict_profile:
        return problems

    for name in REQUIRED_IN_STRICT_PROFILES:
        value = _plain(getattr(settings, name))
        if value is None or value == [] or (isinstance(value, str) and not value.strip()):
            problems.append(f"{name} is required")
        elif isinstance(value, list) and any(is_example_value(item) for item in value):
            problems.append(f"{name} contains an example or placeholder value")
        elif isinstance(value, str) and is_example_value(value):
            problems.append(f"{name} has an example or placeholder value")

    for name in OPTIONAL_CHECKED_IN_STRICT_PROFILES:
        value = _plain(getattr(settings, name))
        if value is not None and is_example_value(value):
            problems.append(f"{name} has an example or placeholder value")

    if not settings.database_url.startswith("postgresql"):
        problems.append("DATABASE_URL must point to PostgreSQL (SQLite is not allowed)")

    if settings.APP_ENV == "production":
        for name in ("MERCADO_PAGO_ACCESS_TOKEN", "MERCADO_PAGO_PUBLIC_KEY"):
            value = _plain(getattr(settings, name))
            if not value:
                continue
            if value.upper().startswith(MP_SANDBOX_PREFIX):
                problems.append(f"{name} is a sandbox credential (not allowed in production)")
            elif not value.startswith(MP_PRODUCTION_PREFIX):
                problems.append(f"{name} must be a production credential")

    return problems


def load_settings(env_file: str | None = ".env") -> Settings:
    """Load and validate settings; raise ConfigurationError without secret values."""
    try:
        settings = Settings(_env_file=env_file)  # type: ignore[call-arg]
    except ValidationError as exc:
        details = []
        for error in exc.errors(include_input=False, include_url=False):
            location = ".".join(str(part) for part in error["loc"]) or "settings"
            details.append(f"{location}: {error['msg']}")
        raise ConfigurationError("Invalid configuration: " + "; ".join(details)) from None

    problems = profile_problems(settings)
    if problems:
        raise ConfigurationError(
            f"Invalid configuration for APP_ENV={settings.APP_ENV}: " + "; ".join(problems)
        )
    return settings


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return load_settings()
