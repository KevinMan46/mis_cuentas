"""create_ledger"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "pg_ledger_0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "clients",
        sa.Column("first_name", sa.String(length=191), nullable=False),
        sa.Column("last_name", sa.String(length=191), nullable=False),
        sa.Column("phone", sa.String(length=191), nullable=True),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("id > 0", name="clients_positive_id"),
        sa.PrimaryKeyConstraint("id"),
        schema="ledger",
    )
    op.create_table(
        "ledger_admin",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.CheckConstraint("id = 1", name="ledger_admin_singleton"),
        sa.PrimaryKeyConstraint("id"),
        schema="ledger",
    )
    op.create_table(
        "accounts",
        sa.Column("initial_amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("account_desc", sa.String(length=191), nullable=True),
        sa.Column("client_id", sa.BigInteger(), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("id > 0", name="accounts_positive_id"),
        sa.ForeignKeyConstraint(
            ["client_id"],
            ["ledger.clients.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="ledger",
    )
    op.create_index(
        op.f("ix_ledger_accounts_client_id"),
        "accounts",
        ["client_id"],
        unique=False,
        schema="ledger",
    )
    op.create_table(
        "ledger_sessions",
        sa.Column("token_hash", sa.LargeBinary(), nullable=False),
        sa.Column("admin_id", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("octet_length(token_hash) = 32", name="session_hash_size"),
        sa.ForeignKeyConstraint(
            ["admin_id"],
            ["ledger.ledger_admin.id"],
        ),
        sa.PrimaryKeyConstraint("token_hash"),
        schema="ledger",
    )
    op.create_index(
        op.f("ix_ledger_ledger_sessions_admin_id"),
        "ledger_sessions",
        ["admin_id"],
        unique=False,
        schema="ledger",
    )
    op.create_index(
        op.f("ix_ledger_ledger_sessions_expires_at"),
        "ledger_sessions",
        ["expires_at"],
        unique=False,
        schema="ledger",
    )
    op.create_table(
        "inputs",
        sa.Column("input_amount", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("input_desc", sa.String(length=191), nullable=True),
        sa.Column("account_id", sa.BigInteger(), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("id > 0", name="inputs_positive_id"),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["ledger.accounts.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="ledger",
    )
    op.create_index(
        op.f("ix_ledger_inputs_account_id"),
        "inputs",
        ["account_id"],
        unique=False,
        schema="ledger",
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_ledger_inputs_account_id"), table_name="inputs", schema="ledger"
    )
    op.drop_table("inputs", schema="ledger")
    op.drop_index(
        op.f("ix_ledger_ledger_sessions_expires_at"),
        table_name="ledger_sessions",
        schema="ledger",
    )
    op.drop_index(
        op.f("ix_ledger_ledger_sessions_admin_id"),
        table_name="ledger_sessions",
        schema="ledger",
    )
    op.drop_table("ledger_sessions", schema="ledger")
    op.drop_index(
        op.f("ix_ledger_accounts_client_id"), table_name="accounts", schema="ledger"
    )
    op.drop_table("accounts", schema="ledger")
    op.drop_table("ledger_admin", schema="ledger")
    op.drop_table("clients", schema="ledger")
