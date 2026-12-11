from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_otlp_exports_traces_and_metrics(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("opentelemetry.sdk")
    received: list[str] = []

    class Receiver(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            size = int(self.headers["content-length"])
            if self.rfile.read(size):
                received.append(self.path)
            self.send_response(200)
            self.end_headers()

        def log_message(self, message: str, *args: object) -> None:
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Receiver) as server:
        receiver = Thread(target=server.serve_forever, daemon=True)
        receiver.start()
        endpoint = f"http://127.0.0.1:{server.server_port}"
        monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", endpoint)
        try:
            with TestClient(
                create_app(settings.model_copy(update={"otel_enabled": True}))
            ) as client:
                assert client.get("/health/live").status_code == 200
        finally:
            server.shutdown()
            receiver.join(timeout=3)
    assert set(received) == {"/v1/traces", "/v1/metrics"}
