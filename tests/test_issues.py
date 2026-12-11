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


@pytest.mark.parametrize("initial", ["OPEN", "IN_PROGRESS"])
def test_patch_preserves_omitted_fields(client, initial):
    issue = create_issue(client, description="Remember me", priority="high")
    url = f"/issues/{issue['id']}"
    issue = client.patch(f"{url}/status", json={"status": initial}).json()
    updated = client.patch(url, json={"title": "  Edited title  "})
    assert updated.status_code == 200
    expected = {**issue, "title": "Edited title"}
    assert updated.json() == expected
    assert client.get(url).json() == expected
    cleared = client.patch(url, json={"description": ""})
    assert cleared.status_code == 200
    assert cleared.json() == {**expected, "description": ""}


@pytest.mark.parametrize("field", ["priority", "title", "description"])
def test_patch_rejects_mixed_valid_and_invalid_changes_atomically(client, field):
    issue = create_issue(client, priority="high")
    url = f"/issues/{issue['id']}"
    response = client.patch(url, json={"assignee_id": 1, field: None})
    assert response.status_code == 422
    assert response.json()["details"][0]["field"] == f"body.{field}"
    assert client.get(url).json() == issue


@pytest.mark.parametrize("data", [{}, {"unknown": 1}, {"status": "CLOSED"}, {"created_at": "x"}])
def test_patch_rejects_empty_and_forbidden_fields(client, data):
    issue = create_issue(client)
    url = f"/issues/{issue['id']}"
    assert client.patch(url, json=data).status_code == 422
    assert client.get(url).json() == issue


def test_patch_rejects_closed_edit(client):
    issue = create_issue(client)
    url = f"/issues/{issue['id']}"
    closed = client.patch(f"{url}/status", json={"status": "CLOSED"}).json()
    assert client.patch(url, json={"title": "Edited title"}).status_code == 409
    assert client.get(url).json() == closed


@pytest.mark.parametrize(
    ("current", "target"),
    [("OPEN", "IN_PROGRESS"), ("OPEN", "CLOSED"), ("IN_PROGRESS", "CLOSED")],
)
def test_status_allows_each_forward_transition(client, current, target):
    issue = create_issue(client)
    url = f"/issues/{issue['id']}"
    assert client.patch(f"{url}/status", json={"status": current}).status_code == 200
    response = client.patch(f"{url}/status", json={"status": target})
    assert response.status_code == 200
    assert response.json() == {**issue, "status": target}
    assert client.get(url).json() == response.json()


@pytest.mark.parametrize(
    ("current", "target"),
    [("IN_PROGRESS", "OPEN"), ("CLOSED", "OPEN"), ("CLOSED", "IN_PROGRESS")],
)
def test_status_rejects_each_forbidden_transition(client, current, target):
    issue = create_issue(client)
    url = f"/issues/{issue['id']}"
    assert client.patch(f"{url}/status", json={"status": current}).status_code == 200
    response = client.patch(f"{url}/status", json={"status": target})
    assert response.status_code == 409
    assert response.json()["code"] == "STATE_CONFLICT"
    assert client.get(url).json() == {**issue, "status": current}


@pytest.mark.parametrize("status", ["OPEN", "IN_PROGRESS", "CLOSED"])
def test_repeating_each_current_status_is_successful_and_unchanged(client, status):
    issue = create_issue(client)
    url = f"/issues/{issue['id']}/status"
    first = client.patch(url, json={"status": status})
    second = client.patch(url, json={"status": status})
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json() == {**issue, "status": status}


def test_assign_reassign_and_clear_assignee(client):
    issue = create_issue(client)
    url = f"/issues/{issue['id']}"
    for user in (1, 2, None):
        response = client.patch(url, json={"assignee_id": user})
        assert response.status_code == 200
        assert response.json() == {**issue, "assignee_id": user}


def test_reject_unknown_assignee_and_closed_assignment(client):
    issue = create_issue(client)
    url = f"/issues/{issue['id']}"
    assigned = client.patch(url, json={"assignee_id": 2}).json()
    assert client.patch(url, json={"assignee_id": 3}).status_code == 422
    assert client.get(url).json() == assigned
    closed = client.patch(f"{url}/status", json={"status": "CLOSED"}).json()
    assert client.patch(url, json={"assignee_id": 1}).status_code == 409
    assert client.get(url).json() == closed


@pytest.mark.parametrize("body", [[], {"assignee_id": True}, {"assignee_id": "1"}, {"assignee_id": 1.0}])
def test_invalid_json_shape_and_boolean_id_preserve_data(client, body):
    issue = create_issue(client)
    url = f"/issues/{issue['id']}"
    response = client.patch(url, json=body)
    assert response.status_code == 422
    assert set(response.json()) == {"code", "message", "details"}
    assert client.get(url).json() == issue


def test_validation_precedes_existence_and_state(client):
    issue = create_issue(client)
    url = f"/issues/{issue['id']}"
    assert client.patch(f"{url}/status", json={"status": "CLOSED"}).status_code == 200
    assert client.patch(url, json={"title": None}).status_code == 422
    assert client.patch("/issues/999", json={}).status_code == 422
    assert client.patch("/issues/999", json={"title": "Valid title"}).status_code == 404
    assert client.patch("/issues/999/status", json={"status": "OPEN"}).status_code == 404
