import asyncio
import signal
from pathlib import Path
from types import FrameType

import grpc
from grpc_health.v1 import health, health_pb2, health_pb2_grpc

from app.core.config import Settings
from app.core.database import database_ready
from app.core.loops import event_loop
from app.core.runtime import Runtime, resources
from app.generated.protobuf.tasks_pb2_grpc import add_TaskServiceServicer_to_server
from app.main import configure_logging
from app.modules.tasks.grpc import AuthenticationInterceptor, TaskRpc
from app.modules.tasks.service import TaskService
from app.task_adapters import task_resources


class ReadinessHealth(health.aio.HealthServicer):  # type: ignore[misc]
    def __init__(self, state: Runtime) -> None:
        super().__init__()
        self.state = state

    async def Check(
        self,
        request: health_pb2.HealthCheckRequest,
        context: grpc.aio.ServicerContext,
    ) -> health_pb2.HealthCheckResponse:
        if request.service == "tasks.v1.TaskService":
            status = health_pb2.HealthCheckResponse.SERVING
            if not await database_ready(self.state.engine):
                status = health_pb2.HealthCheckResponse.NOT_SERVING
            return health_pb2.HealthCheckResponse(status=status)
        result: health_pb2.HealthCheckResponse = await super().Check(request, context)
        return result


async def build_server(state: Runtime, tasks: TaskService) -> grpc.aio.Server:
    settings = state.settings
    server = grpc.aio.server(
        interceptors=[AuthenticationInterceptor(state.tokens)],
        options=[
            ("grpc.max_receive_message_length", 16384),
            ("grpc.max_send_message_length", 16384),
        ],
        maximum_concurrent_rpcs=100,
    )
    add_TaskServiceServicer_to_server(TaskRpc(tasks), server)
    health_service = ReadinessHealth(state)
    health_pb2_grpc.add_HealthServicer_to_server(health_service, server)
    address = f"{settings.grpc_host}:{settings.grpc_port}"
    if settings.grpc_cert and settings.grpc_key:
        roots = (
            await asyncio.to_thread(Path(settings.grpc_client_ca).read_bytes)
            if settings.grpc_client_ca
            else None
        )
        key = await asyncio.to_thread(Path(settings.grpc_key).read_bytes)
        cert = await asyncio.to_thread(Path(settings.grpc_cert).read_bytes)
        credentials = grpc.ssl_server_credentials(
            [(key, cert)],
            root_certificates=roots,
            require_client_auth=roots is not None,
        )
        if server.add_secure_port(address, credentials) == 0:
            raise RuntimeError("Could not bind secure gRPC port")
    else:
        if server.add_insecure_port(address) == 0:
            raise RuntimeError("Could not bind gRPC port")
    return server


async def serve() -> None:
    settings = Settings()
    if not settings.grpc_enabled:
        raise SystemExit("Set GRPC_ENABLED=true and install the grpc extra")
    configure_logging(settings)
    loop = asyncio.get_running_loop()
    stop = asyncio.Event()

    def request_shutdown(_number: int, _frame: FrameType | None) -> None:
        loop.call_soon_threadsafe(stop.set)

    previous = {
        sig: signal.signal(sig, request_shutdown)
        for sig in (signal.SIGINT, signal.SIGTERM)
    }
    try:
        async with (
            resources(settings) as state,
            task_resources(state, listen=False) as tasks,
        ):
            server = await build_server(state, tasks.service)
            await server.start()
            try:
                await stop.wait()
            finally:
                await server.stop(5)
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


if __name__ == "__main__":
    asyncio.run(serve(), loop_factory=event_loop)
