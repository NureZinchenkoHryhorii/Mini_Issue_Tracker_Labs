from datetime import UTC, datetime
from pathlib import Path

from app import database
from app.schemas import IssueCreate


class IssueNotFound(Exception):
    pass


def created_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def get_users(path: Path) -> list[dict]:
    with database.connection(path) as db:
        return database.list_users(db)


def create_issue(path: Path, payload: IssueCreate) -> dict:
    with database.connection(path, write=True) as db:
        return database.insert_issue(db, payload.model_dump(), created_now())


def list_issues(path: Path) -> list[dict]:
    with database.connection(path) as db:
        return database.list_issues(db)


def require_issue(db, issue_id: str) -> dict:
    issue = database.find_issue(db, issue_id)
    if issue is None:
        raise IssueNotFound
    return issue


def get_issue(path: Path, issue_id: str) -> dict:
    with database.connection(path) as db:
        return require_issue(db, issue_id)
