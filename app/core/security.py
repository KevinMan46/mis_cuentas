import asyncio
import json
import logging
import re
import time

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
from jwt import PyJWK, PyJWTError
from jwt.utils import base64url_decode

from app.core.config import Settings, endpoint, origin
from app.core.errors import AppError, unauthorized
from app.core.principal import Principal as Principal

logger = logging.getLogger(__name__)
KID = re.compile(r"[!-~]{1,128}")
MAX_PROVIDER_BYTES = 65536
MAX_PROVIDER_KEYS = 32


def unique_fields(items: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(items)
    if len(fields) != len(items):
        raise ValueError("Duplicate JSON member")
    return fields


def json_object(data: bytes) -> dict[str, object]:
    value = json.loads(data, object_pairs_hook=unique_fields)
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object")
    return value


class TokenVerifier:
    def __init__(self, settings: Settings, http: httpx.AsyncClient) -> None:
        self.settings = settings
        self.http = http
        self.jwks_url = settings.oidc_jwks_url
        self.keys: dict[str, PyJWK] = {}
        self.lock = asyncio.Lock()
        self.refresh_after = 0.0
        self.expires_at = 0.0

    async def fetch_document(self, url: str) -> dict[str, object]:
        async with self.http.stream(
            "GET",
            url,
            headers={"Accept": "application/json", "Accept-Encoding": "identity"},
            follow_redirects=False,
        ) as response:
            response.raise_for_status()
            kind = (
                response.headers.get("content-type", "")
                .split(";", 1)[0]
                .strip()
                .lower()
            )
            if kind != "application/json" and not kind.endswith("+json"):
                raise ValueError("Invalid provider content type")
            if (
                response.headers.get("content-encoding", "identity").lower()
                != "identity"
            ):
                raise ValueError("Compressed provider documents are disabled")
            size = response.headers.get("content-length")
            if size is not None and not 0 <= int(size) <= MAX_PROVIDER_BYTES:
                raise ValueError("Provider document exceeds size limit")
            data = bytearray()
            async for chunk in response.aiter_bytes(chunk_size=4096):
                if len(data) + len(chunk) > MAX_PROVIDER_BYTES:
                    raise ValueError("Provider document exceeds size limit")
                data.extend(chunk)
        return json_object(bytes(data))

    async def refresh(self) -> None:
        issuer = self.settings.oidc_issuer
        url = self.settings.oidc_jwks_url
        if url is None:
            metadata = await self.fetch_document(
                f"{issuer.rstrip('/')}/.well-known/openid-configuration"
            )
            candidate = metadata.get("jwks_uri")
            if metadata.get("issuer") != issuer or not isinstance(candidate, str):
                raise ValueError("Invalid OIDC discovery document")
            schemes = (
                {"http", "https"}
                if self.settings.app_env in {"local", "testing"}
                else {"https"}
            )
            if origin(endpoint(candidate, schemes)) != origin(
                endpoint(issuer, schemes)
            ):
                raise ValueError(
                    "Cross-origin JWKS requires an operator-configured endpoint"
                )
            url = candidate

        raw_keys = (await self.fetch_document(url)).get("keys")
        if (
            not isinstance(raw_keys, list)
            or not 1 <= len(raw_keys) <= MAX_PROVIDER_KEYS
        ):
            raise ValueError("Invalid JWKS key count")
        keys: dict[str, PyJWK] = {}
        seen: set[str] = set()
        for raw in raw_keys:
            if not isinstance(raw, dict):
                raise ValueError("Invalid JWK")
            kid = raw.get("kid")
            if not isinstance(kid, str) or KID.fullmatch(kid) is None or kid in seen:
                raise ValueError("Invalid or duplicated JWK identifier")
            seen.add(kid)
            if (
                raw.get("kty") != "RSA"
                or raw.get("use") not in ("sig", None)
                or raw.get("alg") not in ("RS256", None)
            ):
                continue
            if raw.get("key_ops") not in (["verify"], None) or "d" in raw:
                raise ValueError("JWK must represent a public verification key")
            key = PyJWK.from_dict(raw, algorithm="RS256")
            if (
                not isinstance(key.key, RSAPublicKey)
                or not 2048 <= key.key.key_size <= 8192
            ):
                raise ValueError("Unsupported RSA key size")
            keys[kid] = key
        if not keys:
            raise ValueError("No suitable verification key")
        self.keys = keys
        self.jwks_url = url
        self.expires_at = time.monotonic() + 300

    async def signing_key(self, kid: str) -> PyJWK:
        async with asyncio.timeout(4), self.lock:
            now = time.monotonic()
            key = self.keys.get(kid) if now < self.expires_at else None
            if key is None and now >= self.refresh_after:
                self.refresh_after = now + 10
                try:
                    await self.refresh()
                except (
                    PyJWTError,
                    ValueError,
                    TypeError,
                    RecursionError,
                    httpx.HTTPError,
                ):
                    logger.warning("oidc_refresh_failed")
                    raise unauthorized() from None
                key = self.keys.get(kid)
            if key is None:
                raise unauthorized()
            return key

    async def bearer(self, authorization: str | None) -> Principal:
        scheme, _, token = (authorization or "").partition(" ")
        try:
            if (
                scheme.lower() != "bearer"
                or not token
                or len(token) > 8192
                or not token.isascii()
            ):
                raise unauthorized()
            encoded_header, encoded_claims, _signature = token.split(".")
            header = json_object(base64url_decode(encoded_header.encode("ascii")))
            payload = json_object(base64url_decode(encoded_claims.encode("ascii")))
            kid = header.get("kid")
            if (
                header.get("alg") != "RS256"
                or not isinstance(kid, str)
                or KID.fullmatch(kid) is None
                or header.keys() & {"jku", "x5u", "jwk", "crit"}
            ):
                raise unauthorized()
            for name in ("iat", "exp", "nbf"):
                if (name != "nbf" or name in payload) and type(
                    payload.get(name)
                ) is not int:
                    raise unauthorized()
            key = await self.signing_key(kid)
            claims = jwt.decode(
                token,
                key.key,
                algorithms=["RS256"],
                issuer=self.settings.oidc_issuer,
                audience=self.settings.oidc_audience,
                options={"require": ["exp", "iat", "iss", "aud", "sub"]},
            )
            lifetime = claims["exp"] - claims["iat"]
            subject = claims["sub"]
            if (
                claims.get("typ") != self.settings.oidc_token_type
                or not 0 < lifetime <= self.settings.oidc_max_token_lifetime_seconds
                or not isinstance(subject, str)
                or not 1 <= len(subject) <= 255
                or subject.strip() != subject
                or not subject.isprintable()
            ):
                raise unauthorized()
            realm = claims.get("realm_access")
            if "realm_access" in claims and not isinstance(realm, dict):
                raise unauthorized()
            raw_roles = (
                realm.get("roles", [])
                if isinstance(realm, dict)
                else claims.get("roles", [])
            )
            if (
                not isinstance(raw_roles, list)
                or len(raw_roles) > 128
                or any(
                    not isinstance(role, str) or not 1 <= len(role) <= 128
                    for role in raw_roles
                )
            ):
                raise unauthorized()
            roles = frozenset(raw_roles)
            permissions = frozenset(
                permission
                for role in roles
                for permission in self.settings.oidc_role_permissions.get(role, set())
            )
            return Principal(subject, roles, permissions, claims["exp"])
        except (
            PyJWTError,
            ValueError,
            TypeError,
            RecursionError,
            httpx.HTTPError,
            TimeoutError,
            AppError,
        ):
            logger.info("access_token_rejected")
            raise unauthorized() from None
