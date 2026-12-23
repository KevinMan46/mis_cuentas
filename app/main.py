import logging
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import JSONResponse

from app.core.config import Settings
from app.core.database import create_sessions
from app.core.dependencies import LEDGER_LOGIN_ROUTE, require_private
from app.core.errors import AppError
from app.core.middleware import HttpGuard, JsonFormatter, problem
from app.core.runtime import resources
from app.modules.health.router import router as health_router
from app.modules.ledger.router import router as ledger_router


def configure_logging(settings: Settings) -> None:
    logger = logging.getLogger("app")
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter(settings.app_name, settings.app_env))
    logger.handlers[:] = [handler]
    logger.propagate = False
    logger.setLevel(settings.log_level)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    if (
        settings.app_env in {"production", "staging"}
        and settings.migration_database_url
    ):
        raise ValueError("Do not provide migration credentials to the API")
    telemetry = None
    if settings.otel_enabled:
        from app.integrations.telemetry import Telemetry, TraceMiddleware

        telemetry = Telemetry(settings.app_name, settings.app_env)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging(settings)
        async with AsyncExitStack() as stack:
            if telemetry is not None:
                await stack.enter_async_context(telemetry.lifecycle())
            app.state.runtime = await stack.enter_async_context(resources(settings))
            if settings.is_ledger:
                from app.modules.ledger.auth import LocalAuth

                state = app.state.runtime
                state.http_tokens = LocalAuth(create_sessions(state.engine))
            if not settings.is_ledger:
                from app.task_adapters import task_resources

                app.state.tasks = await stack.enter_async_context(
                    task_resources(app.state.runtime)
                )
            try:
                yield
            finally:
                if settings.is_ledger:
                    del app.state.runtime

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.app_debug,
        lifespan=lifespan,
        dependencies=[Depends(require_private)],
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url="/redoc" if settings.docs_enabled else None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
    )
    app.include_router(health_router)
    if settings.is_ledger:
        from app.modules.ledger.auth_router import router as auth_router

        app.include_router(ledger_router, prefix="/api/v1")
        app.include_router(auth_router, prefix="/api/v1")
    else:
        from app.task_adapters import register_tasks

        register_tasks(app, settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE"]
        if settings.is_ledger
        else ["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-Request-ID",
            "X-Correlation-ID",
        ],
        expose_headers=["X-Request-ID", "X-Correlation-ID"],
    )
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=settings.trusted_hosts, www_redirect=False
    )
    app.add_middleware(
        HttpGuard,
        max_body=settings.max_body_bytes,
        rate=settings.requests_per_minute,
        vercel_proxy=settings.vercel
        and settings.vercel_env in {"production", "preview"},
        hsts=settings.app_env in {"staging", "production"},
        observe=telemetry.observe if telemetry else None,
        login_route=LEDGER_LOGIN_ROUTE if settings.is_ledger else None,
    )
    if telemetry is not None:
        app.add_middleware(TraceMiddleware, telemetry=telemetry)

    @app.exception_handler(AppError)
    async def application_error(request: Request, error: AppError) -> JSONResponse:
        if error.status in {401, 403, 429}:
            logging.getLogger("app.security").info(
                "request_denied",
                extra={"request_id": request.state.request_id, "status": error.status},
            )
        return problem(error.status, error.code, str(error), request.state.request_id)

    @app.exception_handler(RequestValidationError)
    async def validation_error(
        request: Request, error: RequestValidationError
    ) -> JSONResponse:
        return problem(
            422,
            "validation_error",
            "The request contains invalid input.",
            request.state.request_id,
            errors=[
                {"location": list(item["loc"]), "type": item["type"]}
                for item in error.errors()
            ],
        )

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException) -> JSONResponse:
        response = problem(
            error.status_code,
            "http_error",
            "The HTTP request could not be processed.",
            request.state.request_id,
        )
        if error.headers:
            response.headers.update(error.headers)
        return response

    return app
