"""Create the three ledger tables, or adopt the compatible Laravel schema."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.mysql import BIGINT, TIMESTAMP, VARCHAR

revision = "0001_create_ledger"
down_revision = None
branch_labels = None
depends_on = None


def timestamps() -> tuple[sa.Column[object], sa.Column[object]]:
    return (
        sa.Column("created_at", TIMESTAMP(), nullable=True),
        sa.Column("updated_at", TIMESTAMP(), nullable=True),
    )


def verify_laravel_tables() -> None:
    inspector = sa.inspect(op.get_bind())
    existing = set(inspector.get_table_names())
    for table, labels, amount, precision, foreign_key, parent in (
        ("clients", ("first_name", "last_name", "phone"), None, None, None, None),
        ("accounts", ("account_desc",), "initial_amount", 10, "client_id", "clients"),
        ("inputs", ("input_desc",), "input_amount", 8, "account_id", "accounts"),
    ):
        if table not in existing:
            continue
        columns = {column["name"]: column for column in inspector.get_columns(table)}
        identifier = columns.get("id")
        options = inspector.get_table_options(table)
        if (
            not identifier
            or not isinstance(identifier["type"], BIGINT)
            or not identifier.get("autoincrement")
            or inspector.get_pk_constraint(table)["constrained_columns"] != ["id"]
            or options.get("mysql_engine") != "InnoDB"
        ):
            raise RuntimeError(f"Incompatible ledger table: {table}.")
        for label in labels:
            kind = columns[label]["type"] if label in columns else None
            if not isinstance(kind, VARCHAR) or (kind.length or 0) < 191:
                raise RuntimeError(f"Incompatible ledger column: {table}.{label}.")
        for column in ("created_at", "updated_at"):
            if column not in columns or not isinstance(
                columns[column]["type"], TIMESTAMP
            ):
                raise RuntimeError(f"Incompatible ledger column: {table}.{column}.")
        if amount:
            kind = columns[amount]["type"] if amount in columns else None
            if (
                not isinstance(kind, sa.Numeric)
                or kind.precision != precision
                or kind.scale != 2
                or getattr(kind, "unsigned", False)
                or columns[amount]["nullable"]
            ):
                raise RuntimeError(f"Incompatible ledger column: {table}.{amount}.")
        if foreign_key and (
            foreign_key not in columns
            or columns[foreign_key]["nullable"]
            or not any(
                key["constrained_columns"] == [foreign_key]
                and key["referred_table"] == parent
                and key["referred_columns"] == ["id"]
                and key["referred_schema"] in {None, inspector.default_schema_name}
                for key in inspector.get_foreign_keys(table)
            )
        ):
            raise RuntimeError(f"Incompatible ledger relation: {table}.{foreign_key}.")


def upgrade() -> None:
    if not op.get_context().as_sql:
        verify_laravel_tables()
    op.create_table(
        "clients",
        sa.Column("id", BIGINT(unsigned=True), primary_key=True),
        sa.Column("first_name", sa.String(191), nullable=False),
        sa.Column("last_name", sa.String(191), nullable=False),
        sa.Column("phone", sa.String(191)),
        *timestamps(),
        if_not_exists=True,
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
    )
    op.create_table(
        "accounts",
        sa.Column("id", BIGINT(unsigned=True), primary_key=True),
        sa.Column("initial_amount", sa.Numeric(10, 2), nullable=False),
        sa.Column("account_desc", sa.String(191)),
        sa.Column("client_id", BIGINT(unsigned=True), nullable=False),
        *timestamps(),
        sa.ForeignKeyConstraint(
            ["client_id"], ["clients.id"], name="accounts_client_id_foreign"
        ),
        if_not_exists=True,
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
    )
    op.create_table(
        "inputs",
        sa.Column("id", BIGINT(unsigned=True), primary_key=True),
        sa.Column("input_amount", sa.Numeric(8, 2), nullable=False),
        sa.Column("input_desc", sa.String(191)),
        sa.Column("account_id", BIGINT(unsigned=True), nullable=False),
        *timestamps(),
        sa.ForeignKeyConstraint(
            ["account_id"], ["accounts.id"], name="inputs_account_id_foreign"
        ),
        if_not_exists=True,
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
    )


def downgrade() -> None:
    raise RuntimeError(
        "Restore the database backup to roll back adopted ledger tables."
    )
