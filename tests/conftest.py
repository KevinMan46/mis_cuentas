import json
import os
import time
from collections.abc import Callable

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy.engine import make_url

from app.core.config import Settings
from app.core.loops import event_loop

ISSUER = "https://issuer.example"
TOKEN_URL = f"{ISSUER}/jwks"
Token = Callable[..., str]


def pytest_asyncio_loop_factories() -> dict[str, Callable[..., object]]:
    return {"backend": event_loop}


def isolated_url(value: str, name: str) -> str:
    url = make_url(value)
    if (
        url.drivername != "postgresql+psycopg"
        or url.host != "127.0.0.1"
        or url.database != name
        or url.query
        or os.environ.get("PGHOSTADDR")
        or os.environ.get("PGSERVICE")
        or not url.username
        or os.environ.get("APP_ENV", "testing") != "testing"
    ):
        raise ValueError("Tests require an isolated local PostgreSQL test database")
    return value


@pytest.fixture
def database_url() -> str:
    value = os.environ.get("TEST_DATABASE_URL")
    if not value:
        pytest.skip("Set TEST_DATABASE_URL to a migrated PostgreSQL test database")
    return isolated_url(value, "tasks_test")


@pytest.fixture(scope="session")
def signing_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def token(signing_key: rsa.RSAPrivateKey) -> Token:
    def issue(
        subject: str = "owner",
        roles: tuple[str, ...] = ("task-writer",),
        *,
        key: rsa.RSAPrivateKey | None = None,
        kid: str = "test-key",
        **claims: object,
    ) -> str:
        now = int(time.time())
        return jwt.encode(
            {
                "iss": ISSUER,
                "aud": "tasks-api",
                "sub": subject,
                "iat": now,
                "exp": now + 120,
                "typ": "Bearer",
                "realm_access": {"roles": roles},
                **claims,
            },
            key or signing_key,
            algorithm="RS256",
            headers={"kid": kid},
        )

    return issue


@pytest.fixture
def oidc(monkeypatch: pytest.MonkeyPatch, signing_key: rsa.RSAPrivateKey) -> list[str]:
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(signing_key.public_key()))
    jwk.update(kid="test-key", alg="RS256", use="sig")
    requests: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(str(request.url))
        if str(request.url) == f"{ISSUER}/.well-known/openid-configuration":
            return httpx.Response(200, json={"issuer": ISSUER, "jwks_uri": TOKEN_URL})
        if str(request.url) == TOKEN_URL:
            return httpx.Response(200, json={"keys": [jwk]})
        return httpx.Response(404)

    monkeypatch.setattr(
        "app.core.runtime.create_http_client",
        lambda: httpx.AsyncClient(transport=httpx.MockTransport(respond)),
    )
    return requests


@pytest.fixture
def settings() -> Settings:
    return Settings(
        _env_file=None, app_profile="tasks", app_env="testing", oidc_issuer=ISSUER
    )
