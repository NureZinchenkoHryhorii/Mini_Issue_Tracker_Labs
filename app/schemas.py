from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    with_config,
)
from typing_extensions import TypedDict

Status = Literal["OPEN", "IN_PROGRESS", "CLOSED"]
Priority = Literal["low", "medium", "high"]
UserId = Annotated[int, Field(strict=True, ge=1, le=2)]
Description = Annotated[str, Field(max_length=2000)]


def trim_text(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


Title = Annotated[str, Field(min_length=3, max_length=120), BeforeValidator(trim_text)]
CommentText = Annotated[str, Field(min_length=1, max_length=1000), BeforeValidator(trim_text)]


class IssueCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    title: Title
    description: Description = ""
    priority: Priority = "medium"


class IssueFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Status | None = None
    priority: Priority | None = None


@with_config(ConfigDict(extra="forbid", strict=True))
class IssueChanges(TypedDict, total=False):
    title: Title
    description: Description
    priority: Priority
    assignee_id: UserId | None


def require_changes(values: IssueChanges) -> IssueChanges:
    if not values:
        raise ValueError("Передайте щонайменше одне поле для зміни")
    return values


IssuePatch = Annotated[IssueChanges, AfterValidator(require_changes)]


class StatusChange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    status: Status


class CommentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    author_id: UserId
    text: CommentText


class User(BaseModel):
    id: int
    name: str


class Issue(BaseModel):
    id: int
    title: str
    description: str
    priority: Priority
    status: Status
    assignee_id: UserId | None
    created_at: str


class Comment(BaseModel):
    id: int
    issue_id: int
    author_id: UserId
    text: str
    created_at: str


class ErrorDetail(BaseModel):
    field: str
    reason: str


class Error(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail]
