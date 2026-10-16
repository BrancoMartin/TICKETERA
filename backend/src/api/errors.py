from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class APIError(Exception):
    def __init__(self, status_code: int, code: str, error: str):
        self.status_code = status_code
        self.code = code
        self.error = error
        super().__init__(error)


def _payload(error: str, code: str) -> dict:
    return {"error": error, "code": code}


async def api_error_handler(request: Request, exc: APIError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=_payload(exc.error, exc.code),
    )


async def validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    first = exc.errors()[0] if exc.errors() else {}
    message = first.get("msg", "Datos inválidos")
    return JSONResponse(
        status_code=400,
        content=_payload(str(message), "BAD_REQUEST"),
    )


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    import logging

    logging.getLogger(__name__).exception("Unhandled exception: %s", exc)
    return JSONResponse(
        status_code=500,
        content=_payload("Error al procesar", "INTERNAL_ERROR"),
    )
