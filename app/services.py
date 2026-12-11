from datetime import UTC, datetime
from pathlib import Path

from app import database
from app.schemas import (
    CommentCreate,
    IssueChanges,
    IssueCreate,
    IssueFilters,
    Priority,
    Status,
)

TRANSITIONS = {
    "OPEN": {"IN_PROGRESS", "CLOSED"},
    "IN_PROGRESS": {"CLOSED"},
    "CLOSED": set(),
}


class IssueNotFound(Exception):
    pass


class StateConflict(Exception):
    def __init__(self, field: str, reason: str) -> None:
        self.field = field
        self.reason = reason
        super().__init__(reason)


def created_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def get_users(path: Path) -> list[dict]:
    with database.connection(path) as db:
        return database.list_users(db)


def create_issue(path: Path, payload: IssueCreate) -> dict:
    with database.connection(path, write=True) as db:
        return database.insert_issue(db, payload.model_dump(), created_now())


def matches_status(issue: dict, value: Status | None) -> bool:
    return value is None or issue["status"] == value


def matches_priority(issue: dict, value: Priority | None) -> bool:
    return value is None or issue["priority"] == value


def list_issues(path: Path, filters: IssueFilters) -> list[dict]:
    with database.connection(path) as db:
        issues = database.list_issues(db)
    return [
        issue for issue in issues
        if matches_status(issue, filters.status) and matches_priority(issue, filters.priority)
    ]


def require_issue(db, issue_id: str) -> dict:
    issue = database.find_issue(db, issue_id)
    if issue is None:
        raise IssueNotFound
    return issue


def get_issue(path: Path, issue_id: str) -> dict:
    with database.connection(path) as db:
        return require_issue(db, issue_id)


def patch_issue(path: Path, issue_id: str, changes: IssueChanges) -> dict:
    with database.connection(path, write=True) as db:
        issue = require_issue(db, issue_id)
        if issue["status"] == "CLOSED":
            raise StateConflict("body", "Закриту заявку не можна редагувати")
        updated = {**issue, **changes}
        if updated != issue:
            database.update_issue(db, updated)
        return updated


def change_status(path: Path, issue_id: str, status: Status) -> dict:
    with database.connection(path, write=True) as db:
        issue = require_issue(db, issue_id)
        current = issue["status"]
        if status == current:
            return issue
        if status not in TRANSITIONS[current]:
            raise StateConflict("body.status", f"Перехід {current} → {status} заборонений")
        database.update_status(db, issue["id"], status)
        return {**issue, "status": status}


def create_comment(path: Path, issue_id: str, payload: CommentCreate) -> dict:
    with database.connection(path, write=True) as db:
        issue = require_issue(db, issue_id)
        return database.insert_comment(
            db, issue["id"], payload.author_id, payload.text, created_now()
        )


def list_comments(path: Path, issue_id: str) -> list[dict]:
    with database.connection(path) as db:
        issue = require_issue(db, issue_id)
        return database.list_comments(db, issue["id"])
