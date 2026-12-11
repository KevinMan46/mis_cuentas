import asyncio
import json
from collections.abc import Callable

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import MAX_PROVIDER_BYTES, TokenVerifier


def published(key: rsa.RSAPrivateKey, kid: str) -> dict[str, object]:
    return {
        **json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key())),
        "kid": kid,
        "use": "sig",
    }


async def test_single_refresh_under_concurrency_and_key_rotation(
    settings: Settings,
    signing_key: rsa.RSAPrivateKey,
    token: Callable[..., str],
) -> None:
    rotated = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    keys = [published(signing_key, "test-key")]
    fetches = 0

    async def respond(request: httpx.Request) -> httpx.Response:
        nonlocal fetches
        if request.url.path.endswith("openid-configuration"):
            return httpx.Response(
                200,
                json={
                    "issuer": settings.oidc_issuer,
                    "jwks_uri": f"{settings.oidc_issuer}/jwks",
                },
            )
        fetches += 1
        await asyncio.sleep(0)
        return httpx.Response(200, json={"keys": keys})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        verifier = TokenVerifier(settings, client)
        first = f"Bearer {token()}"
        await asyncio.gather(*(verifier.bearer(first) for _ in range(12)))
        assert fetches == 1
        keys[:] = [published(rotated, "rotated")]
        verifier.refresh_after = 0
        assert (
            await verifier.bearer(f"Bearer {token(key=rotated, kid='rotated')}")
        ).subject == "owner"
        assert fetches == 2
        with pytest.raises(AppError):
            await verifier.bearer(first)
        assert fetches == 2

        verifier.expires_at = verifier.refresh_after = 0
        keys.clear()
        with pytest.raises(AppError):
            await verifier.bearer(f"Bearer {token(key=rotated, kid='rotated')}")


@pytest.mark.parametrize(
    "mode", ["foreign", "unavailable", "redirect", "oversized", "duplicated", "weak"]
)
async def test_rejects_invalid_provider_responses(
    settings: Settings,
    signing_key: rsa.RSAPrivateKey,
    token: Callable[..., str],
    mode: str,
) -> None:
    seen = []
    key = published(signing_key, "test-key")

    def respond(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.host)
        if request.url.path.endswith("openid-configuration"):
            if mode == "unavailable":
                return httpx.Response(503)
            return httpx.Response(
                200,
                json={
                    "issuer": settings.oidc_issuer,
                    "jwks_uri": "https://different.example/jwks"
                    if mode == "foreign"
                    else f"{settings.oidc_issuer}/jwks",
                },
            )
        if mode == "redirect":
            return httpx.Response(
                302, headers={"Location": "https://different.example/jwks"}
            )
        if mode == "oversized":
            return httpx.Response(
                200,
                headers={"Content-Type": "application/json"},
                content=b" " * (MAX_PROVIDER_BYTES + 1),
            )
        if mode == "weak":
            weak = rsa.generate_private_key(public_exponent=65537, key_size=1024)  # noqa: S505 - intentionally weak test fixture
            return httpx.Response(200, json={"keys": [published(weak, "test-key")]})
        return httpx.Response(200, json={"keys": [key, key]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        verifier = TokenVerifier(settings, client)
        with pytest.raises(AppError) as rejected:
            await verifier.bearer(f"Bearer {token()}")
        assert rejected.value.status == 401
    assert set(seen) == {"issuer.example"}
    if mode in {"foreign", "unavailable"}:
        assert len(seen) == 1


async def test_uses_explicit_cross_origin_jwks(
    settings: Settings,
    signing_key: rsa.RSAPrivateKey,
    token: Callable[..., str],
) -> None:
    url = "https://keys.example/jwks"
    configured = settings.model_copy(update={"oidc_jwks_url": url})

    def respond(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == url
        return httpx.Response(200, json={"keys": [published(signing_key, "test-key")]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        assert (
            await TokenVerifier(configured, client).bearer(f"Bearer {token()}")
        ).subject == "owner"
