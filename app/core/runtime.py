import ssl
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
from tempfile import NamedTemporaryFile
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
        if settings.database_tls_ca_pem:
            try:
                ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT).load_verify_locations(
                    cadata=settings.database_tls_ca_pem
                )
            except ValueError, ssl.SSLError:
                raise ValueError("Invalid PostgreSQL CA certificate") from None
            # Keep the private temporary file available for each new libpq connection.
            ca = stack.enter_context(
                NamedTemporaryFile(
                    mode="w", encoding="ascii", suffix=".crt", delete_on_close=False
                )
            )
            ca.write(settings.database_tls_ca_pem)
            ca.close()
            settings = settings.model_copy(
                update={"database_tls_ca": ca.name, "database_tls_ca_pem": None}
            )
        engine = create_engine(settings)
        stack.push_async_callback(engine.dispose)
        if settings.is_ledger:
            yield Runtime(settings, engine)
            return
        http = await stack.enter_async_context(create_http_client())
        yield Runtime(settings, engine, http, TokenVerifier(settings, http))
