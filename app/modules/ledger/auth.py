import hashlib
import re
import secrets
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from anyio import CapacityLimiter, to_thread
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy import delete, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import AppError, unauthorized
from app.core.principal import Principal
from app.modules.ledger.models import Admin, AdminSession
from app.modules.ledger.schemas import Login, LoginRead
from app.modules.ledger.service import MANAGE_LEDGER

ADMIN_ID = 1
SESSION_SECONDS = 3600
PASSWORDS = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")


def token_hash(authorization: str | None) -> bytes:
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not TOKEN.fullmatch(token):
        raise unauthorized()
    return hashlib.sha256(token.encode("ascii")).digest()


def password_matches(encoded: str, password: str) -> bool:
    try:
        return PASSWORDS.verify(encoded, password)
    except VerifyMismatchError:
        return False


class LocalAuth:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self.sessions = sessions
        self.hash_slots = CapacityLimiter(2)
        self.dummy_hash = PASSWORDS.hash(secrets.token_urlsafe(32))

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[AsyncSession]:
        try:
            async with self.sessions.begin() as session:
                yield session
        except SQLAlchemyError:
            raise AppError(
                "auth_unavailable", "Authentication is temporarily unavailable.", 503
            ) from None

    async def login(self, data: Login) -> LoginRead:
        async with self.transaction() as session:
            # Serialize login and reset without granting UPDATE to the runtime role.
            await session.execute(text("SELECT pg_advisory_xact_lock(74631, 1)"))
            admin = await session.get(Admin, ADMIN_ID)
            matches = await to_thread.run_sync(
                password_matches,
                admin.password_hash if admin else self.dummy_hash,
                data.password.get_secret_value(),
                limiter=self.hash_slots,
            )
            if admin is None or data.username != admin.username or not matches:
                raise AppError(
                    "invalid_credentials", "Invalid username or password.", 401
                )
            now = int(time.time())
            await session.execute(
                delete(AdminSession).where(AdminSession.expires_at <= now)
            )
            token = secrets.token_urlsafe(32)
            session.add(
                AdminSession(
                    token_hash=hashlib.sha256(token.encode("ascii")).digest(),
                    admin_id=admin.id,
                    expires_at=now + SESSION_SECONDS,
                )
            )
        return LoginRead(access_token=token, expires_in=SESSION_SECONDS)

    async def bearer(self, authorization: str | None) -> Principal:
        digest = token_hash(authorization)
        async with self.transaction() as session:
            row = (
                await session.execute(
                    select(Admin.username, AdminSession.expires_at)
                    .join(AdminSession, AdminSession.admin_id == Admin.id)
                    .where(
                        AdminSession.token_hash == digest,
                        AdminSession.expires_at > int(time.time()),
                    )
                )
            ).one_or_none()
        if row is None:
            raise unauthorized()
        username, expires_at = row
        return Principal(
            username,
            frozenset({"ledger-admin"}),
            frozenset({MANAGE_LEDGER}),
            expires_at,
        )

    async def logout(self, authorization: str | None) -> None:
        digest = token_hash(authorization)
        async with self.transaction() as session:
            await session.execute(
                delete(AdminSession).where(AdminSession.token_hash == digest)
            )

    async def provision(self, data: Login, *, reset: bool) -> None:
        password = data.password.get_secret_value()
        if len(password) < 12:
            raise AppError("short_password", "Use at least 12 characters.", 422)
        encoded = await to_thread.run_sync(
            PASSWORDS.hash, password, limiter=self.hash_slots
        )
        async with self.transaction() as session:
            # Serialize login and reset without granting UPDATE to the runtime role.
            await session.execute(text("SELECT pg_advisory_xact_lock(74631, 1)"))
            admin = await session.get(Admin, ADMIN_ID)
            if admin is None:
                if reset:
                    raise AppError(
                        "admin_missing", "Create the administrator first.", 404
                    )
                session.add(
                    Admin(id=ADMIN_ID, username=data.username, password_hash=encoded)
                )
            elif reset and admin.username == data.username:
                admin.password_hash = encoded
                await session.execute(
                    delete(AdminSession).where(AdminSession.admin_id == ADMIN_ID)
                )
            else:
                raise AppError(
                    "admin_exists",
                    "An administrator already exists. Use --reset with that username.",
                    409,
                )
