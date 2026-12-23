from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.loops import event_loop
from app.main import create_app


def test_starter_application_enters_and_exits_lifespan() -> None:
    app = create_app(Settings(_env_file=None, app_profile="tasks", app_env="testing"))
    with TestClient(app, backend_options={"loop_factory": event_loop}) as client:
        assert client.get("/health/live").status_code == 200
        assert "/health/ready" in client.get("/openapi.json").json()["paths"]
        assert not app.state.runtime.http.is_closed
    assert app.state.runtime.http.is_closed
