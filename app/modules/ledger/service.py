from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from decimal import Decimal

from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.sql import SQLColumnExpression

from app.core.errors import AppError
from app.core.principal import Principal
from app.modules.ledger.models import Account, Client, Input, Record
from app.modules.ledger.schemas import (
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
    Patch,
    RecordRead,
)

MANAGE_LEDGER = "ledger:manage"


def not_found(model: type[Record]) -> AppError:
    return AppError("not_found", f"{model.__name__} not found.", 404)


def has_children(message: str) -> AppError:
    return AppError("has_children", message, 409)


def window[*Columns](
    query: Select[*Columns], identifier: SQLColumnExpression[int], filters: Filters
) -> Select[*Columns]:
    if filters.before_id is not None:
        query = query.where(identifier < filters.before_id)
    return query.order_by(identifier.desc()).limit(filters.limit + 1)


def page[T: RecordRead](
    items: Sequence[T], filters: Filters, schema: type[Page[T]]
) -> Page[T]:
    visible = list(items[: filters.limit])
    return schema(
        items=visible,
        next_before_id=visible[-1].id if len(items) > filters.limit else None,
    )


def update_fields(record: Record, data: Patch) -> None:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(record, field, "" if value is None else value)


class Ledger:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    @staticmethod
    @asynccontextmanager
    async def authorized(
        actor: Principal, sessions: async_sessionmaker[AsyncSession]
    ) -> AsyncIterator[Ledger]:
        actor.require(MANAGE_LEDGER)
        try:
            async with sessions.begin() as session:
                yield Ledger(session)
        except IntegrityError as error:
            if getattr(error.orig, "sqlstate", None) == "23503":
                raise AppError(
                    "related_record", "A related record prevents this change.", 409
                ) from None
            raise
        except OperationalError, PoolTimeout:
            raise AppError(
                "ledger_unavailable", "The ledger is temporarily unavailable.", 503
            ) from None

    async def record[T: Record](
        self, model: type[T], identifier: int, *, lock: bool = False
    ) -> T:
        item = await self.session.get(model, identifier, with_for_update=lock)
        if item is None:
            raise not_found(model)
        return item

    async def insert(self, item: Record) -> None:
        self.session.add(item)
        await self.session.flush()

    async def clients(self, filters: Filters) -> Page[ClientRead]:
        rows = await self.session.scalars(window(select(Client), Client.id, filters))
        return page(
            [ClientRead.model_validate(row) for row in rows], filters, Page[ClientRead]
        )

    async def create_client(self, data: ClientCreate) -> ClientRead:
        client = Client(
            first_name=data.first_name, last_name=data.last_name, phone=data.phone or ""
        )
        await self.insert(client)
        return ClientRead.model_validate(client)

    async def client(self, client_id: int) -> ClientRead:
        return ClientRead.model_validate(await self.record(Client, client_id))

    async def update_client(self, client_id: int, data: ClientUpdate) -> ClientRead:
        client = await self.record(Client, client_id, lock=True)
        update_fields(client, data)
        await self.session.flush()
        return ClientRead.model_validate(client)

    async def delete_client(self, client_id: int) -> None:
        client = await self.record(Client, client_id, lock=True)
        if (
            await self.session.scalar(
                select(Account.id).where(Account.client_id == client_id).limit(1)
            )
            is not None
        ):
            raise has_children(
                "Remove the client's accounts before deleting the client."
            )
        await self.session.delete(client)

    @staticmethod
    def account_balance() -> SQLColumnExpression[Decimal]:
        movements = (
            select(func.sum(Input.input_amount))
            .where(Input.account_id == Account.id)
            .correlate(Account)
            .scalar_subquery()
        )
        return Account.initial_amount + func.coalesce(movements, Decimal("0.00"))

    async def client_balance(self, client_id: int) -> ClientBalance:
        await self.record(Client, client_id)
        balance = await self.session.scalar(
            select(func.sum(self.account_balance())).where(
                Account.client_id == client_id
            )
        )
        return ClientBalance(client_id=client_id, balance=balance or Decimal("0.00"))

    @staticmethod
    def read_account(account: Account, balance: Decimal) -> AccountRead:
        return AccountRead(
            id=account.id,
            created_at=account.created_at,
            updated_at=account.updated_at,
            account_desc=account.account_desc,
            client_id=account.client_id,
            initial_amount=account.initial_amount,
            balance=balance,
        )

    async def accounts(
        self, client_id: int | None, filters: Filters
    ) -> Page[AccountRead]:
        query = select(Account, self.account_balance())
        if client_id is not None:
            await self.record(Client, client_id)
            query = query.where(Account.client_id == client_id)
        rows = await self.session.execute(window(query, Account.id, filters))
        return page(
            [self.read_account(account, balance) for account, balance in rows],
            filters,
            Page[AccountRead],
        )

    async def create_account(self, client_id: int, data: AccountCreate) -> AccountRead:
        await self.record(Client, client_id, lock=True)
        account = Account(
            client_id=client_id,
            initial_amount=data.initial_amount,
            account_desc=data.account_desc or "",
        )
        await self.insert(account)
        return self.read_account(account, account.initial_amount)

    async def account(self, account_id: int) -> AccountRead:
        row = (
            await self.session.execute(
                select(Account, self.account_balance()).where(Account.id == account_id)
            )
        ).one_or_none()
        if row is None:
            raise not_found(Account)
        return self.read_account(*row)

    async def update_account(self, account_id: int, data: AccountUpdate) -> AccountRead:
        account = await self.record(Account, account_id, lock=True)
        update_fields(account, data)
        await self.session.flush()
        return await self.account(account_id)

    async def delete_account(self, account_id: int) -> None:
        account = await self.record(Account, account_id, lock=True)
        if (
            await self.session.scalar(
                select(Input.id).where(Input.account_id == account_id).limit(1)
            )
            is not None
        ):
            raise has_children(
                "Remove the account's movements before deleting the account."
            )
        await self.session.delete(account)

    async def client_inputs(self, client_id: int, filters: Filters) -> Page[InputRead]:
        await self.record(Client, client_id)
        return await self.list_inputs(
            select(Input).join(Account).where(Account.client_id == client_id), filters
        )

    async def account_inputs(
        self, account_id: int, filters: Filters
    ) -> Page[InputRead]:
        await self.record(Account, account_id)
        return await self.list_inputs(
            select(Input).where(Input.account_id == account_id), filters
        )

    async def list_inputs(
        self, query: Select[Input], filters: Filters
    ) -> Page[InputRead]:
        rows = await self.session.scalars(window(query, Input.id, filters))
        return page(
            [InputRead.model_validate(row) for row in rows], filters, Page[InputRead]
        )

    async def create_input(self, account_id: int, data: InputCreate) -> InputRead:
        await self.record(Account, account_id, lock=True)
        movement = Input(
            account_id=account_id,
            input_amount=data.input_amount,
            input_desc=data.input_desc or "",
        )
        await self.insert(movement)
        return InputRead.model_validate(movement)

    async def input(self, input_id: int) -> InputRead:
        return InputRead.model_validate(await self.record(Input, input_id))

    async def update_input(self, input_id: int, data: InputUpdate) -> InputRead:
        movement = await self.record(Input, input_id, lock=True)
        update_fields(movement, data)
        await self.session.flush()
        return InputRead.model_validate(movement)

    async def delete_input(self, input_id: int) -> None:
        await self.session.delete(await self.record(Input, input_id, lock=True))
