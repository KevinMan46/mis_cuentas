import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.core.loops import event_loop
from app.integrations.http import get_with_retry
from app.main import create_app


def test_production_settings_are_validated() -> None:
    with pytest.raises(ValidationError, match="HTTPS"):
        Settings(
            _env_file=None,
            app_profile="tasks",
            database_url="postgresql+psycopg://runtime@db.example/test?sslmode=verify-full",
            app_env="production",
        )
    with pytest.raises(ValidationError, match="Disable docs"):
        Settings(
            _env_file=None,
            app_profile="tasks",
            database_url="postgresql+psycopg://runtime@db.example/test?sslmode=verify-full",
            app_env="production",
            oidc_issuer="https://issuer.example",
        )
    with pytest.raises(ValidationError, match="gRPC TLS"):
        Settings(
            _env_file=None,
            app_profile="tasks",
            database_url="postgresql+psycopg://runtime@db.example/test?sslmode=verify-full",
            app_env="development",
            oidc_issuer="https://issuer.example",
            grpc_enabled=True,
        )
    with pytest.raises(ValidationError, match="CORS"):
        Settings(
            _env_file=None,
            app_profile="tasks",
            database_url="postgresql+psycopg://runtime@db.example/test?sslmode=verify-full",
            app_env="testing",
            cors_allowed_origins=["*"],
        )


def test_health_docs_and_optional_routes(settings: Settings) -> None:
    with TestClient(
        create_app(settings), backend_options={"loop_factory": event_loop}
    ) as client:
        assert client.get("/health/live").json() == {"status": "ok"}
        assert client.get("/docs").status_code == 200
        assert client.get("/graphql").status_code == 404
        assert (
            client.get("/health/live", headers={"host": "invalid.example"}).status_code
            == 400
        )
    with TestClient(
        create_app(settings.model_copy(update={"docs_enabled": False}))
    ) as client:
        assert client.get("/docs").status_code == 404


def test_rate_size_and_correlation(settings: Settings) -> None:
    settings = settings.model_copy(
        update={"requests_per_minute": 1, "max_body_bytes": 1024}
    )
    correlation = "a4ad07ae-1c27-477a-b0c8-a7a111393c3e"
    with TestClient(create_app(settings)) as client:
        response = client.post(
            "/api/v1/tasks",
            content=b"x" * 1025,
            headers={"x-correlation-id": correlation},
        )
        assert response.status_code == 413
        assert response.headers["x-correlation-id"] == correlation
        assert response.headers["x-request-id"] == response.json()["request_id"]
        assert response.headers["x-content-type-options"] == "nosniff"
        assert client.get("/api/v1/tasks").status_code == 429
        assert client.get("/health/live").status_code == 200


async def test_safe_http_retry() -> None:
    attempts = 0

    def respond(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise httpx.ConnectError("temporary", request=request)
        return httpx.Response(503)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        with pytest.raises(httpx.HTTPStatusError):
            await get_with_retry(client, "https://provider.example")
    assert attempts == 2
