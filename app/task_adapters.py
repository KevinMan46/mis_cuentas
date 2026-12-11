import asyncio
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager, suppress

from fastapi import FastAPI

from app.core.config import Settings
from app.core.database import create_sessions
from app.core.runtime import Runtime
from app.modules.tasks.dependencies import TaskResources
from app.modules.tasks.events import TaskEvents
from app.modules.tasks.router import router
from app.modules.tasks.service import TaskService


@asynccontextmanager
async def task_resources(
    state: Runtime, *, listen: bool = True
) -> AsyncIterator[TaskResources]:
    settings = state.settings
    async with AsyncExitStack() as stack:
        redis = None
        if settings.redis_enabled:
            from redis.asyncio import Redis

            redis = Redis.from_url(
                settings.redis_url, socket_connect_timeout=2, socket_timeout=2
            )
            stack.push_async_callback(redis.aclose)
            await redis.ping()
        events = TaskEvents(
            settings.stream_limit,
            redis,
            settings.redis_channel,
            per_ip=settings.stream_limit_per_ip,
            per_subject=settings.stream_limit_per_subject,
        )
        tasks = TaskResources(
            events, TaskService(create_sessions(state.engine), events.publish)
        )
        if (
            redis is not None
            and listen
            and (settings.websocket_enabled or settings.sse_enabled)
        ):
            ready = asyncio.Event()
            async with asyncio.TaskGroup() as group:
                listener = group.create_task(events.listen(ready))
                try:
                    async with asyncio.timeout(3):
                        await ready.wait()
                    yield tasks
                finally:
                    listener.cancel()
                    with suppress(asyncio.CancelledError):
                        await listener
        else:
            yield tasks


def register_tasks(app: FastAPI, settings: Settings) -> None:
    if settings.graphql_enabled:
        from app.modules.tasks.graphql import graphql_router

        app.include_router(graphql_router(settings), prefix="/graphql")
    if settings.websocket_enabled or settings.sse_enabled:
        from app.modules.tasks.realtime import sse_router, websocket_router

        if settings.websocket_enabled:
            app.include_router(websocket_router, prefix="/api/v1")
        if settings.sse_enabled:
            app.include_router(sse_router, prefix="/api/v1")
    app.include_router(router, prefix="/api/v1")
