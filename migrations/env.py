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
if ledger != settings.uses_mariadb:
    raise RuntimeError(
        "Use alembic --name ledger for MariaDB and alembic for PostgreSQL."
    )
metadata = LedgerBase.metadata if ledger else Base.metadata
version_table = "ledger_alembic_version" if ledger else "alembic_version"


def include_name(name: str | None, type_: str, parent_names: object) -> bool:
    return not ledger or type_ != "table" or name in metadata.tables


def migrate(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=metadata,
        compare_type=True,
        version_table=version_table,
        include_name=include_name,
    )
    with context.begin_transaction():
        context.run_migrations()


async def online() -> None:
    engine = create_engine(settings)
    try:
        async with engine.connect() as connection:
            await connection.run_sync(migrate)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    context.configure(
        url=settings.database_url,
        target_metadata=metadata,
        literal_binds=True,
        version_table=version_table,
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(online(), loop_factory=event_loop)
