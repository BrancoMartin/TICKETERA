"""FastAPI application factory.

Only the multi-event contract (contracts.md) is served; the 001 legacy routes are
not implemented (FR-121, FR-123). The schema is managed by Alembic only.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .api import (
    admin_events,
    admin_payments,
    admin_session,
    admin_tickets,
    health,
    payments,
    public_events,
    refund_requests,
    scanner,
    tickets,
    webhooks,
)
from .api.errors import SECURITY_HEADERS, register_error_handlers
from .config import Settings, get_settings
from .observability import RequestLogMiddleware, configure_logging
from .services.rate_limit import RateLimiter

ADMIN_PATH_PREFIX = "/v1/admin"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    if settings.APP_ENV != "test":
        configure_logging()
    app = FastAPI(title=settings.APP_NAME, version=settings.APP_VERSION, debug=False)
    app.state.settings = settings
    app.state.rate_limiter = RateLimiter()
    app.state.hourly_rate_limiter = RateLimiter(window_seconds=3600)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "Accept", "Idempotency-Key", "If-Match"],
        expose_headers=["Retry-After", "X-Request-ID"],
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        """contracts.md §1.7: ``nosniff`` everywhere; admin responses are never cached."""
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        if request.url.path.startswith(ADMIN_PATH_PREFIX):
            response.headers["Cache-Control"] = "no-store"
            response.headers["Pragma"] = "no-cache"
        return response

    app.add_middleware(RequestLogMiddleware)  # added last: it wraps every other middleware
    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(public_events.router)
    app.include_router(admin_session.router)
    app.include_router(admin_events.router)
    app.include_router(admin_payments.router)
    app.include_router(admin_tickets.router)
    app.include_router(payments.router)
    app.include_router(webhooks.router)
    app.include_router(tickets.router)
    app.include_router(refund_requests.router)
    app.include_router(scanner.router)
    return app


app = create_app()
