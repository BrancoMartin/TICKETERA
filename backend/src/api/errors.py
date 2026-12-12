"""Error envelope ``{error, code, details?}`` (contracts.md §1.2-§1.3).

* ``ApiError`` is the only way handlers report contract errors; its ``code`` must be
  one of ``ERROR_CODES`` and its HTTP status must match the contract table.
* FastAPI/Pydantic validation errors are normalized to ``400 BAD_REQUEST``. The
  details list only field locations and error types, never the submitted values.
* Unhandled exceptions return ``500 INTERNAL_ERROR`` with a generic message; the
  log records only the exception type, its place and the route template (no PII, no
  tokens). That response is sent outside the middlewares, so it adds their headers.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from ..observability import REQUEST_ID_HEADER, describe_exception, request_id_var

logger = logging.getLogger(__name__)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}

# contracts.md §1.3: code -> HTTP status.
ERROR_CODES: dict[str, int] = {
    "BAD_REQUEST": 400,
    "INVALID_QUANTITY": 400,
    "INVALID_NAME": 400,
    "INVALID_EMAIL": 400,
    "INVALID_SIGNATURE": 400,
    "MISSING_REASON": 400,
    "INVALID_REASON": 400,
    "UNAUTHORIZED": 401,
    "INVALID_CREDENTIALS": 401,
    "FORBIDDEN": 403,
    "NOT_FOUND": 404,
    "IDEMPOTENCY_CONFLICT": 409,
    "PAYMENT_EXPIRED": 409,
    "EVENT_REQUIRED": 409,
    "EVENT_CONTEXT_REQUIRED": 409,
    "VALIDATION_NOT_ENABLED": 409,
    "EVENT_NOT_ON_SALE": 409,
    "CAPACITY_EXCEEDED": 409,
    "SOLD_OUT": 409,
    "VERSION_CONFLICT": 409,
    "SALES_STATUS_CONFLICT": 409,
    "PAYMENT_STATE_CONFLICT": 409,
    "REVIEW_POLICY_PENDING": 409,
    "DUPLICATE_CHARGE_UNRESOLVED": 409,
    "EMAIL_IN_PROGRESS": 409,
    "EMAIL_ALREADY_SENT": 409,
    "CAPACITY_BELOW_COMMITTED": 409,
    "EVENT_ALREADY_PUBLISHED": 409,
    "REFUNDS_NOT_OPEN": 409,
    "REFUND_NOT_ELIGIBLE": 409,
    "TICKET_ACCESS_ENDED": 410,
    "REFUND_LINK_EXPIRED": 410,
    "MISSING_EVENT_DATA": 422,
    "INVALID_EVENT_DATA": 422,
    "PAYMENT_VERIFICATION_FAILED": 422,
    "RATE_LIMITED": 429,
    "INTERNAL_ERROR": 500,
    "PAYMENT_PROVIDER_ERROR": 502,
}

# Framework-level HTTP errors (routing) mapped to contract codes.
_HTTP_STATUS_CODES: dict[int, tuple[str, str]] = {
    400: ("BAD_REQUEST", "Invalid request"),
    401: ("UNAUTHORIZED", "Authentication required"),
    403: ("FORBIDDEN", "Forbidden"),
    404: ("NOT_FOUND", "Resource not found"),
    405: ("METHOD_NOT_ALLOWED", "Method not allowed"),
    429: ("RATE_LIMITED", "Too many requests"),
}


class ApiError(Exception):
    """Contract error rendered as ``{error, code, details?}``."""

    def __init__(
        self,
        code: str,
        status: int,
        message: str,
        details: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        expected = ERROR_CODES.get(code)
        if expected is None:
            raise ValueError(f"Unknown error code: {code}")
        if expected != status:
            raise ValueError(f"Error code {code} requires HTTP {expected}, got {status}")
        super().__init__(message)
        self.code = code
        self.status = status
        self.message = message
        self.details = details
        self.headers = headers


def error_body(message: str, code: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {"error": message, "code": code}
    if details is not None:
        body["details"] = details
    return body


def _route_template(request: Request) -> str:
    route = request.scope.get("route")
    return getattr(route, "path", "<unmatched>")


async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status,
        content=error_body(exc.message, exc.code, exc.details),
        headers=exc.headers,
    )


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    fields = [
        {"loc": ".".join(str(part) for part in error.get("loc", ())), "type": error.get("type", "")}
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=400,
        content=error_body("Invalid request", "BAD_REQUEST", {"fields": fields}),
    )


async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    if exc.status_code in _HTTP_STATUS_CODES:
        code, message = _HTTP_STATUS_CODES[exc.status_code]
        status = exc.status_code
    elif exc.status_code < 500:
        code, message = _HTTP_STATUS_CODES[400]
        status = exc.status_code
    else:
        code, message, status = "INTERNAL_ERROR", "Internal error", 500
    return JSONResponse(
        status_code=status,
        content=error_body(message, code),
        headers=getattr(exc, "headers", None),
    )


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error(
        "Unhandled error on %s %s: %s",
        request.method,
        _route_template(request),
        describe_exception(exc),
    )
    headers = {**SECURITY_HEADERS, "Cache-Control": "no-store"}
    if request_id := request_id_var.get():
        headers[REQUEST_ID_HEADER] = request_id
    return JSONResponse(
        status_code=500, content=error_body("Internal error", "INTERNAL_ERROR"), headers=headers
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, api_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, http_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_error_handler)
