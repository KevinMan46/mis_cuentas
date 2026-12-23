import asyncio

from alembic import context
from sqlalchemy.engine import Connection

from app.core.config import Settings
from app.core.database import Base, create_engine
from app.core.loops import event_loop
from app.modules.ledger.models import LedgerBase
from app.modules.tasks.models import Task

assert Task.metadata is Base.metadata  # noqa: S101 - verify model registration
settings = Settings()
ledger = context.config.config_ini_section == "ledger"
if ledger != settings.is_ledger:
    raise RuntimeError(
        "Match APP_PROFILE to the Alembic section (use --name ledger for ledger)."
    )
metadata = LedgerBase.metadata if ledger else Base.metadata
version_table = "ledger_alembic_version" if ledger else "alembic_version"


def include_name(name: str | None, type_: str, parent_names: object) -> bool:
    if not ledger:
        return True
    if type_ == "schema":
        return name == "ledger"
    return type_ != "table" or f"ledger.{name}" in metadata.tables


def migrate(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=metadata,
        compare_type=True,
        version_table=version_table,
        version_table_schema="ledger" if ledger else None,
        include_schemas=ledger,
        include_name=include_name,
    )
    with context.begin_transaction():
        if ledger:
            context.execute("CREATE SCHEMA IF NOT EXISTS ledger")
        context.run_migrations()


async def online() -> None:
    engine = create_engine(settings, administrative=True)
    try:
        async with engine.connect() as connection:
            await connection.run_sync(migrate)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    context.configure(
        url=settings.administrative_url,
        target_metadata=metadata,
        literal_binds=True,
        version_table=version_table,
        version_table_schema="ledger" if ledger else None,
        include_schemas=ledger,
    )
    with context.begin_transaction():
        if ledger:
            context.execute("CREATE SCHEMA IF NOT EXISTS ledger")
        context.run_migrations()
else:
    asyncio.run(online(), loop_factory=event_loop)
