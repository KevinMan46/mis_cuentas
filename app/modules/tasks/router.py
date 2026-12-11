from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.core.dependencies import Actor
from app.modules.tasks.dependencies import Services
from app.modules.tasks.schemas import (
    TaskCreate,
    TaskFilters,
    TaskPage,
    TaskRead,
    TaskTransition,
    TaskUpdate,
)

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.post("", status_code=201)
async def create_task(data: TaskCreate, actor: Actor, service: Services) -> TaskRead:
    return await service.create(actor, data)


@router.get("")
async def list_tasks(
    filters: Annotated[TaskFilters, Query()], actor: Actor, service: Services
) -> TaskPage:
    return await service.list(actor, filters)


@router.get("/{task_id:uuid}")
async def get_task(task_id: UUID, actor: Actor, service: Services) -> TaskRead:
    return await service.get(actor, task_id)


@router.patch("/{task_id:uuid}")
async def update_task(
    task_id: UUID, data: TaskUpdate, actor: Actor, service: Services
) -> TaskRead:
    return await service.update(actor, task_id, data)


@router.put("/{task_id:uuid}/status")
async def transition_task(
    task_id: UUID, data: TaskTransition, actor: Actor, service: Services
) -> TaskRead:
    return await service.transition(actor, task_id, data.status)


@router.delete("/{task_id:uuid}", status_code=204)
async def delete_task(task_id: UUID, actor: Actor, service: Services) -> None:
    await service.delete(actor, task_id)
