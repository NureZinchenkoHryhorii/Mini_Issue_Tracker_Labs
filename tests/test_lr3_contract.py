import pytest


def create_issue(client, **values):
    response = client.post("/issues", json={"title": "Verify tracker", **values})
    assert response.status_code == 201
    return response.json()


# FR-01, контракт title та AC-01-01. Прямий апостроф є частиною назви.
@pytest.mark.parametrize("title", ["Save button", "O'Brien"])
def test_create_title_round_trip(client, title):
    issue = create_issue(client, title=title)
    assert issue["title"] == title
    stored = client.get(f"/issues/{issue['id']}")
    assert stored.status_code == 200
    assert stored.json()["title"] == title


# FR-03 / FR-05, AC-03-02 та AC-05-02. Відхилення змішаного PATCH атомарне.
def test_invalid_assignee_rejects_priority_change(client):
    issue = create_issue(client, priority="medium")
    url = f"/issues/{issue['id']}"
    assert client.patch(url, json={"assignee_id": 1}).status_code == 200
    before = client.get(url)
    assert before.status_code == 200
    assert before.json() == {**issue, "assignee_id": 1}
    response = client.patch(url, json={"priority": "high", "assignee_id": 999})
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert response.json()["details"][0]["field"] == "body.assignee_id"
    after = client.get(url)
    assert after.status_code == 200
    assert after.json() == before.json()


# FR-03, AC-03-01/02 і контракт description. Перевірка межі у PATCH.
@pytest.mark.parametrize(("length", "code"), [(2000, 200), (2001, 422)])
def test_patch_description_length_boundary(client, length, code):
    issue = create_issue(client, description="Before")
    url = f"/issues/{issue['id']}"
    description = " " + "x" * (length - 2) + " "
    response = client.patch(url, json={"description": description})
    assert response.status_code == code
    expected = {**issue, "description": description} if code == 200 else issue
    stored = client.get(url)
    assert stored.status_code == 200
    assert stored.json() == expected


# FR-04, AC-04-03. Повторний GET підтверджує збережений стан і поля.
@pytest.mark.parametrize("status", ["OPEN", "IN_PROGRESS", "CLOSED"])
def test_repeating_status_preserves_stored_issue(client, status):
    issue = create_issue(client, description="Preserved", priority="low")
    url = f"/issues/{issue['id']}"
    assert client.patch(url, json={"assignee_id": 2}).status_code == 200
    assert client.patch(f"{url}/status", json={"status": status}).status_code == 200
    stored = client.get(url)
    assert stored.status_code == 200
    before = stored.json()
    assert before == {**issue, "assignee_id": 2, "status": status}
    response = client.patch(f"{url}/status", json={"status": status})
    assert response.status_code == 200
    assert response.json() == before
    stored = client.get(url)
    assert stored.status_code == 200
    assert stored.json() == before
