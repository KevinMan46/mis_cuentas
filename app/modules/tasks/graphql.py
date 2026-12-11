import logging
from collections.abc import Awaitable, Callable
from typing import TypeVar
from uuid import UUID

import strawberry
from fastapi import Request
from graphql import GraphQLError, ValidationContext, ValidationRule
from graphql.language import FieldNode, OperationDefinitionNode
from pydantic import ValidationError
from starlette.routing import WebSocketRoute
from strawberry.extensions import (
    AddValidationRules,
    DisableIntrospection,
    MaskErrors,
    QueryDepthLimiter,
    SchemaExtension,
)
from strawberry.fastapi import BaseContext, GraphQLRouter
from strawberry.types import ExecutionContext, Info

from app.core.config import Settings
from app.core.dependencies import authenticate_request
from app.core.errors import AppError
from app.core.principal import Principal
from app.modules.tasks.dependencies import tasks
from app.modules.tasks.schemas import TaskCreate, TaskFilters, TaskRead, TaskStatus
from app.modules.tasks.service import TaskService

T = TypeVar("T")
strawberry.enum(TaskStatus)


class QueryBudget(ValidationRule):
    def __init__(self, context: ValidationContext) -> None:
        super().__init__(context)
        self.fields = 0
        self.aliases = 0
        self.operations = 0
        self.cost = 0

    def enter_field(self, node: FieldNode, *_args: object) -> None:
        self.fields += 1
        self.aliases += int(node.alias is not None)
        cost = 100 if node.name.value == "tasks" else 1
        self.cost += cost
        if (
            self.fields == 51
            or (node.alias and self.aliases == 9)
            or self.cost - cost <= 250 < self.cost
        ):
            self.report_error(GraphQLError("Query budget exceeded.", node))

    def enter_operation_definition(
        self, node: OperationDefinitionNode, *_args: object
    ) -> None:
        self.operations += 1
        if self.operations == 2:
            self.report_error(GraphQLError("Submit one operation per request.", node))


class NoFragmentSpreads(ValidationRule):
    def enter_fragment_spread(self, node: FieldNode, *_args: object) -> None:
        self.report_error(
            GraphQLError("Named fragment spreads are disabled on this endpoint.", node)
        )


class Context(BaseContext):
    def __init__(self, request: Request) -> None:
        super().__init__()
        self.http_request = request
        self.tasks = tasks(request)

    async def execute(
        self, operation: Callable[[TaskService, Principal], Awaitable[T]]
    ) -> T:
        try:
            actor = await authenticate_request(self.http_request)
            return await operation(self.tasks.service, actor)
        except AppError as error:
            raise GraphQLError(str(error), extensions={"code": error.code}) from None
        except ValidationError:
            raise GraphQLError(
                "Invalid input.", extensions={"code": "validation_error"}
            ) from None


@strawberry.type
class TaskNode:
    id: UUID
    title: str
    description: str | None
    status: str

    @classmethod
    def from_task(cls, task: TaskRead) -> TaskNode:
        return cls(
            id=task.id,
            title=task.title,
            description=task.description,
            status=task.status,
        )


@strawberry.type
class TaskPageNode:
    items: list[TaskNode]
    next_offset: int | None


@strawberry.input
class CreateTaskInput:
    title: str
    description: str | None = None


@strawberry.type
class Query:
    @strawberry.field
    async def task(self, info: Info[Context, None], id: UUID) -> TaskNode:
        return TaskNode.from_task(
            await info.context.execute(lambda service, actor: service.get(actor, id))
        )

    @strawberry.field
    async def tasks(
        self, info: Info[Context, None], limit: int = 20, offset: int = 0
    ) -> TaskPageNode:
        page = await info.context.execute(
            lambda service, actor: service.list(
                actor, TaskFilters(limit=limit, offset=offset)
            )
        )
        return TaskPageNode(
            items=[TaskNode.from_task(task) for task in page.items],
            next_offset=page.next_offset,
        )


@strawberry.type
class Mutation:
    @strawberry.mutation
    async def create_task(
        self, info: Info[Context, None], data: CreateTaskInput
    ) -> TaskNode:
        task = await info.context.execute(
            lambda service, actor: service.create(
                actor, TaskCreate(title=data.title, description=data.description)
            )
        )
        return TaskNode.from_task(task)

    @strawberry.mutation
    async def transition_task(
        self,
        info: Info[Context, None],
        id: UUID,
        status: TaskStatus,
    ) -> TaskNode:
        task = await info.context.execute(
            lambda service, actor: service.transition(actor, id, status)
        )
        return TaskNode.from_task(task)


async def context(request: Request) -> Context:
    return Context(request)


def mask_unexpected(error: GraphQLError) -> bool:
    return error.original_error is not None and not (
        isinstance(error.original_error, GraphQLError)
        and "code" in (error.original_error.extensions or {})
    )


class SafeSchema(strawberry.Schema):
    def process_errors(
        self,
        errors: list[GraphQLError],
        execution_context: ExecutionContext | None = None,
    ) -> None:
        for error in errors:
            if mask_unexpected(error):
                logging.getLogger(__name__).error("graphql_execution_failed")


def graphql_router(settings: Settings) -> GraphQLRouter:
    extensions: list[Callable[[], SchemaExtension]] = [
        lambda: AddValidationRules([QueryBudget, NoFragmentSpreads]),
        lambda: QueryDepthLimiter(max_depth=5),
        lambda: MaskErrors(should_mask_error=mask_unexpected),
    ]
    if not settings.graphql_introspection:
        extensions.append(DisableIntrospection)
    router = GraphQLRouter(
        SafeSchema(query=Query, mutation=Mutation, extensions=extensions),
        context_getter=context,
        graphql_ide="graphiql" if settings.graphql_ide else None,
        allow_queries_via_get=False,
    )
    router.routes[:] = [
        route for route in router.routes if not isinstance(route, WebSocketRoute)
    ]
    return router
