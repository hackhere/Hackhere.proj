"""One error format for every response, as the API contract requires (section 8).

Services raise `ApiError`; the handlers installed here turn it, FastAPI's validation
errors, HTTP errors and unexpected crashes into `{"error": {...}}`.
"""

import logging
from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

# Codes for HTTP errors raised outside our own services, such as an unknown path.
CODES_BY_STATUS = {
    400: "invalid_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    429: "too_many_attempts",
    503: "service_unavailable",
}

# Where a request value came from; the next part of an error location is its name.
_REQUEST_PARTS = {"query", "path", "body", "header", "cookie"}


class ApiError(Exception):
    """An expected failure with a fixed, machine-readable code from the contract."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        *,
        field: str | None = None,
        retry_after: int | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.field = field
        self.retry_after = retry_after


def invalid_request(message: str, field: str | None = None) -> ApiError:
    return ApiError(400, "invalid_request", message, field=field)


def not_found(message: str = "Not found.") -> ApiError:
    return ApiError(404, "not_found", message)


def error_response(
    status_code: int,
    code: str,
    message: str,
    *,
    field: str | None = None,
    retry_after: int | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    error: dict[str, Any] = {"code": code, "message": message}
    if field is not None:
        error["field"] = field
    if retry_after is not None:
        error["retryAfter"] = retry_after
        headers = {**(headers or {}), "Retry-After": str(retry_after)}
    return JSONResponse(
        {"error": error}, status_code=status_code, headers=dict(headers) if headers else None
    )


def _field_name(location: tuple[int | str, ...]) -> str | None:
    """`("query", "checkIn")` -> `"checkIn"`; `("body", "messages", 0)` -> `"messages"`."""
    parts = list(location)
    if parts and parts[0] in _REQUEST_PARTS:
        parts = parts[1:]
    return parts[0] if parts and isinstance(parts[0], str) else None


async def _api_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ApiError)
    return error_response(
        exc.status_code, exc.code, exc.message, field=exc.field, retry_after=exc.retry_after
    )


async def _validation_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    first = exc.errors()[0]
    field = _field_name(tuple(first.get("loc", ())))
    message = first.get("msg", "Invalid request.")
    return error_response(
        400,
        "invalid_request",
        f"{field}: {message}" if field else str(message),
        field=field,
    )


async def _http_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    code = CODES_BY_STATUS.get(exc.status_code, "server_error")
    message = exc.detail if isinstance(exc.detail, str) else "Request failed."
    return error_response(exc.status_code, code, message, headers=exc.headers)


async def _unexpected_error(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled_error", exc_info=exc)
    return error_response(500, "server_error", "Something went wrong. Please try again.")


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _api_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(Exception, _unexpected_error)
