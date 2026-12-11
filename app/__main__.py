import uvicorn

from app.core.config import Settings


def main() -> None:
    settings = Settings()
    uvicorn.run(
        "app.main:create_app",
        factory=True,
        loop="app.core.loops:uvicorn_loop",
        host=settings.app_host,
        port=settings.app_port,
        ws="websockets" if settings.websocket_enabled else "none",
        ws_max_size=8192,
        ws_max_queue=4,
        ws_ping_interval=20,
        ws_ping_timeout=15,
        timeout_graceful_shutdown=10,
        limit_concurrency=settings.http_concurrency_limit,
        access_log=False,
        proxy_headers=False,
    )


if __name__ == "__main__":
    main()
