import asyncio

from sqlalchemy import event, text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from app.core.config import Settings


class Base(DeclarativeBase):
    pass


def create_engine(settings: Settings, *, administrative: bool = False) -> AsyncEngine:
    transaction = not administrative and settings.database_mode == "transaction"
    args: dict[str, object] = {"connect_timeout": settings.database_connect_timeout}
    if settings.database_tls_ca:
        args["sslrootcert"] = settings.database_tls_ca
    if transaction:
        args["prepare_threshold"] = None
    url = settings.administrative_url if administrative else settings.database_url
    if transaction or administrative:
        engine = create_async_engine(
            url, poolclass=NullPool, connect_args=args, hide_parameters=True
        )
    else:
        engine = create_async_engine(
            url,
            pool_size=settings.database_pool_size,
            max_overflow=settings.database_max_overflow,
            pool_timeout=settings.database_pool_timeout,
            pool_pre_ping=True,
            connect_args=args,
            hide_parameters=True,
        )

    @event.listens_for(engine.sync_engine, "begin")
    def timeouts(connection: Connection) -> None:
        connection.exec_driver_sql(
            f"SET LOCAL statement_timeout = {settings.database_statement_timeout_ms}"
        )
        connection.exec_driver_sql(
            f"SET LOCAL lock_timeout = {settings.database_lock_timeout_ms}"
        )
        connection.exec_driver_sql(
            "SET LOCAL idle_in_transaction_session_timeout = 30000"
        )

    return engine


def create_sessions(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def database_ready(engine: AsyncEngine, connect_timeout: int = 5) -> bool:
    try:
        async with (
            asyncio.timeout(min(connect_timeout + 2, 12)),
            engine.connect() as connection,
        ):
            await connection.execute(text("SELECT 1"))
    except SQLAlchemyError, TimeoutError:
        return False
    return True
