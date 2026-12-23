from typing import Annotated, cast

from fastapi import Depends, Request, WebSocketException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.requests import HTTPConnection

from app.core.errors import AppError, unauthorized
from app.core.principal import Principal
from app.core.runtime import Runtime

bearer = HTTPBearer(auto_error=False)
PUBLIC_HTTP_ROUTES = frozenset({("GET", "/health/live"), ("GET", "/health/ready")})
LEDGER_LOGIN_ROUTE = ("POST", "/api/v1/auth/login")


def runtime(request: HTTPConnection) -> Runtime:
    state = getattr(request.app.state, "runtime", None)
    if state is None:
        raise AppError("not_ready", "Service is not ready.", 503)
    return cast(Runtime, state)


async def authenticate_request(request: HTTPConnection) -> Principal:
    cached = getattr(request.state, "principal", None)
    if isinstance(cached, Principal):
        return cached
    values = request.headers.getlist("authorization")
    if len(values) != 1:
        raise unauthorized()
    state = runtime(request)
    verifier = state.http_tokens if state.settings.is_ledger else state.tokens
    if verifier is None:
        raise AppError(
            "auth_unavailable", "Authentication is temporarily unavailable.", 503
        )
    principal = await verifier.bearer(values[0])
    request.state.principal = principal
    return principal


async def require_private(request: HTTPConnection) -> None:
    if request.scope["type"] == "websocket":
        # The task socket authenticates its first frame under a short timeout.
        if request.scope["path"] == "/api/v1/tasks/ws":
            return
        raise WebSocketException(code=1008)
    route = (request.scope["method"], request.scope["path"])
    if route in PUBLIC_HTTP_ROUTES:
        return
    if route == LEDGER_LOGIN_ROUTE and runtime(request).settings.is_ledger:
        return
    if route == ("GET", "/graphql") and runtime(request).settings.graphql_ide:
        return
    await authenticate_request(request)


async def authenticate(
    request: Request,
    _credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Principal:
    return await authenticate_request(request)


Actor = Annotated[Principal, Depends(authenticate)]
State = Annotated[Runtime, Depends(runtime)]
