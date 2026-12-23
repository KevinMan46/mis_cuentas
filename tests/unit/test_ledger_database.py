import pytest
from pydantic import ValidationError
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.core.database import create_engine
from tests.conftest import isolated_url


@pytest.mark.parametrize("mode,port", [("session", 5432), ("transaction", 6543)])
def test_poolers(mode: str, port: int) -> None:
    url = f"postgresql+psycopg://ledger_runtime.ref:synthetic-passphrase@db.example:{port}/postgres?sslmode=verify-full"
    admin = "postgresql+psycopg://postgres.ref:migration-passphrase@db.example:5432/postgres?sslmode=verify-full"
    settings = Settings(
        _env_file=None,
        app_profile="ledger",
        app_env="production",
        docs_enabled=False,
        trusted_hosts=["api.example.com"],
        database_url=url,
        database_mode=mode,
        migration_database_url=admin,
    )
    assert isinstance(create_engine(settings).pool, NullPool) == (mode == "transaction")
    assert create_engine(settings, administrative=True).url.username == "postgres.ref"
    assert "passphrase" not in repr(settings)
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="production",
            app_profile="ledger",
            docs_enabled=False,
            trusted_hosts=["api.example.com"],
            database_url=admin,
        )


@pytest.mark.parametrize(
    "target",
    [
        "db.example/ledger_test",
        "127.0.0.1/postgres",
        "127.0.0.1/ledger_test?host=remote",
    ],
)
def test_reject_unsafe_database(target: str) -> None:
    with pytest.raises(ValueError):
        isolated_url(f"postgresql+psycopg://user@{target}", "ledger_test")
