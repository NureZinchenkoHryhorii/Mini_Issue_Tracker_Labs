import sqlite3
from contextlib import closing

from fastapi.testclient import TestClient

from app.main import create_app


def test_health_and_repeatable_startup(tmp_path):
    db_path = tmp_path / "tracker.db"

    for _ in range(2):
        with TestClient(create_app(db_path)) as client:
            response = client.get("/health")
            assert response.status_code == 200
            assert response.json() == {"status": "ok"}

    with closing(sqlite3.connect(db_path)) as db:
        assert db.execute("SELECT id, name FROM users ORDER BY id").fetchall() == [
            (1, "Agent A"), (2, "Agent B"),
        ]
