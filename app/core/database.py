import asyncio
import math
import ssl

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import Settings


class Base(DeclarativeBase):
    pass


def create_engine(settings: Settings) -> AsyncEngine:
    connect_args: dict[str, object] = {
        "connect_timeout": 5,
        "options": (
            f"-c statement_timeout={settings.database_statement_timeout_ms} "
            f"-c lock_timeout={settings.database_lock_timeout_ms} "
            "-c idle_in_transaction_session_timeout=30000"
        ),
    }
    if settings.uses_mariadb:
        connect_args = {
            "connect_timeout": 5,
            "charset": "utf8mb4",
            "init_command": (
                "SET SESSION time_zone = '+00:00', "
                f"max_statement_time = {settings.database_statement_timeout_ms / 1000}, "
                f"innodb_lock_wait_timeout = {math.ceil(settings.database_lock_timeout_ms / 1000)}, "
                "sql_mode = 'STRICT_TRANS_TABLES,NO_ENGINE_SUBSTITUTION'"
            ),
        }
        if settings.database_tls_ca:
            connect_args["ssl"] = ssl.create_default_context(
                cafile=settings.database_tls_ca
            )
    return create_async_engine(
        settings.database_url,
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_max_overflow,
        pool_pre_ping=True,
        pool_timeout=5,
        connect_args=connect_args,
        hide_parameters=True,
    )


def create_sessions(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def database_ready(engine: AsyncEngine) -> bool:
    try:
        async with asyncio.timeout(3), engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except SQLAlchemyError, TimeoutError:
        return False
    return True
