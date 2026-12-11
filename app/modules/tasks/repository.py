from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.tasks.models import Task
from app.modules.tasks.schemas import TaskFilters


async def get_task(
    session: AsyncSession, owner: str, task_id: UUID, *, lock: bool = False
) -> Task | None:
    query = select(Task).where(Task.owner_id == owner, Task.id == task_id)
    if lock:
        query = query.with_for_update()
    return await session.scalar(query)


async def list_tasks(
    session: AsyncSession, owner: str, filters: TaskFilters
) -> list[Task]:
    query = select(Task).where(Task.owner_id == owner)
    if filters.status is not None:
        query = query.where(Task.status == filters.status)
    column = Task.title if filters.sort.endswith("title") else Task.created_at
    order = column.desc() if filters.sort.startswith("-") else column.asc()
    query = (
        query.order_by(order, Task.id).offset(filters.offset).limit(filters.limit + 1)
    )
    return list(await session.scalars(query))
