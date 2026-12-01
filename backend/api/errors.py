"""
backend/api/errors.py

Consistent error responses and exception handlers. Registered on the app in
main.py so every failure returns a predictable JSON shape.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from api.logging_config import get_logger

log = get_logger("api.errors")


class ApiError(Exception):
    """An expected refusal (bad visitor id, rate limit, budget, kill switch) that
    reaches the client as `{"error": {"code", "message", **extra}}`. The frontend
    shows `message` as is, so it is written for the visitor."""

    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        headers: dict[str, str] | None = None,
        extra: dict | None = None,
    ) -> None:
        super().__init__(f"{status} {code}: {message}")
        self.status = status
        self.code = code
        self.message = message
        self.headers = headers
        self.extra = extra or {}


def _error(
    status: int,
    code: str,
    message: str,
    headers: dict[str, str] | None = None,
    extra: dict | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"error": {"code": code, "message": message, **(extra or {})}},
        headers=headers,
    )


def register_exception_handlers(app: FastAPI) -> None:

    @app.exception_handler(ApiError)
    async def _api_error(request: Request, exc: ApiError):
        log.info("refused %s %s: %s", request.method, request.url.path, exc.code)
        return _error(exc.status, exc.code, exc.message, exc.headers, exc.extra)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        log.warning("validation error on %s: %s", request.url.path, exc.errors())
        return _error(422, "validation_error", "Invalid request payload.")

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        # Last-resort handler — log full detail, return a safe generic message.
        log.exception("unhandled error on %s", request.url.path)
        return _error(500, "internal_error", "An unexpected error occurred.")
