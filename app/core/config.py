import re
from ipaddress import ip_address
from typing import Annotated, Literal
from urllib.parse import SplitResult, urlsplit

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

Environment = Literal[
    "unconfigured", "local", "testing", "development", "staging", "production"
]
UNSAFE_PASSWORDS = {
    "template",
    "password",
    "changeme",
    "replace-me",
    "secret",
    "example",
}


def endpoint(value: str, schemes: set[str]) -> SplitResult:
    if (
        any(character.isspace() or ord(character) < 32 for character in value)
        or "\\" in value
    ):
        raise ValueError("Invalid endpoint URL")
    parsed = urlsplit(value)
    if (
        parsed.scheme not in schemes
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or (parsed.port is not None and parsed.port < 1)
    ):
        raise ValueError("Invalid endpoint URL")
    return parsed


def origin(url: SplitResult) -> tuple[str, str | None, int]:
    return url.scheme, url.hostname, url.port or (443 if url.scheme == "https" else 80)


def concrete_host(host: str, *, production: bool) -> bool:
    if not host or host.endswith(".") or "*" in host:
        return False
    normalized = host.lower()
    if normalized == "localhost" or normalized.endswith(".localhost"):
        return not production
    try:
        addr = ip_address(normalized.strip("[]"))
    except ValueError:
        labels = normalized.split(".")
        return all(
            label
            and len(label) <= 63
            and label[0].isalnum()
            and label[-1].isalnum()
            and all(
                char.isascii() and (char.isalnum() or char == "-") for char in label
            )
            for label in labels
        ) and (not production or len(labels) > 1)
    return not production or not (
        addr.is_loopback or addr.is_unspecified or addr.is_multicast
    )


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        hide_input_in_errors=True,
    )

    vercel: bool = False
    vercel_env: str | None = None
    vercel_url: str | None = None
    app_profile: Literal["ledger", "tasks"] = "ledger"
    migration_database_url: str | None = Field(default=None, repr=False)
    database_mode: Literal["direct", "session", "transaction"] = "direct"
    database_connect_timeout: Annotated[int, Field(ge=2, le=60)] = 5
    database_pool_timeout: Annotated[int, Field(ge=1, le=120)] = 5
    app_name: str = "Python Backend Template"
    app_version: str = "0.1.0"
    app_env: Environment = "unconfigured"
    app_host: str = "127.0.0.1"
    app_port: Annotated[int, Field(ge=1, le=65535)] = 8000
    app_debug: bool = False
    docs_enabled: bool = True
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    database_url: str = Field(
        default="postgresql+psycopg://template:template@127.0.0.1:5432/template",
        repr=False,
    )
    database_pool_size: Annotated[int, Field(ge=1, le=100)] = 2
    database_max_overflow: Annotated[int, Field(ge=0, le=100)] = 0
    database_statement_timeout_ms: Annotated[int, Field(ge=100, le=120000)] = 10000
    database_lock_timeout_ms: Annotated[int, Field(ge=100, le=30000)] = 3000
    database_tls_ca: str | None = None
    database_tls_ca_pem: str | None = Field(default=None, repr=False)
    redis_url: str = Field(default="redis://127.0.0.1:6379/0", repr=False)
    redis_enabled: bool = False
    redis_channel: str = "python-backend-template:tasks:v1"
    cors_allowed_origins: list[str] = []
    oidc_issuer: str = "http://localhost:8080/realms/template"
    oidc_audience: str = "tasks-api"
    oidc_role_permissions: dict[str, set[str]] = {
        "task-reader": {"tasks:read"},
        "task-writer": {"tasks:read", "tasks:write"},
    }
    oidc_jwks_url: str | None = None
    oidc_token_type: str = "Bearer"  # noqa: S105 - access-token claim, not a credential
    oidc_max_token_lifetime_seconds: Annotated[int, Field(ge=60, le=86400)] = 3600
    graphql_enabled: bool = False
    graphql_ide: bool = False
    graphql_introspection: bool = False
    websocket_enabled: bool = False
    websocket_allow_originless: bool = False
    sse_enabled: bool = False
    grpc_enabled: bool = False
    grpc_host: str = "127.0.0.1"
    grpc_port: Annotated[int, Field(ge=1, le=65535)] = 50051
    grpc_cert: str | None = None
    grpc_key: str | None = None
    grpc_client_ca: str | None = None
    otel_enabled: bool = False
    max_body_bytes: Annotated[int, Field(ge=1024, le=1048576)] = 65536
    http_concurrency_limit: Annotated[int, Field(ge=2, le=10000)] = 200
    stream_limit: Annotated[int, Field(ge=1, le=10000)] = 100
    stream_limit_per_ip: Annotated[int, Field(ge=1, le=10000)] = 20
    stream_limit_per_subject: Annotated[int, Field(ge=1, le=10000)] = 8
    stream_max_seconds: Annotated[int, Field(ge=1, le=86400)] = 1800
    requests_per_minute: Annotated[int, Field(ge=1, le=10000)] = 120
    trusted_hosts: list[str] = ["localhost", "127.0.0.1", "backend", "testserver"]

    @property
    def is_ledger(self) -> bool:
        return self.app_profile == "ledger"

    @property
    def administrative_url(self) -> str:
        if self.migration_database_url:
            return self.migration_database_url
        if (
            self.app_env in {"local", "testing"}
            and make_url(self.database_url).host
            in {"localhost", "127.0.0.1", "::1", "db"}
            and self.database_mode != "transaction"
        ):
            return self.database_url
        raise ValueError("Set MIGRATION_DATABASE_URL for administrative operations")

    @model_validator(mode="after")
    def validate_environment(self) -> Settings:
        if self.vercel and self.vercel_env not in {
            "production",
            "preview",
            "development",
        }:
            raise ValueError("Missing or unsupported VERCEL_ENV")
        if self.app_env == "unconfigured":
            raise ValueError("Select APP_ENV explicitly")
        secured = self.app_env not in {"local", "testing"}
        try:
            database = make_url(self.database_url)
            migration = (
                make_url(self.migration_database_url)
                if self.migration_database_url
                else None
            )
        except ArgumentError, ValueError:
            raise ValueError("Invalid PostgreSQL URL") from None
        for url in (database, migration):
            if url is None:
                continue
            if (
                url.drivername != "postgresql+psycopg"
                or not url.host
                or not url.database
                or set(url.query) - {"sslmode", "sslrootcert"}
                or any(not isinstance(v, str) for v in url.query.values())
            ):
                raise ValueError("Invalid PostgreSQL connection settings")
            if (
                secured or url.host not in {"localhost", "127.0.0.1", "::1", "db"}
            ) and url.query.get("sslmode") != "verify-full":
                raise ValueError("PostgreSQL requires verified TLS")
        if self.database_tls_ca and "sslrootcert" in database.query:
            raise ValueError("Choose one source of PostgreSQL CA certificates")
        if self.database_tls_ca_pem is not None:
            if (
                self.database_tls_ca
                or "sslrootcert" in database.query
                or not re.fullmatch(
                    r"(?:\s*-----BEGIN CERTIFICATE-----[A-Za-z0-9+/=\s]+-----END CERTIFICATE-----\s*)+",
                    self.database_tls_ca_pem,
                )
            ):
                raise ValueError("Provide only a public PostgreSQL CA bundle")
        if self.vercel_env in {"production", "preview"}:
            expected = "production" if self.vercel_env == "production" else "staging"
            if (
                self.app_env != expected
                or not self.is_ledger
                or migration
                or self.database_mode != "transaction"
                or database.port != 6543
                or not re.fullmatch(
                    r"ledger_runtime\.[a-z0-9]+", database.username or ""
                )
                or not concrete_host(database.host or "", production=True)
                or not (self.database_tls_ca or self.database_tls_ca_pem)
            ):
                raise ValueError("Invalid Vercel ledger configuration")
            if "trusted_hosts" not in self.model_fields_set and self.vercel_url:
                self.trusted_hosts = [self.vercel_url]
        if migration and (
            migration.port == 6543
            or (
                secured
                and (migration.username or "").split(".")[0]
                == (database.username or "").split(".")[0]
            )
        ):
            raise ValueError(
                "Use a separate migration role and direct or session connection"
            )
        if database.port == 6543 and self.database_mode != "transaction":
            raise ValueError("Use transaction mode for port 6543")
        if self.is_ledger and any(
            (
                self.graphql_enabled,
                self.websocket_enabled,
                self.sse_enabled,
                self.grpc_enabled,
                self.redis_enabled,
            )
        ):
            raise ValueError("Ledger only supports REST")

        production = self.app_env in {"staging", "production"}
        schemes = {"https"} if secured else {"https", "http"}
        if not self.is_ledger:
            try:
                endpoint(self.oidc_issuer, schemes)
                if self.oidc_jwks_url is not None:
                    endpoint(self.oidc_jwks_url, schemes)
            except ValueError:
                raise ValueError(
                    "Invalid OIDC endpoint; HTTPS is required outside local and testing"
                ) from None
            if not self.oidc_audience.strip() or not self.oidc_token_type.strip():
                raise ValueError(
                    "Explicit OIDC audience and access-token type are required"
                )
        if secured and (
            self.app_debug or self.graphql_ide or self.graphql_introspection
        ):
            raise ValueError(
                "Debug and GraphQL development features require local or testing"
            )
        if production:
            password = (database.password or "").strip()
            if (
                self.docs_enabled
                or not self.trusted_hosts
                or any(
                    not concrete_host(host, production=True)
                    for host in self.trusted_hosts
                )
            ):
                raise ValueError(
                    "Disable docs and supply secure database and host settings"
                )
            if (
                not database.username
                or database.username.lower().split(".")[0]
                in {"postgres", "template", "root", "supabase_admin"}
                or (
                    self.is_ledger
                    and database.username.split(".")[0] != "ledger_runtime"
                )
                or not database.host
                or not database.database
                or len(password) < 12
                or password.lower() in UNSAFE_PASSWORDS
                or any(c in password for c in "<>{}")
            ):
                raise ValueError(
                    "Production database requires an explicit runtime role, credential and verified TLS"
                )
            if self.redis_enabled:
                redis = urlsplit(self.redis_url)
                redis_password = (redis.password or "").strip()
                if (
                    redis.scheme != "rediss"
                    or not redis.hostname
                    or not redis.username
                    or len(redis_password) < 12
                    or redis_password.lower() in UNSAFE_PASSWORDS
                    or redis.query
                    or redis.fragment
                    or not self.redis_channel.strip()
                    or self.redis_channel
                    == type(self).model_fields["redis_channel"].default
                ):
                    raise ValueError(
                        "Production Redis requires TLS, ACL credentials and an explicit channel"
                    )
        if not self.trusted_hosts or any(
            not concrete_host(host, production=production)
            for host in self.trusted_hosts
        ):
            raise ValueError("Configure explicit trusted hosts")
        for value in self.cors_allowed_origins:
            try:
                parsed = endpoint(value, schemes)
                if parsed.path or not concrete_host(
                    parsed.hostname or "", production=production
                ):
                    raise ValueError
            except ValueError:
                raise ValueError("Configure explicit CORS origins") from None
        if (
            self.graphql_ide or self.graphql_introspection
        ) and not self.graphql_enabled:
            raise ValueError("GraphQL tools require GRAPHQL_ENABLED")
        if bool(self.grpc_cert) != bool(self.grpc_key) or (
            self.grpc_client_ca and not self.grpc_cert
        ):
            raise ValueError(
                "Configure a certificate and key before enabling gRPC TLS or mTLS"
            )
        if self.grpc_enabled and secured and not self.grpc_cert:
            raise ValueError("gRPC TLS is required outside local and testing")
        return self
