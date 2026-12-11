import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import AppError
from app.core.principal import Principal
from app.modules.tasks import repository
from app.modules.tasks.models import Task
from app.modules.tasks.schemas import (
    TaskCreate,
    TaskEvent,
    TaskFilters,
    TaskPage,
    TaskRead,
    TaskStatus,
    TaskUpdate,
)

logger = logging.getLogger(__name__)
TRANSITIONS = {
    TaskStatus.PENDING: {TaskStatus.IN_PROGRESS},
    TaskStatus.IN_PROGRESS: {TaskStatus.PENDING, TaskStatus.DONE},
    TaskStatus.DONE: set(),
}


class TaskService:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        publish: Callable[[TaskEvent], Awaitable[None]] | None = None,
    ) -> None:
        self.sessions = sessions
        self.publish = publish

    async def emit(self, event: TaskEvent) -> None:
        if self.publish is not None:
            try:
                await self.publish(event)
            except Exception:
                logger.warning("task_notification_failed")

    async def create(self, actor: Principal, data: TaskCreate) -> TaskRead:
        actor.require("tasks:write")
        now = datetime.now(UTC)
        task = Task(
            id=uuid4(),
            owner_id=actor.subject,
            title=data.title,
            description=data.description,
            status=TaskStatus.PENDING,
            created_at=now,
            updated_at=now,
        )
        async with self.sessions.begin() as session:
            session.add(task)
        result = TaskRead.model_validate(task)
        await self.emit(
            TaskEvent(
                task_id=result.id,
                owner_id=actor.subject,
                kind="created",
                status=result.status,
            )
        )
        return result

    async def owned(
        self,
        session: AsyncSession,
        actor: Principal,
        task_id: UUID,
        *,
        lock: bool = False,
    ) -> Task:
        task = await repository.get_task(session, actor.subject, task_id, lock=lock)
        if task is None:
            raise AppError("task_not_found", "Task not found.", 404)
        return task

    async def get(self, actor: Principal, task_id: UUID) -> TaskRead:
        actor.require("tasks:read")
        async with self.sessions() as session:
            return TaskRead.model_validate(await self.owned(session, actor, task_id))

    async def list(self, actor: Principal, filters: TaskFilters) -> TaskPage:
        actor.require("tasks:read")
        async with self.sessions() as session:
            tasks = await repository.list_tasks(session, actor.subject, filters)
            next_offset = filters.offset + filters.limit
            return TaskPage(
                items=[
                    TaskRead.model_validate(task) for task in tasks[: filters.limit]
                ],
                next_offset=next_offset
                if len(tasks) > filters.limit and next_offset <= 10000
                else None,
            )

    async def update(
        self, actor: Principal, task_id: UUID, data: TaskUpdate
    ) -> TaskRead:
        actor.require("tasks:write")
        async with self.sessions.begin() as session:
            task = await self.owned(session, actor, task_id, lock=True)
            if data.title is not None:
                task.title = data.title
            if "description" in data.model_fields_set:
                task.description = data.description
            task.updated_at = datetime.now(UTC)
            result = TaskRead.model_validate(task)
        await self.emit(
            TaskEvent(
                task_id=task_id,
                owner_id=actor.subject,
                kind="updated",
                status=result.status,
            )
        )
        return result

    async def transition(
        self, actor: Principal, task_id: UUID, status: TaskStatus
    ) -> TaskRead:
        actor.require("tasks:write")
        async with self.sessions.begin() as session:
            task = await self.owned(session, actor, task_id, lock=True)
            current = TaskStatus(task.status)
            if status == current:
                return TaskRead.model_validate(task)
            if status not in TRANSITIONS[current]:
                raise AppError(
                    "invalid_transition",
                    "This status transition is not permitted.",
                    409,
                )
            task.status = status
            task.updated_at = datetime.now(UTC)
            result = TaskRead.model_validate(task)
        await self.emit(
            TaskEvent(
                task_id=task_id,
                owner_id=actor.subject,
                kind="status_changed",
                status=status,
            )
        )
        return result

    async def delete(self, actor: Principal, task_id: UUID) -> None:
        actor.require("tasks:write")
        async with self.sessions.begin() as session:
            task = await self.owned(session, actor, task_id, lock=True)
            await session.delete(task)
        await self.emit(
            TaskEvent(task_id=task_id, owner_id=actor.subject, kind="deleted")
        )
