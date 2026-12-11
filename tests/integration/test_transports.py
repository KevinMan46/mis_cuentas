from collections.abc import Callable
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.config import Settings
from app.core.loops import event_loop
from app.main import create_app

pytestmark = pytest.mark.integration
PATH = "/api/v1/tasks"


def test_rest_full_lifecycle(
    settings: Settings, database_url: str, token: Callable[..., str], oidc: list[str]
) -> None:
    settings = settings.model_copy(update={"database_url": database_url})
    actor = str(uuid4())
    headers = {"Authorization": f"Bearer {token(actor)}"}
    reader = {"Authorization": f"Bearer {token(actor, ('task-reader',))}"}
    stranger = {"Authorization": f"Bearer {token()}"}
    with TestClient(
        create_app(settings), backend_options={"loop_factory": event_loop}
    ) as client:
        assert client.get("/health/ready").status_code == 200
        assert (
            client.post(PATH, headers=reader, json={"title": "denied"}).status_code
            == 403
        )
        for title in ("zeta", "alpha"):
            response = client.post(
                PATH, headers=headers, json={"title": title, "description": "notes"}
            )
            assert response.status_code == 201, response.text
        task = response.json()
        url = f"{PATH}/{task['id']}"
        assert client.get(url, headers=stranger).status_code == 404
        assert (
            client.patch(url, headers=stranger, json={"title": "gone"}).status_code
            == 404
        )
        assert client.get(url, headers=reader).json()["description"] == "notes"
        assert (
            client.get(PATH, params={"limit": 101}, headers=headers).status_code == 422
        )
        page = client.get(
            PATH, params={"sort": "title", "limit": 1}, headers=headers
        ).json()
        assert page["next_offset"] == 1 and page["items"][0]["title"] == "alpha"
        invalid = client.put(url + "/status", headers=headers, json={"status": "done"})
        assert invalid.status_code == 409
        assert client.get(url, headers=reader).json()["status"] == "pending"
        assert invalid.headers["content-type"].startswith("application/problem+json")
        for value in ("in_progress", "done", "done"):
            changed = client.put(
                url + "/status", headers=headers, json={"status": value}
            )
            assert changed.status_code == 200 and changed.json()["status"] == value
        changed = client.patch(
            url, headers=headers, json={"description": None, "title": "renamed"}
        )
        assert changed.json()["description"] is None
        assert (
            client.get(PATH, params={"status": "done"}, headers=headers).json()[
                "items"
            ][0]["title"]
            == "renamed"
        )
        assert client.delete(url, headers=headers).status_code == 204
        assert client.get(url, headers=headers).status_code == 404


def test_graphql_and_websocket_share_authorization_and_data(
    settings: Settings,
    database_url: str,
    token: Callable[..., str],
    oidc: list[str],
) -> None:
    from starlette.routing import WebSocketRoute

    from app.modules.tasks.graphql import graphql_router

    assert not any(
        isinstance(route, WebSocketRoute) for route in graphql_router(settings).routes
    )
    origin = "http://localhost:3000"
    settings = settings.model_copy(
        update={
            "database_url": database_url,
            "graphql_enabled": True,
            "websocket_enabled": True,
            "cors_allowed_origins": [origin],
        }
    )
    actor = str(uuid4())
    jwt = token(actor)
    headers = {"Authorization": f"Bearer {jwt}"}
    with TestClient(
        create_app(settings), backend_options={"loop_factory": event_loop}
    ) as client:
        assert (
            client.post(
                "/graphql", json={"query": "{ tasks { nextOffset } }"}
            ).status_code
            == 401
        )
        rejected_batch = client.post(
            "/graphql", headers=headers, json=[{"query": "{ tasks { nextOffset } }"}]
        )
        assert rejected_batch.status_code >= 400 or "errors" in rejected_batch.json()

        for rejected in (
            "{ __schema { queryType { name } } }",
            "{ " + " ".join(f"a{i}: tasks {{ nextOffset }}" for i in range(9)) + " }",
            "query A { tasks { nextOffset } } query B { tasks { nextOffset } }",
            "{ tasks { ...P } } fragment P on TaskPageNode { nextOffset }",
        ):
            assert (
                "errors"
                in client.post(
                    "/graphql", headers=headers, json={"query": rejected}
                ).json()
            )
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(
                PATH + "/ws", headers={"Origin": "http://foreign.example"}
            ):
                pytest.fail("Origin must be rejected")
        with client.websocket_connect(
            PATH + "/ws", headers={"Origin": origin}
        ) as websocket:
            websocket.send_json({"token": token(actor, ())})
            with pytest.raises(WebSocketDisconnect):
                websocket.receive_json()
        with client.websocket_connect(
            PATH + "/ws", headers={"Origin": origin}
        ) as websocket:
            websocket.send_json({"token": jwt})
            assert websocket.receive_json()["type"] == "ready"
            created = client.post(
                "/graphql",
                headers=headers,
                json={
                    "query": 'mutation { createTask(data: {title: "shared"}) { id title } }'
                },
            ).json()
            task_id = created["data"]["createTask"]["id"]
            notification = websocket.receive_json()
            assert notification["type"] == "task"
            assert notification["event"]["task_id"] == task_id
            assert notification["event"]["kind"] == "created"
            assert notification["event"]["status"] == "pending"
            assert "owner_id" not in notification["event"]
            assert (
                client.get(f"{PATH}/{task_id}", headers=headers).json()["title"]
                == "shared"
            )
            result = client.post(
                "/graphql",
                headers=headers,
                json={
                    "query": "mutation($id: UUID!) { transitionTask(id: $id, status: IN_PROGRESS) { status } }",
                    "variables": {"id": task_id},
                },
            ).json()
            assert result["data"]["transitionTask"]["status"] == "in_progress"
            assert websocket.receive_json()["event"]["kind"] == "status_changed"
            page = client.post(
                "/graphql",
                headers=headers,
                json={"query": "{ tasks { items { title } } }"},
            ).json()
            assert page["data"]["tasks"]["items"] == [{"title": "shared"}]
            assert (
                client.delete(f"{PATH}/{task_id}", headers=headers).status_code == 204
            )
            assert websocket.receive_json()["event"]["kind"] == "deleted"
            websocket.send_text("unknown")
            with pytest.raises(WebSocketDisconnect):
                websocket.receive_json()
