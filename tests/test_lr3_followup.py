def test_patch_current_values_preserves_stored_issue(client):
    created = client.post(
        "/issues",
        json={"title": "Check current values", "description": "Original", "priority": "low"},
    )
    assert created.status_code == 201
    url = f"/issues/{created.json()['id']}"

    assigned = client.patch(url, json={"assignee_id": 2})
    assert assigned.status_code == 200
    before = assigned.json()
    assert before == {**created.json(), "assignee_id": 2}

    repeated = client.patch(url, json={"description": "Original", "priority": "low"})
    assert repeated.status_code == 200
    assert repeated.json() == before

    stored = client.get(url)
    assert stored.status_code == 200
    assert stored.json() == before


def test_create_with_oversized_description_preserves_issue_list(client):
    description = "x" * 2000
    accepted = client.post("/issues", json={"title": "Length allowed", "description": description})
    assert accepted.status_code == 201
    existing = accepted.json()
    assert existing["description"] == description

    rejected = client.post(
        "/issues",
        json={"title": "Length rejected", "description": description + "x"},
    )
    assert rejected.status_code == 422
    error = rejected.json()
    assert error["code"] == "VALIDATION_ERROR"
    assert [detail["field"] for detail in error["details"]] == ["body.description"]

    stored = client.get("/issues")
    assert stored.status_code == 200
    assert stored.json() == [existing]
