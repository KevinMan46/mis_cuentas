import time
from collections.abc import Callable

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.core.config import Settings
from app.core.errors import AppError
from app.core.runtime import resources


@pytest.mark.parametrize(
    "claim,value",
    [
        ("iss", "https://wrong.example"),
        ("aud", "wrong"),
        ("typ", "ID"),
        ("exp", 1),
        ("nbf", 4102444800),
        ("sub", ""),
        ("sub", "x" * 256),
    ],
)
async def test_rejects_invalid_claims(
    settings: Settings,
    token: Callable[..., str],
    oidc: list[str],
    claim: str,
    value: object,
) -> None:
    arguments = {"subject": value} if claim == "sub" else {claim: value}
    async with resources(settings) as state:
        with pytest.raises(AppError) as failure:
            await state.tokens.bearer(f"Bearer {token(**arguments)}")
    assert failure.value.status == 401


async def test_signature_key_cache_and_permissions(
    settings: Settings,
    token: Callable[..., str],
    oidc: list[str],
) -> None:
    other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    async with resources(settings) as state:
        read_only = await state.tokens.bearer(f"Bearer {token(roles=('task-reader',))}")
        assert read_only.expires_at > time.time()
        assert read_only.permissions == {"tasks:read"}
        assert (await state.tokens.bearer(f"Bearer {token()}")).subject == "owner"
        assert len(oidc) == 2
        for credentials in (
            None,
            "Basic wrong",
            f"Bearer {token(key=other_key)}",
            f"Bearer {token(kid='unknown')}",
            "Bearer malformed",
        ):
            with pytest.raises(AppError) as failure:
                await state.tokens.bearer(credentials)
            assert failure.value.status == 401
        state.tokens.refresh_after = 0
        with pytest.raises(AppError):
            await state.tokens.bearer(f"Bearer {token(kid='rotation')}")
        assert len(oidc) == 4


@pytest.mark.parametrize(
    "claims",
    [
        {"iat": "1700000000"},
        {"exp": True},
        {"roles": [42]},
        {"exp": 4102444800},
    ],
)
async def test_rejects_unexpected_claim_types_and_long_lifetime(
    settings: Settings,
    token: Callable[..., str],
    oidc: list[str],
    claims: dict[str, object],
) -> None:
    if "roles" in claims:
        claims = {"realm_access": {"roles": claims["roles"]}}
    async with resources(settings) as state:
        with pytest.raises(AppError) as denied:
            await state.tokens.bearer(f"Bearer {token(**claims)}")
    assert denied.value.status == 401
