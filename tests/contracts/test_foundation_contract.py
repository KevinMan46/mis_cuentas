from pathlib import Path

import pytest

from app.core.config import Settings
from app.main import create_app

ROOT = Path(__file__).resolve().parents[2]
ENV_KEYS = {
    "APP_ENV": "testing",
    "APP_PROFILE": "tasks",
    "DATABASE_URL": "postgresql+psycopg://owner@db.example/product?sslmode=verify-full",
    "OIDC_ISSUER": "https://identity.example/realms/product",
    "OIDC_AUDIENCE": "product-api",
    "OIDC_JWKS_URL": "https://identity.example/realms/product/keys",
    "GRAPHQL_ENABLED": "true",
    "GRPC_ENABLED": "true",
    "SSE_ENABLED": "true",
    "WEBSOCKET_ENABLED": "true",
    "REDIS_ENABLED": "true",
    "OTEL_ENABLED": "true",
}


def test_deployment_configuration_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    documented = {
        line.removeprefix("# ").split("=", 1)[0]
        for line in example.splitlines()
        if "=" in line
    }
    assert ENV_KEYS.keys() <= documented
    for key, value in ENV_KEYS.items():
        monkeypatch.setenv(key, value)
    settings = Settings(_env_file=None)
    for key, value in ENV_KEYS.items():
        assert getattr(settings, key.lower()) == (True if value == "true" else value)


def test_health_paths_are_stable() -> None:
    app = create_app(Settings(_env_file=None, app_env="testing"))
    paths = app.openapi()["paths"]
    for endpoint in ("/health/live", "/health/ready"):
        assert "200" in paths[endpoint]["get"]["responses"]
        assert not paths[endpoint]["get"].get("security")
