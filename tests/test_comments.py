from datetime import datetime

from fastapi.testclient import TestClient

from app.main import create_app


def create_issue(client):
    response = client.post("/issues", json={"title": "Sample issue"})
    assert response.status_code == 201
    return response.json()["id"]


def test_closed_issue_comments_preserve_authors_and_order(client):
    issue_id = create_issue(client)
    url = f"/issues/{issue_id}/comments"
    assert client.patch(f"/issues/{issue_id}/status", json={"status": "CLOSED"}).status_code == 200

    comments = []
    for author_id, text in [(1, "First comment"), (2, "Second comment")]:
        response = client.post(url, json={"author_id": author_id, "text": f" \t{text}\n "})
        assert response.status_code == 201
        comment = response.json()
        assert comment == {
            "id": comment["id"],
            "issue_id": issue_id,
            "author_id": author_id,
            "text": text,
            "created_at": comment["created_at"],
        }
        assert comment["id"] > 0
        datetime.strptime(comment["created_at"], "%Y-%m-%dT%H:%M:%SZ")
        comments.append(comment)

    other_issue_id = create_issue(client)
    other_url = f"/issues/{other_issue_id}/comments"
    assert client.post(other_url, json={"author_id": 1, "text": "Other issue"}).status_code == 201

    assert comments[0]["id"] < comments[1]["id"]
    response = client.get(url)
    assert response.status_code == 200
    assert response.json() == comments


def test_comment_boundaries_and_author_validation(client):
    url = f"/issues/{create_issue(client)}/comments"
    comments = []
    for text in ("x", "x" * 1000):
        response = client.post(url, json={"author_id": 1, "text": f" {text} "})
        assert response.status_code == 201
        assert response.json()["text"] == text
        comments.append(response.json())

    for field, value in [
        ("text", " \t\n"),
        ("text", "x" * 1001),
        ("text", None),
        ("text", 1),
        ("author_id", 3),
        ("author_id", True),
        ("author_id", "1"),
        ("author_id", 1.0),
        ("author_id", None),
        ("issue_id", 1),
    ]:
        payload = {"author_id": 1, "text": "Valid comment", field: value}
        response = client.post(url, json=payload)
        assert response.status_code == 422
        assert response.json()["code"] == "VALIDATION_ERROR"
        assert response.json()["details"][0]["field"] == f"body.{field}"

    assert client.get(url).json() == comments


def test_comments_distinguish_missing_issue_and_empty_collection(client):
    url = f"/issues/{create_issue(client)}/comments"
    response = client.get(url)
    assert response.status_code == 200
    assert response.json() == []

    payload = {"author_id": 1, "text": "Valid comment"}
    missing_url = "/issues/999/comments"
    for response in (client.get(missing_url), client.post(missing_url, json=payload)):
        assert response.status_code == 404
        assert response.json()["code"] == "ISSUE_NOT_FOUND"
        assert response.json()["details"] == []

    invalid_body = client.post(missing_url, json={"author_id": 1})
    assert invalid_body.status_code == 422
    assert invalid_body.json()["code"] == "VALIDATION_ERROR"
    assert invalid_body.json()["details"][0]["field"] == "body.text"

    invalid_url = "/issues/0/comments"
    for response in (client.get(invalid_url), client.post(invalid_url, json=payload)):
        assert response.status_code == 422
        assert response.json()["code"] == "VALIDATION_ERROR"
        assert response.json()["details"][0]["field"] == "path.id"


def test_issue_and_comment_survive_app_restart(tmp_path):
    db_path = tmp_path / "restart.db"
    with TestClient(create_app(db_path)) as client:
        issue_url = f"/issues/{create_issue(client)}"
        assigned = client.patch(issue_url, json={"assignee_id": 1})
        assert assigned.status_code == 200
        url = f"{issue_url}/comments"
        response = client.post(url, json={"author_id": 2, "text": "Persist this comment"})
        assert response.status_code == 201
        comment = response.json()
        closed = client.patch(f"{issue_url}/status", json={"status": "CLOSED"})
        assert closed.status_code == 200
        assert closed.json() == {**assigned.json(), "status": "CLOSED"}

    with TestClient(create_app(db_path)) as client:
        issue = client.get(issue_url)
        assert issue.status_code == 200
        assert issue.json() == closed.json()
        assert issue.json()["assignee_id"] == 1
        response = client.get(url)
        assert response.status_code == 200
        assert response.json() == [comment]
