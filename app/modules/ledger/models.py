from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    LargeBinary,
    MetaData,
    Numeric,
    String,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class LedgerBase(DeclarativeBase):
    metadata = MetaData(schema="ledger")


def utc_now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


class Record:
    id: Mapped[int] = mapped_column(
        BigInteger, Identity(always=False), primary_key=True
    )
    created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class Client(Record, LedgerBase):
    __tablename__ = "clients"
    __table_args__ = (CheckConstraint("id > 0", name="clients_positive_id"),)

    first_name: Mapped[str | None] = mapped_column(String(191), nullable=False)
    last_name: Mapped[str | None] = mapped_column(String(191), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(191))


class Account(Record, LedgerBase):
    __tablename__ = "accounts"
    __table_args__ = (CheckConstraint("id > 0", name="accounts_positive_id"),)

    initial_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    account_desc: Mapped[str | None] = mapped_column(String(191))
    client_id: Mapped[int] = mapped_column(ForeignKey("ledger.clients.id"), index=True)


class Input(Record, LedgerBase):
    __tablename__ = "inputs"
    __table_args__ = (CheckConstraint("id > 0", name="inputs_positive_id"),)

    input_amount: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    input_desc: Mapped[str | None] = mapped_column(String(191))
    account_id: Mapped[int] = mapped_column(
        ForeignKey("ledger.accounts.id"), index=True
    )


class Admin(LedgerBase):
    __tablename__ = "ledger_admin"
    __table_args__ = (CheckConstraint("id = 1", name="ledger_admin_singleton"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    username: Mapped[str] = mapped_column(String(64))
    password_hash: Mapped[str] = mapped_column(String(255))


class AdminSession(LedgerBase):
    __tablename__ = "ledger_sessions"
    __table_args__ = (
        CheckConstraint("octet_length(token_hash) = 32", name="session_hash_size"),
    )

    token_hash: Mapped[bytes] = mapped_column(LargeBinary, primary_key=True)
    admin_id: Mapped[int] = mapped_column(
        ForeignKey("ledger.ledger_admin.id"), index=True
    )
    expires_at: Mapped[int] = mapped_column(BigInteger, index=True)
