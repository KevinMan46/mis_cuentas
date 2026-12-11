import asyncio
import logging
import time
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack
from typing import Annotated, cast

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ConfigDict, StringConstraints, ValidationError
from starlette.responses import StreamingResponse
from starlette.types import Message, Receive, Scope, Send

from app.core.dependencies import Actor
from app.core.errors import AppError, unauthorized
from app.core.runtime import Runtime
from app.modules.tasks.dependencies import TaskResources, TaskState

websocket_router = APIRouter()
sse_router = APIRouter()
MAX_INBOUND_BYTES = 8192
logger = logging.getLogger(__name__)


class Authenticate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: Annotated[str, StringConstraints(min_length=1, max_length=8000)]


async def receive_text(websocket: WebSocket) -> str:
    message = await websocket.receive()
    if message["type"] == "websocket.disconnect":
        raise WebSocketDisconnect(message["code"])
    data = message.get("text")
    if not isinstance(data, str) or len(data.encode()) > MAX_INBOUND_BYTES:
        raise unauthorized()
    return data


@websocket_router.websocket("/tasks/ws")
async def task_socket(websocket: WebSocket) -> None:
    state = cast(Runtime, websocket.app.state.runtime)
    tasks = cast(TaskResources, websocket.app.state.tasks)
    origin = websocket.headers.get("origin")
    if (origin is None and not state.settings.websocket_allow_originless) or (
        origin is not None and origin not in state.settings.cors_allowed_origins
    ):
        logger.info("websocket_origin_rejected")
        await websocket.close(code=1008)
        return
    accepted = False
    try:
        async with tasks.events.connection(
            websocket.client.host if websocket.client else "unknown"
        ):
            await websocket.accept()
            accepted = True
            async with asyncio.timeout(5):
                credentials = Authenticate.model_validate_json(
                    await receive_text(websocket)
                )
                actor = await state.tokens.bearer(f"Bearer {credentials.token}")
            actor.require("tasks:read")
            async with tasks.events.subscribe(actor.subject) as queue:
                async with asyncio.timeout(5):
                    await websocket.send_json({"type": "ready"})

                async def send_events() -> None:
                    while True:
                        try:
                            async with asyncio.timeout(15):
                                event = await queue.get()
                            payload: dict[str, object] = {
                                "type": "task",
                                "event": event.model_dump(
                                    mode="json", exclude={"owner_id"}
                                ),
                            }
                        except TimeoutError:
                            payload = {"type": "heartbeat"}
                        actor.require("tasks:read")
                        async with asyncio.timeout(5):
                            await websocket.send_json(payload)

                async def detect_disconnect() -> None:
                    await receive_text(websocket)
                    raise unauthorized()

                async def session() -> None:
                    tasks = {
                        asyncio.create_task(send_events()),
                        asyncio.create_task(detect_disconnect()),
                    }
                    try:
                        done, _ = await asyncio.wait(
                            tasks, return_when=asyncio.FIRST_COMPLETED
                        )
                        for task in done:
                            task.result()
                    finally:
                        for task in tasks:
                            task.cancel()
                        await asyncio.gather(*tasks, return_exceptions=True)

                async with asyncio.timeout(
                    max(
                        0,
                        min(
                            state.settings.stream_max_seconds,
                            actor.expires_at - time.time(),
                        ),
                    )
                ):
                    await session()
    except WebSocketDisconnect:
        return
    except AppError, TimeoutError, ValidationError:
        logger.info("websocket_session_rejected_or_expired")
        await websocket.close(code=1008 if accepted else 1013)


@sse_router.get("/tasks/events", response_class=StreamingResponse)
async def task_events(
    request: Request, actor: Actor, tasks: TaskState
) -> StreamingResponse:
    actor.require("tasks:read")
    state = cast(Runtime, request.app.state.runtime)
    deadline = min(actor.expires_at, time.time() + state.settings.stream_max_seconds)
    stack = AsyncExitStack()
    try:
        await stack.enter_async_context(
            tasks.events.connection(
                request.client.host if request.client else "unknown"
            )
        )
        queue = await stack.enter_async_context(tasks.events.subscribe(actor.subject))
    except BaseException:
        await stack.aclose()
        raise

    async def frames() -> AsyncIterator[str]:
        try:
            yield ": connected\n\n"
            while time.time() < deadline:
                remaining = deadline - time.time()
                try:
                    async with asyncio.timeout(max(0, min(15, remaining))):
                        event = await queue.get()
                except TimeoutError:
                    if remaining > 15:
                        yield ": heartbeat\n\n"
                    continue
                if time.time() < deadline:
                    yield f"event: task\ndata: {event.model_dump_json(exclude={'owner_id'})}\n\n"
        finally:
            await stack.aclose()

    class BoundedStream(StreamingResponse):
        async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
            async def bounded_send(message: Message) -> None:
                async with asyncio.timeout(5):
                    await send(message)

            try:
                await super().__call__(scope, receive, bounded_send)
            finally:
                await stack.aclose()

    return BoundedStream(
        frames(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no"},
    )
