import asyncio
import json
import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime
from ipaddress import ip_address
from uuid import UUID, uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("app.http")


def problem(
    status: int,
    code: str,
    detail: str,
    request_id: str,
    *,
    errors: list[dict[str, object]] | None = None,
) -> JSONResponse:
    return JSONResponse(
        {
            "type": "about:blank",
            "title": detail,
            "status": status,
            "detail": detail,
            "code": code,
            "request_id": request_id,
            **({"errors": errors} if errors is not None else {}),
        },
        status_code=status,
        media_type="application/problem+json",
        headers={"WWW-Authenticate": "Bearer"} if status == 401 else None,
    )


def identifier(value: str | None) -> str:
    try:
        return str(UUID(value)) if value and len(value) == 36 else str(uuid4())
    except ValueError:
        return str(uuid4())


class JsonFormatter(logging.Formatter):
    def __init__(self, service: str, environment: str) -> None:
        super().__init__()
        self.service = service
        self.environment = environment

    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {
                "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(
                    timespec="milliseconds"
                ),
                "level": record.levelname,
                "service": self.service,
                "environment": self.environment,
                "event": record.getMessage(),
                **{
                    key: getattr(record, key)
                    for key in (
                        "request_id",
                        "correlation_id",
                        "method",
                        "route",
                        "duration_ms",
                        "status",
                    )
                    if hasattr(record, key)
                },
            }
        )


class HttpGuard:
    def __init__(
        self,
        app: ASGIApp,
        max_body: int,
        rate: int,
        hsts: bool,
        vercel_proxy: bool = False,
        observe: Callable[[str, int, float], None] | None = None,
        login_route: tuple[str, str] | None = None,
    ) -> None:
        self.app = app
        self.max_body = max_body
        self.rate = rate
        self.hsts = hsts
        self.vercel_proxy = vercel_proxy
        self.observe = observe
        self.login_route = login_route
        self.minute = -1
        self.counts: dict[str, int] = {}
        self.login_counts: dict[str, int] = {}

    def limited(self, scope: Scope) -> bool:
        if scope["path"] in {"/health/live", "/health/ready"}:
            return False
        minute = int(time.monotonic() // 60)
        if minute != self.minute:
            self.counts.clear()
            self.login_counts.clear()
            self.minute = minute
        peer = scope.get("client")
        address = peer[0] if peer else ""
        if self.vercel_proxy:
            forwarded = Headers(scope=scope).getlist("x-vercel-forwarded-for")
            address = forwarded[0] if len(forwarded) == 1 else ""
        try:
            client = str(ip_address(address)) if "%" not in address else "unknown"
        except ValueError:
            client = "unknown"
        if client not in self.counts and len(self.counts) >= 10000:
            return True
        count = self.counts.get(client, 0)
        if count >= self.rate:
            return True
        self.counts[client] = count + 1
        if (scope["method"], scope["path"]) == self.login_route:
            attempts = self.login_counts.get(client, 0)
            if attempts >= 10:
                return True
            self.login_counts[client] = attempts + 1
        return False

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = time.perf_counter()
        headers = Headers(scope=scope)
        request_id = str(uuid4())
        correlation_id = identifier(
            headers.get("x-correlation-id") or headers.get("x-request-id")
        )
        scope.setdefault("state", {}).update(
            request_id=request_id, correlation_id=correlation_id
        )
        status = 500
        started_response = False
        response_deadline: asyncio.Timeout | None = None

        async def decorate(message: Message) -> None:
            nonlocal status, started_response
            if message["type"] == "http.response.start":
                started_response = True
                if response_deadline is not None and not response_deadline.expired():
                    response_deadline.reschedule(None)
                status = message["status"]
                out = MutableHeaders(scope=message)
                out["X-Request-ID"] = request_id
                out["X-Correlation-ID"] = correlation_id
                out["X-Content-Type-Options"] = "nosniff"
                out["X-Frame-Options"] = "DENY"
                out["Referrer-Policy"] = "no-referrer"
                out.setdefault("Cache-Control", "no-store")
                if self.hsts:
                    out["Strict-Transport-Security"] = "max-age=31536000"
                    out["Content-Security-Policy"] = (
                        "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
                    )
                    out["Permissions-Policy"] = (
                        "camera=(), microphone=(), geolocation=()"
                    )
            await send(message)

        try:
            if self.limited(scope):
                response = problem(
                    429, "rate_limited", "Request limit reached.", request_id
                )
                response.headers["Retry-After"] = str(60 - int(time.monotonic()) % 60)
                logger.info("request_rate_limited", extra={"request_id": request_id})
                await response(scope, receive, decorate)
                return
            body = bytearray()
            try:
                async with asyncio.timeout(10):
                    while True:
                        message = await receive()
                        if message["type"] == "http.disconnect":
                            status = 499
                            return
                        chunk = message.get("body", b"")
                        if len(body) + len(chunk) > self.max_body:
                            await problem(
                                413,
                                "body_too_large",
                                "Request body is too large.",
                                request_id,
                            )(scope, receive, decorate)
                            return
                        body.extend(chunk)
                        if not message.get("more_body", False):
                            break
            except TimeoutError:
                await problem(
                    408, "body_timeout", "Request body timed out.", request_id
                )(scope, receive, decorate)
                return
            if body and scope["method"] in {"POST", "PUT", "PATCH"}:
                media_type = (
                    headers.get("content-type", "").split(";", 1)[0].strip().lower()
                )
                if media_type != "application/json" and not (
                    media_type.startswith("application/")
                    and media_type.endswith("+json")
                ):
                    await problem(
                        415,
                        "unsupported_media_type",
                        "A JSON request body is required.",
                        request_id,
                    )(scope, receive, decorate)
                    return
            delivered = False

            async def replay() -> Message:
                nonlocal delivered
                if delivered:
                    return await receive()
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}

            try:
                response_deadline = asyncio.timeout(15)
                async with response_deadline:
                    try:
                        await self.app(scope, replay, decorate)
                    finally:
                        # Error responses are sent after the timeout context exits.
                        response_deadline = None
            except TimeoutError:
                if started_response:
                    raise
                await problem(
                    504, "request_timeout", "Request processing timed out.", request_id
                )(scope, receive, decorate)
            except Exception:
                logger.error("request_failed", extra={"request_id": request_id})
                if started_response:
                    raise
                await problem(
                    500, "internal_error", "Internal server error.", request_id
                )(scope, receive, decorate)
        finally:
            elapsed = (time.perf_counter() - started) * 1000
            route = getattr(scope.get("route"), "path", "unmatched")
            if self.observe:
                self.observe(route, status, elapsed)
            logger.info(
                "request_complete",
                extra={
                    "request_id": request_id,
                    "correlation_id": correlation_id,
                    "method": scope["method"]
                    if scope["method"]
                    in {"GET", "HEAD", "OPTIONS", "POST", "PATCH", "PUT", "DELETE"}
                    else "OTHER",
                    "route": route,
                    "duration_ms": round(elapsed, 2),
                    "status": status,
                },
            )
