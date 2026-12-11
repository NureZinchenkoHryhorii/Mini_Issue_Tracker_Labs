import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY CHECK (id IN (1, 2)),
    name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS issues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    priority TEXT NOT NULL CHECK (priority IN ('low', 'medium', 'high')),
    status TEXT NOT NULL CHECK (status IN ('OPEN', 'IN_PROGRESS', 'CLOSED')),
    assignee_id INTEGER REFERENCES users (id),
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    issue_id INTEGER NOT NULL REFERENCES issues (id),
    author_id INTEGER NOT NULL REFERENCES users (id),
    text TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

USERS = ((1, "Agent A"), (2, "Agent B"))


@contextmanager
def connection(path: Path, *, write: bool = False):
    with closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        with db:
            if write:
                # Lock before reading state so its validation and update are atomic.
                db.execute("BEGIN IMMEDIATE")
            yield db


def initialize(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with connection(path) as db:
        db.executescript(SCHEMA)
        db.executemany(
            "INSERT INTO users (id, name) VALUES (?, ?) ON CONFLICT (id) DO NOTHING",
            USERS,
        )


def list_users(db: sqlite3.Connection) -> list[dict]:
    return [dict(row) for row in db.execute("SELECT id, name FROM users ORDER BY id")]


def insert_issue(db: sqlite3.Connection, values: dict, created_at: str) -> dict:
    row = db.execute(
        """
        INSERT INTO issues (title, description, priority, status, created_at)
        VALUES (:title, :description, :priority, 'OPEN', :created_at)
        RETURNING *
        """,
        {**values, "created_at": created_at},
    ).fetchone()
    return dict(row)


def list_issues(db: sqlite3.Connection) -> list[dict]:
    return [dict(row) for row in db.execute("SELECT * FROM issues ORDER BY id")]


def find_issue(db: sqlite3.Connection, issue_id: str) -> dict | None:
    row = db.execute("SELECT * FROM issues WHERE id = ?", (issue_id,)).fetchone()
    return dict(row) if row is not None else None


def update_issue(db: sqlite3.Connection, issue: dict) -> None:
    db.execute(
        """
        UPDATE issues
        SET title = :title, description = :description, priority = :priority,
            assignee_id = :assignee_id
        WHERE id = :id
        """,
        issue,
    )


def update_status(db: sqlite3.Connection, issue_id: int, status: str) -> None:
    db.execute("UPDATE issues SET status = ? WHERE id = ?", (status, issue_id))


def insert_comment(
    db: sqlite3.Connection, issue_id: int, author_id: int, text: str, created_at: str
) -> dict:
    row = db.execute(
        """
        INSERT INTO comments (issue_id, author_id, text, created_at)
        VALUES (?, ?, ?, ?)
        RETURNING *
        """,
        (issue_id, author_id, text, created_at),
    ).fetchone()
    return dict(row)


def list_comments(db: sqlite3.Connection, issue_id: int) -> list[dict]:
    rows = db.execute("SELECT * FROM comments WHERE issue_id = ? ORDER BY id", (issue_id,))
    return [dict(row) for row in rows]
