from typing import Annotated, cast

from fastapi import APIRouter, Depends, Request

from app.core.dependencies import Actor, State
from app.modules.ledger.auth import LocalAuth
from app.modules.ledger.schemas import Login, LoginRead, SessionRead
from app.modules.ledger.service import MANAGE_LEDGER

router = APIRouter(prefix="/auth", tags=["auth"])


def local_auth(state: State) -> LocalAuth:
    return cast(LocalAuth, state.http_tokens)


Auth = Annotated[LocalAuth, Depends(local_auth)]


@router.post("/login")
async def login(data: Login, auth: Auth) -> LoginRead:
    return await auth.login(data)


@router.get("/me")
async def current_session(actor: Actor) -> SessionRead:
    actor.require(MANAGE_LEDGER)
    return SessionRead(subject=actor.subject, expires_at=actor.expires_at)


@router.post("/logout", status_code=204)
async def logout(request: Request, actor: Actor, auth: Auth) -> None:
    actor.require(MANAGE_LEDGER)
    await auth.logout(request.headers.get("authorization"))
