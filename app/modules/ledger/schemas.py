from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, ClassVar, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
    model_validator,
)

MAX_ID = 2**64 - 1
CENT = Decimal("0.01")
Label = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=191)
]
Identifier = Annotated[int, Field(gt=0, le=MAX_ID)]
InitialAmount = Annotated[Decimal, Field(max_digits=10, decimal_places=2)]


def nonzero(value: Decimal) -> Decimal:
    if value == 0:
        raise ValueError("The movement amount must be nonzero.")
    return value


MovementAmount = Annotated[
    Decimal, Field(max_digits=8, decimal_places=2), AfterValidator(nonzero)
]


def as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def as_money(value: Decimal) -> Decimal:
    return value.quantize(CENT)


UtcTimestamp = Annotated[datetime, AfterValidator(as_utc)]
Money = Annotated[Decimal, AfterValidator(as_money)]


def absent_if_empty(value: object) -> object:
    return None if value == "" else value


OptionalText = Annotated[str | None, BeforeValidator(absent_if_empty)]


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Patch(Payload):
    required_if_sent: ClassVar[tuple[str, ...]]

    @model_validator(mode="after")
    def check_fields(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Supply at least one field to update.")
        if any(
            field in self.model_fields_set and getattr(self, field) is None
            for field in self.required_if_sent
        ):
            raise ValueError("A required field cannot be null.")
        return self


class ClientCreate(Payload):
    first_name: Label
    last_name: Label
    phone: Label | None = None


class ClientUpdate(Patch):
    required_if_sent = ("first_name", "last_name")
    first_name: Label | None = None
    last_name: Label | None = None
    phone: Label | None = None


class AccountCreate(Payload):
    initial_amount: InitialAmount = Decimal("0.00")
    account_desc: Label | None = None


class AccountUpdate(Patch):
    required_if_sent = ("initial_amount",)
    initial_amount: InitialAmount | None = None
    account_desc: Label | None = None


class InputCreate(Payload):
    input_amount: MovementAmount
    input_desc: Label | None = None


class InputUpdate(Patch):
    required_if_sent = ("input_amount",)
    input_amount: MovementAmount | None = None
    input_desc: Label | None = None


class RecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: Identifier
    created_at: UtcTimestamp | None
    updated_at: UtcTimestamp | None


class ClientRead(RecordRead):
    first_name: str | None
    last_name: str | None
    phone: OptionalText


class AccountRead(RecordRead):
    client_id: Identifier
    initial_amount: Money
    account_desc: OptionalText
    balance: Money


class InputRead(RecordRead):
    account_id: Identifier
    input_amount: Money
    input_desc: OptionalText


class ClientBalance(BaseModel):
    client_id: Identifier
    balance: Money


class SessionRead(BaseModel):
    subject: str
    expires_at: int


Username = Annotated[
    str,
    StringConstraints(
        to_lower=True, min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$"
    ),
]


class Login(Payload):
    username: Username
    password: Annotated[SecretStr, Field(min_length=1, max_length=128)]


class LoginRead(BaseModel):
    access_token: str = Field(repr=False)
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 - HTTP authorization scheme
    expires_in: int


class Filters(Payload):
    limit: Annotated[int, Field(ge=1, le=100)] = 50
    before_id: Identifier | None = None


class Page[T: RecordRead](BaseModel):
    items: list[T]
    next_before_id: Identifier | None
