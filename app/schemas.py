from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

Status = Literal["OPEN", "IN_PROGRESS", "CLOSED"]
Priority = Literal["low", "medium", "high"]
UserId = Annotated[int, Field(strict=True, ge=1, le=2)]
Description = Annotated[str, Field(max_length=2000)]


def trim_text(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


Title = Annotated[str, Field(min_length=3, max_length=120), BeforeValidator(trim_text)]


class IssueCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    title: Title
    description: Description = ""
    priority: Priority = "medium"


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


class ErrorDetail(BaseModel):
    field: str
    reason: str


class Error(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail]
