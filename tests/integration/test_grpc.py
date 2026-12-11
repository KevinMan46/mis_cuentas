import asyncio
import socket
from collections.abc import Callable
from uuid import uuid4

import pytest

from app.core.config import Settings
from app.core.runtime import resources
from app.task_adapters import task_resources

pytestmark = pytest.mark.integration


async def test_grpc_health_validation_permissions_and_ownership(
    settings: Settings,
    database_url: str,
    token: Callable[..., str],
    oidc: list[str],
) -> None:
    grpc = pytest.importorskip("grpc")
    from grpc_health.v1 import health_pb2, health_pb2_grpc

    from app.generated.protobuf import tasks_pb2, tasks_pb2_grpc
    from app.grpc_server import build_server

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    settings = settings.model_copy(
        update={"database_url": database_url, "grpc_port": port}
    )
    async with (
        resources(settings) as state,
        task_resources(state, listen=False) as tasks,
    ):
        server = await build_server(state, tasks.service)
        await server.start()
        try:
            async with grpc.aio.insecure_channel(f"127.0.0.1:{port}") as channel:
                health = await health_pb2_grpc.HealthStub(channel).Check(
                    health_pb2.HealthCheckRequest(), timeout=3
                )
                assert health.status == health_pb2.HealthCheckResponse.SERVING
                health_client = health_pb2_grpc.HealthStub(channel)
                service = health_pb2.HealthCheckRequest(service="tasks.v1.TaskService")
                assert (
                    await health_client.Check(service, timeout=3)
                ).status == health_pb2.HealthCheckResponse.SERVING
                with pytest.raises(grpc.aio.AioRpcError) as streaming:
                    await health_client.Watch(service, timeout=3).read()
                assert streaming.value.code() == grpc.StatusCode.UNIMPLEMENTED
                stub = tasks_pb2_grpc.TaskServiceStub(channel)
                owner = str(uuid4())
                authorized = (("authorization", f"Bearer {token(owner)}"),)
                with pytest.raises(grpc.aio.AioRpcError) as error:
                    await stub.CreateTask(
                        tasks_pb2.CreateTaskRequest(title="restricted"), timeout=3
                    )
                assert error.value.code() == grpc.StatusCode.UNAUTHENTICATED
                with pytest.raises(grpc.aio.AioRpcError) as error:
                    await stub.CreateTask(
                        tasks_pb2.CreateTaskRequest(title=""),
                        metadata=authorized,
                        timeout=3,
                    )
                assert error.value.code() == grpc.StatusCode.INVALID_ARGUMENT
                result = await stub.CreateTask(
                    tasks_pb2.CreateTaskRequest(title="gRPC", description="example"),
                    metadata=authorized,
                    timeout=3,
                )
                found = await stub.GetTask(
                    tasks_pb2.GetTaskRequest(id=result.id),
                    metadata=authorized,
                    timeout=3,
                )
                assert found == result
                denied = (("authorization", f"Bearer {token()}"),)
                with pytest.raises(grpc.aio.AioRpcError) as error:
                    await stub.GetTask(
                        tasks_pb2.GetTaskRequest(id=result.id),
                        metadata=denied,
                        timeout=3,
                    )
                assert error.value.code() == grpc.StatusCode.NOT_FOUND
        finally:
            async with asyncio.timeout(5):
                await server.stop(0)
