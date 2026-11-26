"""Shared API dependencies: settings and the administrative session guard (D-11).

``require_admin`` order (contracts.md §7):

1. A request presenting the scanner credential -> ``403 FORBIDDEN``.
2. Missing, forged, expired or idle session cookie -> ``401 UNAUTHORIZED`` (the
   cookie is cleared when one was sent).
3. Otherwise the cookie is re-issued with ``last`` updated (inactivity window).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from fastapi import Depends, Request, Response

from ..config import Settings
from ..services import admin_auth
from .errors import ApiError


def app_settings(request: Request) -> Settings:
    return request.app.state.settings


def payment_provider_factory(request: Request):
    """Callable returning the payment provider; tests set ``app.state.payment_provider``."""
    from ..services.mercadopago import ProviderError, provider_from_settings

    def factory():
        provider = getattr(request.app.state, "payment_provider", None)
        if provider is not None:
            return provider
        try:
            provider = provider_from_settings(request.app.state.settings)
        except ProviderError:
            raise ApiError(
                "PAYMENT_PROVIDER_ERROR", 502, "The payment provider is not configured"
            ) from None
        request.app.state.payment_provider = provider
        return provider

    return factory


@dataclass(frozen=True)
class AdminPrincipal:
    actor_label: str
    claims: dict[str, Any]


def set_session_cookie(response: Response, token: str, max_age: int) -> None:
    response.set_cookie(
        admin_auth.SESSION_COOKIE,
        token,
        max_age=max_age,
        path="/",
        secure=True,
        httponly=True,
        samesite="strict",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        admin_auth.SESSION_COOKIE, path="/", secure=True, httponly=True, samesite="strict"
    )


def _clear_cookie_header() -> dict[str, str]:
    scratch = Response()
    clear_session_cookie(scratch)
    return {"set-cookie": scratch.headers["set-cookie"]}


def forbid_scanner_credential(request: Request, settings: Settings) -> None:
    if admin_auth.is_scanner_credential(settings, request.headers.get("authorization")):
        raise ApiError("FORBIDDEN", 403, "Forbidden")


def require_admin(
    request: Request,
    response: Response,
    settings: Settings = Depends(app_settings),
) -> AdminPrincipal:
    forbid_scanner_credential(request, settings)
    token = request.cookies.get(admin_auth.SESSION_COOKIE)
    now = datetime.now(UTC)
    try:
        claims = admin_auth.read_session(settings, token, now)
    except admin_auth.SessionInvalid:
        headers = _clear_cookie_header() if token else None
        raise ApiError("UNAUTHORIZED", 401, "Authentication required", headers=headers) from None
    claims = admin_auth.touch(claims, now)
    set_session_cookie(
        response, admin_auth.sign_claims(settings, claims), admin_auth.cookie_max_age(claims, now)
    )
    return AdminPrincipal(actor_label=claims["sub"], claims=claims)
