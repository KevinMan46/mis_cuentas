from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from app.core.database import create_sessions
from app.core.dependencies import Actor, State
from app.modules.ledger.schemas import (
    MAX_ID,
    AccountCreate,
    AccountRead,
    AccountUpdate,
    ClientBalance,
    ClientCreate,
    ClientRead,
    ClientUpdate,
    Filters,
    InputCreate,
    InputRead,
    InputUpdate,
    Page,
)
from app.modules.ledger.service import Ledger

router = APIRouter()
ResourceId = Annotated[int, Path(gt=0, le=MAX_ID)]
Search = Annotated[Filters, Query()]


async def ledger(actor: Actor, state: State) -> AsyncIterator[Ledger]:
    async with Ledger.authorized(actor, create_sessions(state.engine)) as service:
        yield service


Service = Annotated[Ledger, Depends(ledger, scope="function")]


@router.post("/clients", status_code=201, tags=["clients"])
async def create_client(data: ClientCreate, service: Service) -> ClientRead:
    return await service.create_client(data)


@router.get("/clients", tags=["clients"])
async def list_clients(filters: Search, service: Service) -> Page[ClientRead]:
    return await service.clients(filters)


@router.get("/clients/{client_id}", tags=["clients"])
async def get_client(client_id: ResourceId, service: Service) -> ClientRead:
    return await service.client(client_id)


@router.patch("/clients/{client_id}", tags=["clients"])
async def update_client(
    client_id: ResourceId, data: ClientUpdate, service: Service
) -> ClientRead:
    return await service.update_client(client_id, data)


@router.delete("/clients/{client_id}", status_code=204, tags=["clients"])
async def delete_client(client_id: ResourceId, service: Service) -> None:
    await service.delete_client(client_id)


@router.get("/clients/{client_id}/balance", tags=["clients"])
async def get_client_balance(client_id: ResourceId, service: Service) -> ClientBalance:
    return await service.client_balance(client_id)


@router.get("/clients/{client_id}/inputs", tags=["inputs"])
async def list_client_inputs(
    client_id: ResourceId, filters: Search, service: Service
) -> Page[InputRead]:
    return await service.client_inputs(client_id, filters)


@router.post("/clients/{client_id}/accounts", status_code=201, tags=["accounts"])
async def create_account(
    client_id: ResourceId, data: AccountCreate, service: Service
) -> AccountRead:
    return await service.create_account(client_id, data)


@router.get("/clients/{client_id}/accounts", tags=["accounts"])
async def list_client_accounts(
    client_id: ResourceId, filters: Search, service: Service
) -> Page[AccountRead]:
    return await service.accounts(client_id, filters)


@router.get("/accounts", tags=["accounts"])
async def list_accounts(filters: Search, service: Service) -> Page[AccountRead]:
    return await service.accounts(None, filters)


@router.get("/accounts/{account_id}", tags=["accounts"])
async def get_account(account_id: ResourceId, service: Service) -> AccountRead:
    return await service.account(account_id)


@router.patch("/accounts/{account_id}", tags=["accounts"])
async def update_account(
    account_id: ResourceId, data: AccountUpdate, service: Service
) -> AccountRead:
    return await service.update_account(account_id, data)


@router.delete("/accounts/{account_id}", status_code=204, tags=["accounts"])
async def delete_account(account_id: ResourceId, service: Service) -> None:
    await service.delete_account(account_id)


@router.post("/accounts/{account_id}/inputs", status_code=201, tags=["inputs"])
async def create_input(
    account_id: ResourceId, data: InputCreate, service: Service
) -> InputRead:
    return await service.create_input(account_id, data)


@router.get("/accounts/{account_id}/inputs", tags=["inputs"])
async def list_account_inputs(
    account_id: ResourceId, filters: Search, service: Service
) -> Page[InputRead]:
    return await service.account_inputs(account_id, filters)


@router.get("/inputs/{input_id}", tags=["inputs"])
async def get_input(input_id: ResourceId, service: Service) -> InputRead:
    return await service.input(input_id)


@router.patch("/inputs/{input_id}", tags=["inputs"])
async def update_input(
    input_id: ResourceId, data: InputUpdate, service: Service
) -> InputRead:
    return await service.update_input(input_id, data)


@router.delete("/inputs/{input_id}", status_code=204, tags=["inputs"])
async def delete_input(input_id: ResourceId, service: Service) -> None:
    await service.delete_input(input_id)
