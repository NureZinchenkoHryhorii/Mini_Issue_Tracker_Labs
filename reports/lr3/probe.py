"""Record the three card observations against an isolated copy of the app."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from app.main import create_app


def create_issue(client, title="Save button"):
    response = client.post("/issues", json={"title": title})
    assert response.status_code == 201, response.text
    return f"/issues/{response.json()['id']}"


def observe_m1(client):
    url = create_issue(client)
    assert client.patch(f"{url}/status", json={"status": "CLOSED"}).status_code == 200
    before = client.get(url).json()["status"]
    response = client.patch(f"{url}/status", json={"status": "OPEN"})
    return {"before": before, "patch": response.status_code, "after": client.get(url).json()["status"]}


def observe_m2(client):
    url = create_issue(client)
    assert client.patch(url, json={"assignee_id": 1}).status_code == 200

    def snapshot():
        issue = client.get(url).json()
        return {key: issue[key] for key in ("priority", "assignee_id")}

    before = snapshot()
    response = client.patch(url, json={"priority": "high", "assignee_id": 999})
    return {"before": before, "patch": response.status_code, "after": snapshot()}


def observe_m3(client):
    results = {}
    for title in ("Save button", "O'Brien"):
        response = client.post("/issues", json={"title": title})
        assert response.status_code == 201, response.text
        stored = client.get(f"/issues/{response.json()['id']}")
        assert stored.status_code == 200
        results[title] = {"post": response.status_code, "get_title": stored.json()["title"]}
    return results


def main():
    probes = {"m1": observe_m1, "m2": observe_m2, "m3": observe_m3}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("card", choices=probes)
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        with TestClient(create_app(Path(directory) / "probe.db")) as client:
            print(json.dumps(probes[args.card](client), ensure_ascii=False))


if __name__ == "__main__":
    main()
