"""Store the local administrator and revocable sessions."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.mysql import BIGINT, BINARY

revision = "0002_local_admin"
down_revision = "0001_create_ledger"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ledger_admin",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("username", sa.String(64), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.CheckConstraint("id = 1", name="ledger_admin_singleton"),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
    )
    op.create_table(
        "ledger_sessions",
        sa.Column("token_hash", BINARY(32), primary_key=True),
        sa.Column("admin_id", sa.Integer(), nullable=False),
        sa.Column("expires_at", BIGINT(), nullable=False),
        sa.ForeignKeyConstraint(["admin_id"], ["ledger_admin.id"]),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
    )
    op.create_index("ix_ledger_sessions_expires_at", "ledger_sessions", ["expires_at"])


def downgrade() -> None:
    op.drop_table("ledger_sessions")
    op.drop_table("ledger_admin")
