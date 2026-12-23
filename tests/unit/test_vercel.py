import importlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import event
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.core.loops import event_loop
from app.main import create_app

HOST = "backend.example.com"
ORIGIN = "https://angular.example.com"
URL = "postgresql+psycopg://ledger_runtime.ref:synthetic-passphrase@pool.example.com:6543/postgres?sslmode=verify-full"
LOGIN = "/api/v1/auth/login"


@pytest.fixture
def production(monkeypatch: pytest.MonkeyPatch) -> Settings:
    for key in ("MIGRATION_DATABASE_URL", "TRUSTED_HOSTS", "DATABASE_TLS_CA_PEM"):
        monkeypatch.delenv(key, raising=False)
    for key, value in {
        "APP_PROFILE": "ledger",
        "APP_ENV": "production",
        "VERCEL": "1",
        "VERCEL_ENV": "production",
        "VERCEL_URL": HOST,
        "DOCS_ENABLED": "false",
        "DATABASE_MODE": "transaction",
        "DATABASE_URL": URL,
        "DATABASE_TLS_CA": "system",
        "CORS_ALLOWED_ORIGINS": json.dumps([ORIGIN]),
    }.items():
        monkeypatch.setenv(key, value)
    return Settings(_env_file=None)


@pytest.mark.parametrize(
    "override",
    [
        {"database_url": URL.replace("ledger_runtime", "postgres")},
        {"database_url": URL.replace("ledger_runtime", "owner")},
        {"database_url": URL.replace("synthetic-passphrase", "short")},
        {"database_url": URL.replace("verify-full", "disable")},
        {"database_url": URL.replace("6543", "5432")},
        {"database_mode": "session"},
        {"app_env": "local"},
        {"docs_enabled": True},
        {"trusted_hosts": ["*.vercel.app"]},
        {"cors_allowed_origins": ["https://*.vercel.app"]},
        {"cors_allowed_origins": ["http://example.com"]},
        {"app_profile": "tasks"},
        {
            "migration_database_url": URL.replace("6543", "5432").replace(
                "ledger_runtime", "postgres"
            )
        },
        {"database_tls_ca": None},
        {"database_tls_ca": None, "database_tls_ca_pem": "-----BEGIN PRIVATE KEY-----"},
    ],
)
def test_invalid_production_settings(
    production: Settings, override: dict[str, object]
) -> None:
    with pytest.raises(ValidationError) as exc:
        Settings(_env_file=None, **override)
    assert "synthetic-passphrase" not in str(exc.value)
    assert "synthetic-passphrase" not in repr(production)


