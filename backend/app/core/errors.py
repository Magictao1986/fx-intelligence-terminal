"""Application exceptions and global FastAPI exception handlers.

Every non-2xx response uses the frozen error envelope::

    {"error": {"code": <str>, "message": <str>, "detail": <obj|null>}}
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger("fx_terminal.errors")


class AppError(Exception):
    """Base application error mapped to the error envelope."""

    code: str = "INTERNAL_ERROR"
    http_status: int = 500

    def __init__(self, message: str, detail: Any = None, *, code: str | None = None,
                 http_status: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail
        if code is not None:
            self.code = code
        if http_status is not None:
            self.http_status = http_status


class InvalidSymbolError(AppError):
    code = "INVALID_SYMBOL"
    http_status = 400


class UnsupportedTimeframeError(AppError):
    code = "UNSUPPORTED_TIMEFRAME"
    http_status = 400


class ProviderUnavailableError(AppError):
    code = "PROVIDER_UNAVAILABLE"
    http_status = 400


class InsufficientDataError(AppError):
    code = "INSUFFICIENT_DATA"
    http_status = 400


class NotFoundError(AppError):
    code = "NOT_FOUND"
    http_status = 404


class ConflictError(AppError):
    code = "CONFLICT"
    http_status = 409


class ValidationError(AppError):
    code = "VALIDATION_ERROR"
    http_status = 400


def _error_body(code: str, message: str, detail: Any) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "detail": detail}}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        if exc.http_status >= 500:
            logger.error("app error: %s", exc.message, extra={"code": exc.code})
        return JSONResponse(
            status_code=exc.http_status,
            content=_error_body(exc.code, exc.message, exc.detail),
        )

    @app.exception_handler(RequestValidationError)
    async def _request_validation_handler(_request: Request,
                                          exc: RequestValidationError) -> JSONResponse:
        detail = [
            {"loc": ".".join(str(x) for x in e.get("loc", [])), "msg": e.get("msg", "")}
            for e in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=_error_body("VALIDATION_ERROR", "request validation failed", detail),
        )

    @app.exception_handler(Exception)
    async def _unhandled_handler(request: Request, exc: Exception) -> JSONResponse:
        # Do not leak internal messages / secrets to clients.
        logger.exception("unhandled error on %s", request.url.path)
        return JSONResponse(
            status_code=500,
            content=_error_body("INTERNAL_ERROR", "internal server error", None),
        )
