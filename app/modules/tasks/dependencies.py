from dataclasses import dataclass
from typing import Annotated, cast

from fastapi import Depends, Request

from app.modules.tasks.events import TaskEvents
from app.modules.tasks.service import TaskService


@dataclass(slots=True)
class TaskResources:
    events: TaskEvents
    service: TaskService


def tasks(request: Request) -> TaskResources:
    return cast(TaskResources, request.app.state.tasks)


def task_service(resources: Annotated[TaskResources, Depends(tasks)]) -> TaskService:
    return resources.service


Services = Annotated[TaskService, Depends(task_service)]
TaskState = Annotated[TaskResources, Depends(tasks)]