def test_entrypoint(production: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    def forbid(*args: object, **kwargs: object) -> None:
        pytest.fail("Unexpected connection or migration")

    monkeypatch.setattr("psycopg.AsyncConnection.connect", forbid)
    monkeypatch.setattr("alembic.command.upgrade", forbid)
    monkeypatch.delitem(sys.modules, "asgi", raising=False)
    module = importlib.import_module("asgi")
    app = module.app
    assert isinstance(app, FastAPI) and importlib.import_module("asgi").app is app
    disposed = []
    for _ in range(2):
        with client_for(app) as c:
            state = app.state.runtime
            assert state.settings.migration_database_url is None
            assert isinstance(state.engine.pool, NullPool)
            assert state.engine.sync_engine.hide_parameters
            assert not hasattr(app.state, "tasks")
            event.listen(state.engine.sync_engine, "engine_disposed", disposed.append)
            with ThreadPoolExecutor(max_workers=4) as pool:
                responses = list(pool.map(c.get, ["/health/live"] * 8))
            assert all(r.status_code == 200 for r in responses)
            assert len({r.headers["x-request-id"] for r in responses}) == 8
            assert c.get("/api/v1/clients").status_code == 401
            for path in ("/docs", "/redoc", "/openapi.json"):
                assert c.get(path).status_code == 404
    assert len(disposed) == 2 and disposed[0] is not disposed[1]


def client_for(app: FastAPI) -> TestClient:
    return TestClient(
        app, base_url="https://" + HOST, backend_options={"loop_factory": event_loop}
    )


def test_cors_and_host(production: Settings) -> None:
    with client_for(create_app(production)) as client:
        headers = {
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "authorization, content-type, x-correlation-id, x-request-id",
        }
        response = client.options("/api/v1/clients/1", headers=headers)
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == ORIGIN
        for change in (
            {"Origin": "https://other.vercel.app"},
            {"Access-Control-Request-Method": "PUT"},
        ):
            assert client.options(LOGIN, headers=headers | change).status_code == 400
        assert (
            client.get(
                "/health/live",
                headers={"host": "other.example", "x-forwarded-host": HOST},
            ).status_code
            == 400
        )
        rid, correlation = str(uuid4()), str(uuid4())
        response = client.get(
            "/api/v1/clients",
            headers={
                "Origin": ORIGIN,
                "X-Request-ID": rid,
                "X-Correlation-ID": correlation,
            },
        )
        assert response.status_code == 401
        assert response.headers["x-correlation-id"] == correlation
        assert response.headers["x-request-id"] != rid
        assert response.headers["cache-control"] == "no-store"
        for name in (
            "strict-transport-security",
            "x-frame-options",
            "x-content-type-options",
            "referrer-policy",
            "content-security-policy",
            "permissions-policy",
        ):
            assert len(response.headers.get_list(name)) == 1


def test_login_ip_and_errors(
    production: Settings,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.core.middleware.time",
        SimpleNamespace(monotonic=lambda: 180, perf_counter=time.perf_counter),
    )
    app = create_app(production)
    with client_for(app) as client:
        for i in range(11):
            response = client.post(
                LOGIN,
                headers={
                    "X-Forwarded-For": f"192.0.2.{i}",
                    "X-Vercel-Forwarded-For": "192.0.2.80",
                },
                json={"password": "protected-value"},
            )
            assert response.status_code == (422 if i < 10 else 429)
        assert int(response.headers["retry-after"]) > 0
        assert (
            client.post(
                LOGIN, headers={"X-Vercel-Forwarded-For": "192.0.2.81"}, json={}
            ).status_code
            == 422
        )
        response = client.get(
            "/api/v1/clients/987654321",
            headers={
                "Authorization": "Bearer protected-value",
                "Cookie": "private=protected-value",
            },
        )
        assert response.status_code == 401
    logs = capsys.readouterr().err
    assert (
        "protected-value" not in logs
        and "987654321" not in logs
        and "synthetic-passphrase" not in logs
    )
    assert any(
        json.loads(line).get("route") == "/clients/{client_id}"
        for line in logs.splitlines()
        if line.startswith("{")
    )


def test_public_ca_lifetime(
    production: Settings, signing_key: rsa.RSAPrivateKey
) -> None:
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "Synthetic root")])
    now = datetime.now(UTC)
    ca = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(signing_key.public_key())
        .serial_number(1)
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(signing_key, hashes.SHA256())
    )

    settings = Settings(
        _env_file=None,
        database_tls_ca=None,
        database_tls_ca_pem=ca.public_bytes(serialization.Encoding.PEM).decode("ascii"),
    )
    app = create_app(settings)
    with client_for(app):
        path = Path(app.state.runtime.settings.database_tls_ca)
        assert path.exists()
        if os.name != "nt":
            assert path.stat().st_mode & 0o077 == 0
    assert not path.exists()


def test_database_failure_and_safe_logs(
    production: Settings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from sqlalchemy.exc import OperationalError
    from sqlalchemy.ext.asyncio import AsyncConnection

    async def unavailable(
        self: AsyncConnection, *args: object, **kwargs: object
    ) -> None:
        raise OperationalError("sensitive-query", {}, Exception(URL))

    monkeypatch.setattr(AsyncConnection, "start", unavailable)
    with client_for(create_app(production)) as client:
        assert client.get("/health/live").status_code == 200
        ready = client.get("/health/ready")
        assert ready.status_code == 503
        assert ready.headers["cache-control"] == "no-store"
    output = ready.text + capsys.readouterr().err
    assert all(
        s not in output
        for s in ["sensitive-query", "pool.example.com", "synthetic-passphrase"]
    )


def test_preview_requires_staging(
    production: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VERCEL_ENV", "preview")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
    assert Settings(_env_file=None, app_env="staging").trusted_hosts == [HOST]


def test_vercel_build_metadata_and_examples() -> None:
    import tomllib

    root = Path(__file__).resolve().parents[2]
    config = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf8"))
    assert config["tool"]["vercel"]["entrypoint"] == "asgi:app"
    assert (root / ".env.mis-cuentas.supabase.example").is_file()
    example = (root / ".env.vercel.example").read_text(encoding="utf8")
    assert "MIGRATION_DATABASE_URL" not in example
    assert "sslmode=verify-full" in example


def test_unexpected_failure_redaction(
    production: Settings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    async def fail(*args: object, **kwargs: object) -> None:
        raise RuntimeError("sensitive-query " + URL)

    monkeypatch.setattr("app.modules.health.router.database_ready", fail)
    with client_for(create_app(production)) as client:
        response = client.get("/health/ready")
        assert response.status_code == 500
        assert response.json()["code"] == "internal_error"
        assert response.headers["cache-control"] == "no-store"
    output = response.text + capsys.readouterr().err
    assert "sensitive-query" not in output and URL not in output
