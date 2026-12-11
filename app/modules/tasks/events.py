import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from pydantic import ValidationError

from app.core.errors import AppError
from app.modules.tasks.schemas import TaskEvent

if TYPE_CHECKING:
    from redis.asyncio import Redis

logger = logging.getLogger(__name__)


class TaskEvents:
    def __init__(
        self,
        limit: int,
        redis: Redis | None = None,
        channel: str = "python-backend-template:tasks:v1",
        *,
        per_ip: int = 20,
        per_subject: int = 8,
    ) -> None:
        self.limit = limit
        self.redis = redis
        self.channel = channel
        self.queues: dict[str, set[asyncio.Queue[TaskEvent]]] = {}
        self.active = 0
        self.active_by_ip: dict[str, int] = {}
        self.per_ip = per_ip
        self.per_subject = per_subject

    @asynccontextmanager
    async def connection(self, peer: str = "unknown") -> AsyncIterator[None]:
        if self.active >= self.limit:
            raise AppError("stream_limit", "Stream capacity reached.", 503)
        active = self.active_by_ip.get(peer, 0)
        if active >= self.per_ip:
            raise AppError("stream_peer_limit", "Stream capacity reached.", 429)
        self.active_by_ip[peer] = active + 1
        self.active += 1
        try:
            yield
        finally:
            self.active -= 1
            self.active_by_ip[peer] -= 1
            if not self.active_by_ip[peer]:
                del self.active_by_ip[peer]

    @asynccontextmanager
    async def subscribe(self, owner: str) -> AsyncIterator[asyncio.Queue[TaskEvent]]:
        queue: asyncio.Queue[TaskEvent] = asyncio.Queue(16)
        queues = self.queues.setdefault(owner, set())
        if len(queues) >= self.per_subject:
            raise AppError("stream_subject_limit", "Stream capacity reached.", 429)
        queues.add(queue)
        try:
            yield queue
        finally:
            queues.remove(queue)
            if not queues:
                del self.queues[owner]

    def deliver(self, event: TaskEvent) -> None:
        for queue in self.queues.get(event.owner_id, ()):
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(event)

    async def publish(self, event: TaskEvent) -> None:
        if self.redis is None:
            self.deliver(event)
        else:
            async with asyncio.timeout(1):
                await self.redis.publish(self.channel, event.model_dump_json())

    async def listen(self, ready: asyncio.Event) -> None:
        if self.redis is None:
            raise RuntimeError("Redis subscription requires a client")
        from redis.exceptions import RedisError

        while True:
            try:
                async with self.redis.pubsub() as pubsub:
                    await pubsub.subscribe(self.channel)
                    confirmation = await pubsub.get_message(timeout=2)
                    if confirmation is None or confirmation["type"] != "subscribe":
                        raise TimeoutError("Redis subscription was not confirmed")
                    ready.set()
                    while True:
                        message = await pubsub.get_message(
                            ignore_subscribe_messages=True, timeout=1
                        )
                        if message is not None and message["type"] == "message":
                            payload = message["data"]
                            if not isinstance(payload, bytes) or len(payload) > 4096:
                                logger.warning("invalid_task_event")
                                continue
                            try:
                                self.deliver(TaskEvent.model_validate_json(payload))
                            except ValidationError:
                                logger.warning("invalid_task_event")
            except RedisError, TimeoutError:
                logger.warning("redis_subscription_retry")
            await asyncio.sleep(1)
