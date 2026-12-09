"""Logs, error reports and the limits every request passes through.

- Each request gets an ID (the caller's `X-Request-ID` if it's sensible, else a new
  one), sent back in the `X-Request-ID` header and attached to every log line written
  while handling it, so one request's lines can be found together.
- One access log line per request: method, path, route, status and milliseconds. No
  query strings, bodies or tokens are logged.
- Bodies over MAX_BODY_BYTES answer `413 request_too_large` (file uploads to local
  storage have their own, larger limit).
- More than REQUESTS_PER_MINUTE from one IP address answers `429 too_many_attempts`.
"""

import logging
import re
import secrets
import sys
import time
from typing import Any

import structlog
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings
from app.core.errors import ApiError, error_response
from app.core.rate_limit import Limit, RateLimiter

REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
# Paths with their own body limits or none to apply.
UNLIMITED_BODY = ("/media/files/upload/",)
UNLIMITED_RATE = ("/health", "/api/v1/health", "/api/v1/payments/webhook")

logger = structlog.get_logger("travel_verse.access")


def _for_cloud_logging(_: Any, __: str, event: dict[str, Any]) -> dict[str, Any]:
    """Google Cloud Logging reads a line's level from `severity`."""
    event["severity"] = str(event.pop("level", "info")).upper()
    return event


def configure_logging() -> None:
    """Routes the standard library's logs and structlog's through one formatter."""
    as_json = settings.log_format or ("json" if settings.app_env == "production" else "console")
    shared: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
    ]
    renderer: Any = (
        structlog.processors.JSONRenderer()
        if as_json == "json"
        else structlog.dev.ConsoleRenderer(colors=False)
    )
    structlog.configure(
        processors=[*shared, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    # The console renderer lays out exceptions itself.
    json_only: list[Any] = (
        [
            structlog.processors.format_exc_info,
            _for_cloud_logging,
            structlog.processors.EventRenamer("message"),
        ]
        if as_json == "json"
        else []
    )
    # Windows writes redirected output in its legacy code page, where a character such
    # as "…" in an error message would make the log line itself fail.
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")  # type: ignore[union-attr]
    except (AttributeError, ValueError, OSError):
        pass  # Not a text stream we can change (e.g. replaced by a test runner).
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            # Standard-library calls pass fields as `extra={...}`; keep them.
            foreign_pre_chain=[*shared, structlog.stdlib.ExtraAdder()],
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                *json_only,
                renderer,
            ],
        )
    )
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(settings.log_level.upper())
    # Uvicorn's own access log would repeat ours, with query strings.
    logging.getLogger("uvicorn.access").disabled = True
    # httpx logs every request's full URL at INFO, and Firebase's sign-in URLs carry
    # the Web API key in their query string.
    logging.getLogger("httpx").setLevel(logging.WARNING)


def configure_error_reports() -> None:
    if settings.sentry_dsn is None:
        return
    import sentry_sdk

    sentry_sdk.init(
        dsn=settings.sentry_dsn.get_secret_value(),
        environment=settings.app_env,
        traces_sample_rate=settings.sentry_traces_sample_rate,
        send_default_pii=False,
    )


def client_ip(scope: Scope) -> str:
    """The caller's address: the connection's, or the one the trusted proxies saw."""
    hops = settings.trusted_proxy_hops
    if hops > 0:
        for name, value in scope.get("headers", []):
            if name == b"x-forwarded-for":
                chain: list[str] = [
                    p.strip() for p in value.decode("latin-1").split(",") if p.strip()
                ]
                if len(chain) >= hops:
                    return chain[-hops]
    client = scope.get("client")
    return str(client[0]) if client else "unknown"


class TooLarge(Exception):
    pass


class RequestMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.limiter: RateLimiter | None = None
        self.limit_per_minute = -1

    def _limiter(self) -> RateLimiter | None:
        # Read each time, so a changed setting (as in tests) takes effect.
        if settings.requests_per_minute != self.limit_per_minute:
            self.limit_per_minute = settings.requests_per_minute
            self.limiter = (
                RateLimiter(
                    (Limit(settings.requests_per_minute, 60),),
                    "Too many requests. Please wait and try again.",
                )
                if settings.requests_per_minute > 0
                else None
            )
        return self.limiter

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path: str = scope["path"]
        given = next((v for k, v in scope["headers"] if k == b"x-request-id"), b"").decode(
            "latin-1"
        )
        request_id = given if REQUEST_ID.match(given) else secrets.token_hex(8)
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        started = time.perf_counter()
        status = 500

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message["headers"] = [
                    *message.get("headers", []),
                    (b"x-request-id", request_id.encode()),
                ]
            await send(message)

        try:
            limiter = self._limiter()
            if limiter is not None and not path.startswith(UNLIMITED_RATE):
                try:
                    limiter.hit(client_ip(scope))
                except ApiError as exc:
                    response = error_response(
                        exc.status_code, exc.code, exc.message, retry_after=exc.retry_after
                    )
                    await response(scope, receive, send_with_id)
                    return
            try:
                await self.app(scope, self._limit_body(scope, receive, path), send_with_id)
            except TooLarge:
                response = error_response(413, "request_too_large", "The request is too large.")
                await response(scope, receive, send_with_id)
        finally:
            route = scope.get("route")
            logger.info(
                "request",
                method=scope["method"],
                path=path,
                # The matched route's template, such as /bookings/{booking_id}.
                route=getattr(route, "path", None),
                status=status,
                ms=round((time.perf_counter() - started) * 1000, 1),
            )

    def _limit_body(self, scope: Scope, receive: Receive, path: str) -> Receive:
        if path.startswith(UNLIMITED_BODY):
            return receive
        limit = settings.max_body_bytes
        for name, value in scope["headers"]:
            if name == b"content-length" and value.isdigit() and int(value) > limit:
                raise TooLarge()
        seen = 0

        async def counted() -> Message:
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > limit:
                    raise TooLarge()
            return message

        return counted
