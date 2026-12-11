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
    http: httpx.AsyncClient
    tokens: TokenVerifier
    http_tokens: BearerVerifier | None = None


class BearerVerifier(Protocol):
    async def bearer(self, authorization: str | None) -> Principal: ...


@asynccontextmanager
async def resources(settings: Settings) -> AsyncIterator[Runtime]:
    async with AsyncExitStack() as stack:
        engine = create_engine(settings)
        stack.push_async_callback(engine.dispose)
        http = await stack.enter_async_context(create_http_client())
        yield Runtime(settings, engine, http, TokenVerifier(settings, http))
