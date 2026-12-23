from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
from typing import Protocol

import httpx
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.config import Settings
from app.core.database import create_engine
from app.core.principal import Principal
from app.core.security import TokenVerifier
from app.integrations.http import create_http_client


@dataclass(slots=True)
class Runtime:
    settings: Settings
    engine: AsyncEngine
    _http: httpx.AsyncClient | None = None
    _tokens: TokenVerifier | None = None
    http_tokens: BearerVerifier | None = None

    @property
    def http(self) -> httpx.AsyncClient:
        if self._http is None:
            raise RuntimeError("HTTP client requires tasks")
        return self._http

    @property
    def tokens(self) -> TokenVerifier:
        if self._tokens is None:
            raise RuntimeError("OIDC requires tasks")
        return self._tokens


class BearerVerifier(Protocol):
    async def bearer(self, authorization: str | None) -> Principal: ...


@asynccontextmanager
async def resources(settings: Settings) -> AsyncIterator[Runtime]:
    async with AsyncExitStack() as stack:
        engine = create_engine(settings)
        stack.push_async_callback(engine.dispose)
        if settings.is_ledger:
            yield Runtime(settings, engine)
            return
        http = await stack.enter_async_context(create_http_client())
        yield Runtime(settings, engine, http, TokenVerifier(settings, http))
