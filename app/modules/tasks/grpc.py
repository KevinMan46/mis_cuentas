import asyncio
import logging
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from typing import NoReturn
from uuid import UUID

import grpc
from pydantic import ValidationError

from app.core.errors import AppError, unauthorized
from app.core.principal import Principal
from app.core.security import TokenVerifier
from app.generated.protobuf import tasks_pb2, tasks_pb2_grpc
from app.modules.tasks.schemas import TaskCreate, TaskRead
from app.modules.tasks.service import TaskService

current_actor: ContextVar[Principal] = ContextVar("grpc_actor")
ERROR_CODES = {
    401: grpc.StatusCode.UNAUTHENTICATED,
    403: grpc.StatusCode.PERMISSION_DENIED,
    404: grpc.StatusCode.NOT_FOUND,
    409: grpc.StatusCode.FAILED_PRECONDITION,
}


async def abort(context: grpc.aio.ServicerContext, error: AppError) -> NoReturn:
    await context.abort(
        ERROR_CODES.get(error.status, grpc.StatusCode.INTERNAL), str(error)
    )
    raise RuntimeError("gRPC abort returned unexpectedly")


class AuthenticationInterceptor(grpc.aio.ServerInterceptor):  # type: ignore[misc]
    def __init__(self, tokens: TokenVerifier) -> None:
        self.tokens = tokens

    async def intercept_service(
        self,
        continuation: AwaitableHandler,
        details: grpc.HandlerCallDetails,
    ) -> grpc.RpcMethodHandler | None:
        handler = await continuation(details)
        if handler is None or details.method == "/grpc.health.v1.Health/Check":
            return handler

        async def authenticated(
            request: object, context: grpc.aio.ServicerContext
        ) -> object:
            try:
                headers = [
                    value
                    for name, value in details.invocation_metadata
                    if name == "authorization"
                ]
                value = headers[0] if len(headers) == 1 else None
                async with asyncio.timeout(5):
                    actor = await self.tokens.bearer(
                        value if isinstance(value, str) else None
                    )
            except TimeoutError:
                await abort(context, unauthorized())
            except AppError as error:
                await abort(context, error)
            token = current_actor.set(actor)
            try:
                async with asyncio.timeout(10):
                    return await handler.unary_unary(request, context)
            except grpc.aio.AbortError:
                raise
            except TimeoutError:
                await context.abort(
                    grpc.StatusCode.DEADLINE_EXCEEDED, "Server deadline exceeded."
                )
            except Exception:
                logging.getLogger(__name__).error("grpc_request_failed")
                await context.abort(grpc.StatusCode.INTERNAL, "Internal server error.")
            finally:
                current_actor.reset(token)
            raise RuntimeError("gRPC abort returned unexpectedly")

        if handler.request_streaming or handler.response_streaming:
            return None
        return grpc.unary_unary_rpc_method_handler(
            authenticated,
            request_deserializer=handler.request_deserializer,
            response_serializer=handler.response_serializer,
        )


type AwaitableHandler = Callable[
    [grpc.HandlerCallDetails], Awaitable[grpc.RpcMethodHandler | None]
]


def as_message(result: TaskRead) -> tasks_pb2.Task:
    task = tasks_pb2.Task(id=str(result.id), title=result.title, status=result.status)
    if result.description is not None:
        task.description = result.description
    return task


class TaskRpc(tasks_pb2_grpc.TaskServiceServicer):  # type: ignore[misc]
    def __init__(self, service: TaskService) -> None:
        self.service = service

    async def GetTask(
        self,
        request: tasks_pb2.GetTaskRequest,
        context: grpc.aio.ServicerContext,
    ) -> tasks_pb2.Task:
        try:
            task_id = UUID(request.id)
            return as_message(await self.service.get(current_actor.get(), task_id))
        except ValueError:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "Invalid task ID.")
            raise AssertionError("gRPC abort returned unexpectedly") from None
        except AppError as error:
            await abort(context, error)

    async def CreateTask(
        self,
        request: tasks_pb2.CreateTaskRequest,
        context: grpc.aio.ServicerContext,
    ) -> tasks_pb2.Task:
        try:
            data = TaskCreate(
                title=request.title,
                description=request.description
                if request.HasField("description")
                else None,
            )
            return as_message(await self.service.create(current_actor.get(), data))
        except ValidationError:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "Invalid input.")
            raise AssertionError("gRPC abort returned unexpectedly") from None
        except AppError as error:
            await abort(context, error)
