import pytest
from fastapi.testclient import TestClient

from app.main import create_app


def create_issue(client, **values):
    response = client.post("/issues", json={"title": "Sample issue", **values})
    assert response.status_code == 201
    return response.json()


def test_create_issue_normalizes_title_and_sets_defaults(client):
    issue = create_issue(client, title=" \t Bug \n ")
    assert issue == {
        "id": 1,
        "title": "Bug",
        "description": "",
        "priority": "medium",
        "status": "OPEN",
        "assignee_id": None,
        "created_at": issue["created_at"],
    }
    assert issue["created_at"].endswith("Z")


@pytest.mark.parametrize(("length", "code"), [(2, 422), (3, 201), (120, 201), (121, 422)])
def test_create_issue_title_length_boundaries(client, length, code):
    response = client.post("/issues", json={"title": f"  {'a' * length}  "})
    assert response.status_code == code
    if code == 422:
        assert client.get("/issues").json() == []
    else:
        assert response.json()["title"] == "a" * length


def test_create_issue_accepts_explicit_case_sensitive_priority(client):
    assert create_issue(client, priority="high")["priority"] == "high"
    for priority in ("High", None):
        response = client.post("/issues", json={"title": "Valid title", "priority": priority})
        assert response.status_code == 422
        assert response.json()["code"] == "VALIDATION_ERROR"
    assert len(client.get("/issues").json()) == 1


@pytest.mark.parametrize("field", ["status", "id", "created_at", "assignee_id", "extra"])
def test_creation_rejects_fields_owned_by_server(client, field):
    response = client.post("/issues", json={"title": "Valid title", field: 1})
    assert response.status_code == 422
    assert response.json()["details"][0]["field"] == f"body.{field}"


def test_issue_list_is_ordered_and_detail_matches(client):
    first = create_issue(client, title="First report")
    second = create_issue(client, title="Second report")
    assert client.get("/issues").json() == [first, second]
    assert client.get(f"/issues/{second['id']}").json() == second


def test_issue_reads_distinguish_empty_missing_and_invalid(client):
    assert client.get("/issues").json() == []
    missing = client.get("/issues/999")
    assert missing.status_code == 404
    assert missing.json()["code"] == "ISSUE_NOT_FOUND"
    for value in ("0", "abc", "1.5"):
        invalid = client.get(f"/issues/{value}")
        assert invalid.status_code == 422
        assert invalid.json()["details"][0]["field"] == "path.id"


def test_issue_survives_app_restart(tmp_path):
    db_path = tmp_path / "restart.db"
    with TestClient(create_app(db_path)) as client:
        issue = create_issue(client)
    with TestClient(create_app(db_path)) as client:
        assert client.get(f"/issues/{issue['id']}").json() == issue
        assert client.get("/users").json() == [
            {"id": 1, "name": "Agent A"},
            {"id": 2, "name": "Agent B"},
        ]
