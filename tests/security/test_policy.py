from collections.abc import Callable

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.core.dependencies import PUBLIC_HTTP_ROUTES
from app.core.loops import event_loop
from app.main import create_app


def make_probe(settings: Settings) -> FastAPI:
    app = create_app(settings)

    @app.get("/private-probe")
    async def new_route() -> dict[str, str]:
        return {"state": "authenticated"}

    @app.post("/private-probe")
    async def write_route() -> dict[str, str]:
        return {"state": "authenticated"}

    return app


@pytest.fixture
def probe_app(settings: Settings) -> FastAPI:
    return make_probe(settings)


def test_new_http_routes_authenticate_by_default(
    probe_app: FastAPI,
    oidc: list[str],
    token: Callable[..., str],
) -> None:
    with TestClient(probe_app, backend_options={"loop_factory": event_loop}) as client:
        denied = client.get("/private-probe")
        assert denied.status_code == 401
        assert denied.headers["Cache-Control"] == "no-store"
        assert denied.headers["X-Content-Type-Options"] == "nosniff"
        assert (
            client.get(
                "/private-probe", headers={"Authorization": f"Bearer {token()}"}
            ).status_code
            == 200
        )
        both = [
            ("Authorization", f"Bearer {token()}"),
            ("Authorization", f"Bearer {token()}"),
        ]
        assert client.get("/private-probe", headers=both).status_code == 401
        assert client.get("/health/live").status_code == 200
    assert PUBLIC_HTTP_ROUTES == {("GET", "/health/live"), ("GET", "/health/ready")}


def test_proxy_headers_do_not_change_local_quota(settings: Settings) -> None:
    limited = settings.model_copy(update={"requests_per_minute": 1})
    with TestClient(make_probe(limited)) as client:
        one = client.get("/private-probe", headers={"X-Forwarded-For": "192.0.2.2"})
        two = client.get(
            "/private-probe",
            headers={"X-Forwarded-For": "192.0.2.3", "Forwarded": "for=192.0.2.3"},
        )
    assert one.status_code == 401
    assert two.status_code == 429
    assert 1 <= int(two.headers["retry-after"]) <= 60


def test_content_type_and_host_are_checked(probe_app: FastAPI) -> None:
    with TestClient(probe_app) as client:
        assert client.post("/private-probe", content="body").status_code == 415
        denied = client.options(
            "/private-probe",
            headers={
                "Host": "different.example",
                "Origin": "https://different.example",
                "Access-Control-Request-Method": "GET",
            },
        )
    assert denied.status_code == 400
    assert denied.headers["X-Frame-Options"] == "DENY"


def test_explicit_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APP_ENV", raising=False)
    with pytest.raises(ValidationError, match="Select APP_ENV"):
        Settings(_env_file=None)


def production_config() -> dict[str, object]:
    return {
        "app_env": "production",
        "app_profile": "tasks",
        "docs_enabled": False,
        "trusted_hosts": ["api.example.com"],
        "oidc_issuer": "https://identity.example.com",
        "database_url": "postgresql+psycopg://runtime:synthetic-test-passphrase@db.example.com/product?sslmode=verify-full",
    }


@pytest.mark.parametrize(
    "override",
    [
        {"app_debug": True},
        {"trusted_hosts": ["*.example.com"]},
        {"docs_enabled": True},
        {"oidc_jwks_url": "http://identity.example.com/jwks"},
        {"cors_allowed_origins": ["https://app.example.com/path"]},
        {"database_url": "postgresql+psycopg://runtime@db.example.com/product"},
        {"redis_enabled": True},
        {"graphql_ide": True},
        {"grpc_enabled": True},
    ],
)
def test_production_rejects_insecure_settings(override: dict[str, object]) -> None:
    with pytest.raises(ValidationError) as rejected:
        Settings(_env_file=None, **(production_config() | override))
    assert "synthetic-test-passphrase" not in str(rejected.value)


def test_config_repr_omits_connection_credentials() -> None:
    config = Settings(_env_file=None, **production_config())
    assert config.app_env == "production"
    assert "synthetic-test-passphrase" not in repr(config)
