import asyncio
import json
import os
import socket
from collections.abc import Callable
from contextlib import suppress
from uuid import uuid4

import httpx
import pytest
import uvicorn

from app.core.config import Settings
from app.main import create_app


@pytest.mark.integration
async def test_sse_receives_committed_redis_notification(
    settings: Settings,
    database_url: str,
    token: Callable[..., str],
    oidc: list[str],
) -> None:
    redis = os.environ.get("TEST_REDIS_URL")
    if not redis:
        pytest.skip("Set TEST_REDIS_URL for the distributed notification test")
    settings = settings.model_copy(
        update={
            "database_url": database_url,
            "sse_enabled": True,
            "redis_enabled": True,
            "redis_url": redis,
        }
    )
    app = create_app(settings)
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            ws="none",
            log_config=None,
            access_log=False,
            timeout_graceful_shutdown=2,
        )
    )
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        serving = asyncio.create_task(server.serve(sockets=[listener]))
        try:
            async with asyncio.timeout(10):
                while not server.started:
                    if serving.done():
                        serving.result()
                        pytest.fail("Uvicorn stopped before opening the listener")
                    await asyncio.sleep(0.02)
                async with httpx.AsyncClient(
                    base_url=f"http://127.0.0.1:{port}", timeout=4
                ) as client:
                    headers = {"Authorization": f"Bearer {token(str(uuid4()))}"}
                    assert (await client.get("/api/v1/tasks/events")).status_code == 401
                    async with client.stream(
                        "GET", "/api/v1/tasks/events", headers=headers
                    ) as stream:
                        assert stream.status_code == 200
                        assert stream.headers["x-accel-buffering"] == "no"
                        frames = stream.aiter_lines()
                        assert await anext(frames) == ": connected"
                        assert await anext(frames) == ""
                        response = await client.post(
                            "/api/v1/tasks", headers=headers, json={"title": "SSE"}
                        )
                        assert response.status_code == 201
                        task_id = response.json()["id"]
                        assert await anext(frames) == "event: task"
                        payload = await anext(frames)
                        assert payload.startswith("data: ")
                        event = json.loads(payload.removeprefix("data: "))
                        assert event["task_id"] == task_id
                        assert event["kind"] == "created"
                        assert event["status"] == "pending"
                        assert "owner_id" not in event
                        response = await client.delete(
                            f"/api/v1/tasks/{task_id}", headers=headers
                        )
                        assert response.status_code == 204
        finally:
            server.should_exit = True
            with suppress(TimeoutError):
                await asyncio.wait_for(serving, 5)
    assert app.state.tasks.events.active == 0
    assert not app.state.tasks.events.queues
