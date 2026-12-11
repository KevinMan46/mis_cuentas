from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String
from sqlalchemy.dialects.mysql import BIGINT, BINARY, TIMESTAMP
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class LedgerBase(DeclarativeBase):
    pass


def utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


class Record:
    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True)
    created_at: Mapped[datetime | None] = mapped_column(TIMESTAMP, default=utc_now)
    updated_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP, default=utc_now, onupdate=utc_now
    )


class Client(Record, LedgerBase):
    __tablename__ = "clients"

    first_name: Mapped[str | None] = mapped_column(String(191), nullable=False)
    last_name: Mapped[str | None] = mapped_column(String(191), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(191))


class Account(Record, LedgerBase):
    __tablename__ = "accounts"

    initial_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    account_desc: Mapped[str | None] = mapped_column(String(191))
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))


class Input(Record, LedgerBase):
    __tablename__ = "inputs"

    input_amount: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    input_desc: Mapped[str | None] = mapped_column(String(191))
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))


class Admin(LedgerBase):
    __tablename__ = "ledger_admin"
    __table_args__ = (CheckConstraint("id = 1", name="ledger_admin_singleton"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    username: Mapped[str] = mapped_column(String(64))
    password_hash: Mapped[str] = mapped_column(String(255))


class AdminSession(LedgerBase):
    __tablename__ = "ledger_sessions"

    token_hash: Mapped[bytes] = mapped_column(BINARY(32), primary_key=True)
    admin_id: Mapped[int] = mapped_column(ForeignKey("ledger_admin.id"))
    expires_at: Mapped[int] = mapped_column(BIGINT, index=True)
