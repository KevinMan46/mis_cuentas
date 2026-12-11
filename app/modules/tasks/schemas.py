from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
Description = Annotated[str, StringConstraints(max_length=4000)]


class TaskStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    DONE = "done"


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    description: Description | None = None


class TaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title | None = None
    description: Description | None = None

    @model_validator(mode="after")
    def validate_fields(self) -> TaskUpdate:
        if not self.model_fields_set or (
            "title" in self.model_fields_set and self.title is None
        ):
            raise ValueError("Supply editable fields and a non-null title when present")
        return self


class TaskTransition(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: TaskStatus


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_id: str
    title: str
    description: str | None
    status: TaskStatus
    created_at: datetime
    updated_at: datetime


class TaskFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TaskStatus | None = None
    sort: Literal["created_at", "-created_at", "title", "-title"] = "-created_at"
    limit: int = Field(20, ge=1, le=100)
    offset: int = Field(0, ge=0, le=10000)


class TaskPage(BaseModel):
    items: list[TaskRead]
    next_offset: int | None


class TaskEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: UUID
    owner_id: Annotated[str, StringConstraints(min_length=1, max_length=255)]
    kind: Literal["created", "updated", "status_changed", "deleted"]
    status: TaskStatus | None = None
