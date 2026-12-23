import pytest

from app.core.config import Settings
from app.main import create_app

PATH = "/api/v1/tasks"


def test_task_openapi_keeps_consumer_operations() -> None:
    app = create_app(Settings(_env_file=None, app_profile="tasks", app_env="testing"))
    openapi = app.openapi()
    for path, method, code in (
        (PATH, "post", "201"),
        (PATH, "get", "200"),
        (PATH + "/{task_id}", "get", "200"),
        (PATH + "/{task_id}", "patch", "200"),
        (PATH + "/{task_id}", "delete", "204"),
        (PATH + "/{task_id}/status", "put", "200"),
    ):
        operation = openapi["paths"][path][method]
        assert code in operation["responses"]
        assert {"HTTPBearer": []} in operation["security"]
    create = openapi["paths"][PATH]["post"]
    schemas = openapi["components"]["schemas"]
    request_ref = create["requestBody"]["content"]["application/json"]["schema"]["$ref"]
    response_ref = create["responses"]["201"]["content"]["application/json"]["schema"][
        "$ref"
    ]
    assert set(schemas[request_ref.rsplit("/", 1)[-1]]["required"]) == {"title"}
    required = schemas[response_ref.rsplit("/", 1)[-1]]["required"]
    assert {
        "id",
        "owner_id",
        "title",
        "description",
        "status",
        "created_at",
        "updated_at",
    } <= set(required)
    assert {"pending", "in_progress", "done"} <= set(schemas["TaskStatus"]["enum"])


def test_protobuf_preserves_v1_wire_contract() -> None:
    pytest.importorskip("grpc")
    from google.protobuf.descriptor import FieldDescriptor

    from app.generated.protobuf import tasks_pb2

    descriptor = tasks_pb2.DESCRIPTOR
    service = descriptor.services_by_name["TaskService"]
    assert service.full_name == "tasks.v1.TaskService"
    for method, request in (
        ("GetTask", "GetTaskRequest"),
        ("CreateTask", "CreateTaskRequest"),
    ):
        rpc = service.methods_by_name[method]
        assert rpc.input_type.full_name == f"tasks.v1.{request}"
        assert rpc.output_type.full_name == "tasks.v1.Task"
        assert not rpc.client_streaming and not rpc.server_streaming
    for message, fields in {
        "GetTaskRequest": {"id": (1, False)},
        "CreateTaskRequest": {"title": (1, False), "description": (2, True)},
        "Task": {
            "id": (1, False),
            "title": (2, False),
            "description": (3, True),
            "status": (4, False),
        },
    }.items():
        actual = descriptor.message_types_by_name[message].fields_by_name
        for name, (number, presence) in fields.items():
            field = actual[name]
            assert field.number == number and field.type == FieldDescriptor.TYPE_STRING
            assert not field.is_repeated and field.has_presence == presence
