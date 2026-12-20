from pathlib import Path as FilePath
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.exceptions import RequestValidationError

from app import services
from app.schemas import (
    Comment,
    CommentCreate,
    Error,
    Issue,
    IssueCreate,
    IssueFilters,
    IssuePatch,
    StatusChange,
    User,
)
from app.triage import TriageResponse

router = APIRouter()

INVALID = {422: {"model": Error}}
ISSUE_ERRORS = {**INVALID, 404: {"model": Error}}
WRITE_ERRORS = {**ISSUE_ERRORS, 409: {"model": Error}}
IssueId = Annotated[str, Path(pattern=r"^[0-9]*[1-9][0-9]*$")]


def database_path(request: Request) -> FilePath:
    return request.app.state.db_path


DbPath = Annotated[FilePath, Depends(database_path)]


@router.get("/users", response_model=list[User])
def get_users(db_path: DbPath) -> list[dict]:
    return services.get_users(db_path)


@router.post("/issues", response_model=Issue, status_code=201, responses=INVALID)
def post_issue(payload: IssueCreate, db_path: DbPath) -> dict:
    return services.create_issue(db_path, payload)


@router.get("/issues", response_model=list[Issue], responses=INVALID)
def get_issues(
    filters: Annotated[IssueFilters, Query()], request: Request, db_path: DbPath
) -> list[dict]:
    duplicates = [
        {"loc": ("query", name), "msg": "Передайте фільтр лише один раз", "type": "value_error"}
        for name in ("status", "priority")
        if len(request.query_params.getlist(name)) > 1
    ]
    if duplicates:
        raise RequestValidationError(duplicates)
    return services.list_issues(db_path, filters)


@router.get("/issues/{id}", response_model=Issue, responses=ISSUE_ERRORS)
def get_issue(id: IssueId, db_path: DbPath) -> dict:
    return services.get_issue(db_path, id)


@router.patch("/issues/{id}", response_model=Issue, responses=WRITE_ERRORS)
def patch_issue(id: IssueId, changes: IssuePatch, db_path: DbPath) -> dict:
    return services.patch_issue(db_path, id, changes)


@router.patch("/issues/{id}/status", response_model=Issue, responses=WRITE_ERRORS)
def patch_status(id: IssueId, payload: StatusChange, db_path: DbPath) -> dict:
    return services.change_status(db_path, id, payload.status)


@router.post("/issues/{id}/comments", response_model=Comment, status_code=201, responses=ISSUE_ERRORS)
def post_comment(id: IssueId, payload: CommentCreate, db_path: DbPath) -> dict:
    return services.create_comment(db_path, id, payload)


@router.get("/issues/{id}/comments", response_model=list[Comment], responses=ISSUE_ERRORS)
def get_comments(id: IssueId, db_path: DbPath) -> list[dict]:
    return services.list_comments(db_path, id)


@router.post("/issues/{id}/triage", response_model=TriageResponse, responses=ISSUE_ERRORS)
def post_triage(id: IssueId, db_path: DbPath, request: Request) -> TriageResponse:
    issue = services.get_issue(db_path, id)
    return request.app.state.triage.recommend(
        issue["id"], issue["title"], issue["description"]
    ).response
