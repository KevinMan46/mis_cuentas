import asyncio
import time
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.core.errors import AppError
from app.core.principal import Principal
from app.modules.tasks.events import TaskEvents
from app.modules.tasks.schemas import TaskCreate, TaskEvent, TaskFilters, TaskUpdate


def test_task_contracts() -> None:
    assert TaskCreate(title="  write docs  ").title == "write docs"
    assert TaskUpdate(description=None).model_fields_set == {"description"}
    for title in ("", "  ", "x" * 201):
        with pytest.raises(ValidationError):
            TaskCreate(title=title)
    for data in ({}, {"title": None}, {"owner_id": "someone-else"}):
        with pytest.raises(ValidationError):
            TaskUpdate.model_validate(data)
    with pytest.raises(ValidationError):
        TaskFilters.model_validate({"limit": 101, "sort": "owner_id"})


def test_permissions_and_expiration() -> None:
    actor = Principal(
        "x", frozenset(), frozenset({"tasks:read"}), int(time.time()) + 10
    )
    actor.require("tasks:read")
    with pytest.raises(AppError) as denied:
        actor.require("tasks:write")
    assert denied.value.status == 403
    expired = Principal("x", actor.roles, actor.permissions, int(time.time()) - 1)
    with pytest.raises(AppError) as rejected:
        expired.require("tasks:read")
    assert rejected.value.status == 401


async def test_event_buffer_is_bounded_and_owner_scoped() -> None:
    events = TaskEvents(limit=1)
    async with (
        events.connection(),
        events.subscribe("alice") as owned,
        events.subscribe("bob") as other,
    ):
        with pytest.raises(AppError, match="capacity"):
            async with events.connection():
                pytest.fail("Connection should have been rejected")
        first = uuid4()
        await events.publish(TaskEvent(task_id=first, owner_id="alice", kind="created"))
        for _ in range(16):
            await events.publish(
                TaskEvent(task_id=uuid4(), owner_id="alice", kind="updated")
            )
        assert owned.qsize() == 16
        assert all(owned.get_nowait().task_id != first for _ in range(16))
        with pytest.raises(asyncio.QueueEmpty):
            other.get_nowait()
    assert events.active == 0
    assert events.queues == {}


async def test_realtime_caps_are_released_after_disconnect() -> None:
    events = TaskEvents(limit=4, per_ip=1, per_subject=1)
    async with events.connection("peer-a"), events.subscribe("owner"):
        with pytest.raises(AppError) as by_ip:
            async with events.connection("peer-a"):
                pytest.fail("Same peer exceeded its quota")
        with pytest.raises(AppError) as by_subject:
            async with events.subscribe("owner"):
                pytest.fail("Same owner exceeded its quota")
        assert by_ip.value.status == by_subject.value.status == 429
        async with events.connection("peer-b"), events.subscribe("other"):
            assert events.active == 2
    assert events.active == 0
    assert events.active_by_ip == {}
    assert events.queues == {}
