from fastapi import APIRouter

from app.core.database import database_ready
from app.core.dependencies import State
from app.core.errors import AppError

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
async def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
async def ready(state: State) -> dict[str, str]:
    if not await database_ready(state.engine, state.settings.database_connect_timeout):
        raise AppError("not_ready", "Service is not ready.", 503)
    return {"status": "ok"}
