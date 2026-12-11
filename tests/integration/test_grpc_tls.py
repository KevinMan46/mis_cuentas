import asyncio
import socket
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from app.core.config import Settings
from app.core.runtime import resources
from app.task_adapters import task_resources


def key_pem(key: rsa.RSAPrivateKey) -> bytes:
    return key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )


@pytest.fixture
def credentials(
    tmp_path: Path, signing_key: rsa.RSAPrivateKey
) -> tuple[Path, Path, Path, bytes, bytes]:
    root = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Test CA")])
    now = datetime.now(UTC)

    def certificate(name: str, key: rsa.RSAPrivateKey) -> x509.CertificateBuilder:
        return (
            x509.CertificateBuilder()
            .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)]))
            .issuer_name(root)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=1))
            .not_valid_after(now + timedelta(minutes=5))
        )

    def sign(builder: x509.CertificateBuilder) -> bytes:
        return builder.sign(signing_key, hashes.SHA256()).public_bytes(
            serialization.Encoding.PEM
        )

    root_pem = sign(
        certificate("Test CA", signing_key).add_extension(
            x509.BasicConstraints(ca=True, path_length=0),
            critical=True,
        )
    )
    server_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    server_pem = sign(
        certificate("localhost", server_key)
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False
        )
        .add_extension(
            x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False
        )
    )
    client_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    client_pem = sign(
        certificate("client", client_key).add_extension(
            x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH]),
            critical=False,
        )
    )
    root_path = tmp_path / "root.pem"
    root_path.write_bytes(root_pem)
    server_path = tmp_path / "server.pem"
    server_path.write_bytes(server_pem)
    key_path = tmp_path / "server-key.pem"
    key_path.write_bytes(key_pem(server_key))
    return server_path, key_path, root_path, client_pem, key_pem(client_key)


@pytest.mark.integration
@pytest.mark.parametrize("mutual", [False, True])
async def test_grpc_tls(
    settings: Settings,
    credentials: tuple[Path, Path, Path, bytes, bytes],
    mutual: bool,
) -> None:
    grpc = pytest.importorskip("grpc")
    from grpc_health.v1 import health_pb2, health_pb2_grpc

    from app.grpc_server import build_server

    cert_path, key_path, root_path, cert, key = credentials
    roots = await asyncio.to_thread(root_path.read_bytes)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    settings = settings.model_copy(
        update={
            "grpc_port": port,
            "grpc_cert": str(cert_path),
            "grpc_key": str(key_path),
            "grpc_client_ca": str(root_path) if mutual else None,
        }
    )
    async with (
        resources(settings) as state,
        task_resources(state, listen=False) as tasks,
    ):
        server = await build_server(state, tasks.service)
        await server.start()
        try:
            if mutual:
                async with grpc.aio.secure_channel(
                    f"localhost:{port}",
                    grpc.ssl_channel_credentials(roots),
                ) as channel:
                    with pytest.raises(grpc.aio.AioRpcError) as error:
                        await health_pb2_grpc.HealthStub(channel).Check(
                            health_pb2.HealthCheckRequest(),
                            timeout=3,
                        )
                    assert error.value.code() in {
                        grpc.StatusCode.UNAVAILABLE,
                        grpc.StatusCode.DEADLINE_EXCEEDED,
                    }
            client_credentials = (
                grpc.ssl_channel_credentials(roots, key, cert)
                if mutual
                else grpc.ssl_channel_credentials(roots)
            )
            async with grpc.aio.secure_channel(
                f"localhost:{port}", client_credentials
            ) as channel:
                health = await health_pb2_grpc.HealthStub(channel).Check(
                    health_pb2.HealthCheckRequest(), timeout=3
                )
                assert health.status == health_pb2.HealthCheckResponse.SERVING
        finally:
            async with asyncio.timeout(5):
                await server.stop(0)
