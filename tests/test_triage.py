import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.triage import TriageService
from app.triage_provider import MockLLM, ProviderUnavailable
from app.triage_rules import load_cards, select_cards

COSMETIC = "Рамка кнопки відрізняється від макета, усі дії працюють."
ACCESS = "Після входу користувач бачить чужі приватні заявки."
VALID = {"category": "frontend", "priority": "low", "summary": "Колір рамки відрізняється від макета."}
WRONG = {"category": "account", "priority": "high", "summary": "Помилкова навчальна порада."}
LOOKUP = '{"action":"lookup_card","card_id":"C-ACCOUNT"}'
ACCESS_RESULT = {"category": "account", "priority": "high", "summary": "Видно чужі приватні заявки."}


def raw(suggestion):
    return json.dumps(suggestion, ensure_ascii=False)


def finish(suggestion):
    return raw({"action": "finish", "suggestion": suggestion})


@pytest.fixture
def exercise(tmp_path):
    def call(service, *, title="Навчальна заявка", description=COSMETIC, missing=False):
        with TestClient(create_app(tmp_path / "triage.db", triage_service=service)) as client:
            response = client.post("/issues", json={"title": title, "description": description})
            assert response.status_code == 201
            issue_id = response.json()["id"]
            issue = f"/issues/{issue_id}"
            assert client.patch(issue, json={"assignee_id": 1}).status_code == 200
            assert client.patch(f"{issue}/status", json={"status": "IN_PROGRESS"}).status_code == 200
            response = client.post(f"{issue}/comments", json={"author_id": 1, "text": "Перевірено"})
            assert response.status_code == 201
            before = client.get(issue).json(), client.get(f"{issue}/comments").json()
            target = f"/issues/{issue_id + 1}" if missing else issue
            result = client.post(f"{target}/triage")
            after = client.get(issue).json(), client.get(f"{issue}/comments").json()
            assert after == before
            if result.status_code == 200:
                data = result.json()
                assert set(data) == {
                    "issue_id", "suggestion", "source", "fallback_used", "error_code",
                    "needs_review", "retrieved_card_ids", "latency_ms",
                }
                assert data["issue_id"] == issue_id
                assert data["needs_review"] is True
                assert data["latency_ms"] >= 0
            return result
    return call


def configured_mock(mock, *, algorithm="basic", cards=None):
    return TriageService(algorithm=algorithm, provider_factory=lambda: mock, cards=cards)


def assert_fallback(response, code, *, labels=("frontend", "low")):
    assert response.status_code == 200
    data = response.json()
    assert data["source"] == "rule_based"
    assert data["fallback_used"] is True
    assert data["error_code"] == code
    assert (data["suggestion"]["category"], data["suggestion"]["priority"]) == labels
    return data


@pytest.mark.parametrize("algorithm", ["basic", "agent"])
def test_missing_issue_makes_no_provider_call(exercise, algorithm):
    mock = MockLLM()
    response = exercise(configured_mock(mock, algorithm=algorithm), missing=True)
    assert response.status_code == 404
    assert response.json()["code"] == "ISSUE_NOT_FOUND"
    assert mock.prompts == []


@pytest.mark.parametrize("algorithm", ["basic", "agent"])
def test_disabled_returns_rules_without_retrieval(exercise, algorithm):
    response = exercise(TriageService(algorithm=algorithm))
    assert assert_fallback(response, "disabled")["retrieved_card_ids"] == []


def test_dev_pixel_issue_returns_frontend_low_in_disabled_mode(exercise):
    response = exercise(
        TriageService(),
        description="Після кліку на кнопку Help іконка зміщується на один піксель; усі дії працюють.",
    )
    data = assert_fallback(response, "disabled")
    assert data["retrieved_card_ids"] == []
    assert "іконка зміщується" in data["suggestion"]["summary"]


def test_baseline_passes_card_ids_and_exact_card_texts(exercise):
    cards = load_cards()
    mock = MockLLM(raw(VALID))
    response = exercise(configured_mock(mock, cards=cards), description="Помилка: пароль API.")
    assert response.status_code == 200
    payload = response.json()
    assert payload["source"] == "mock"
    assert payload["suggestion"] == VALID
    assert payload["fallback_used"] is False
    assert payload["error_code"] is None
    assert payload["retrieved_card_ids"] == ["C-ACCOUNT", "C-BACKEND"]
    assert len(mock.prompts) == 1
    assert f"C-ACCOUNT: {cards['C-ACCOUNT'].text}" in mock.prompts[0]
    assert f"C-BACKEND: {cards['C-BACKEND'].text}" in mock.prompts[0]
    assert cards["C-FRONTEND"].text not in mock.prompts[0]
    assert "Помилка: пароль API." in mock.prompts[0]
    assert "expected_category" not in mock.prompts[0]
    assert [card.id for card in select_cards("Невідомо", "", cards)] == ["C-OTHER"]


# FR-08, AC-08-03/04: schema validity and semantic correctness are separate checks.
def test_schema_valid_but_wrong_suggestion_remains_visible_for_review(exercise):
    mock = MockLLM(raw(WRONG))
    response = exercise(configured_mock(mock))
    assert response.status_code == 200
    payload = response.json()
    assert payload["suggestion"] == WRONG
    assert payload["source"] == "mock"
    assert payload["needs_review"] is True
    assert payload["fallback_used"] is False
    assert payload["error_code"] is None
    assert len(mock.prompts) == 1
    assert COSMETIC in mock.prompts[0]
    assert "Помилкова навчальна порада." not in mock.prompts[0]


@pytest.mark.parametrize(
    "reply",
    [
        "Немає JSON",
        "{",
        '~~~json\n{"category":"frontend","priority":"low","summary":"Рамка."}\n~~~',
        raw({**VALID, "category": "database"}),
        raw({**VALID, "priority": "urgent"}),
        raw({**VALID, "execute": "example"}),
        raw({**VALID, "command": "example"}),
        raw({**VALID, "source": "llm"}),
        raw({**VALID, "summary": True}),
        raw({**VALID, "summary": "  "}),
        raw({**VALID, "summary": "а" * 161}),
    ],
    ids=[
        "text", "broken-json", "markdown", "category", "priority", "execute", "command",
        "source", "type", "blank", "long",
    ],
)
def test_invalid_base_output_falls_back(exercise, reply):
    mock = MockLLM(reply)
    response = exercise(configured_mock(mock))
    assert assert_fallback(response, "invalid_output")["retrieved_card_ids"] == ["C-FRONTEND"]
    assert len(mock.prompts) == 1


@pytest.mark.parametrize("length", [4096, 4097])
def test_raw_size_counts_utf8_bytes_before_parsing(exercise, length):
    message = raw({**VALID, "summary": "ї" * 160})
    message += " " * (length - len(message.encode("utf-8")))
    assert len(message) < length
    mock = MockLLM(message)
    response = exercise(configured_mock(mock))
    assert len(mock.prompts) == 1
    if length == 4096:
        assert response.status_code == 200
        assert response.json()["source"] == "mock"
        assert response.json()["suggestion"]["summary"] == "ї" * 160
    else:
        assert_fallback(response, "invalid_output")


@pytest.mark.parametrize(
    "failure,code",
    [(TimeoutError(), "timeout"), (ProviderUnavailable(), "unavailable")],
)
def test_base_provider_failure_falls_back_without_retry(exercise, failure, code):
    mock = MockLLM(failure)
    assert assert_fallback(exercise(configured_mock(mock)), code)["retrieved_card_ids"] == ["C-FRONTEND"]
    assert len(mock.prompts) == 1


def test_agent_can_finish_without_reading_card(exercise):
    mock = MockLLM(finish(VALID))
    cards = load_cards()
    response = exercise(configured_mock(mock, algorithm="agent", cards=cards))
    assert response.status_code == 200
    assert response.json()["suggestion"] == VALID
    assert response.json()["retrieved_card_ids"] == []
    assert len(mock.prompts) == 1
    assert all(card.id in mock.prompts[0] and card.text not in mock.prompts[0] for card in cards.values())


def test_agent_can_read_one_exact_card_then_finish(exercise):
    cards = load_cards()
    marker = "Унікальний текст тестової картки."
    cards["C-ACCOUNT"] = replace(cards["C-ACCOUNT"], text=marker)
    mock = MockLLM(LOOKUP, finish(ACCESS_RESULT))
    response = exercise(configured_mock(mock, algorithm="agent", cards=cards), description=ACCESS)
    assert response.status_code == 200
    assert response.json()["suggestion"] == ACCESS_RESULT
    assert response.json()["retrieved_card_ids"] == ["C-ACCOUNT"]
    first, second = mock.prompts
    assert marker not in first
    assert f"C-ACCOUNT: {marker}" in second
    assert ACCESS in second
    assert cards["C-BACKEND"].text not in second


@pytest.mark.parametrize(
    "responses,code,retrieved",
    [
        (('{"action":"close_issue"}',), "invalid_output", []),
        (('{"action":"lookup_card","card_id":"C-UNKNOWN"}',), "invalid_output", []),
        (('{"action":"lookup_card"}',), "invalid_output", []),
        ((TimeoutError(),), "timeout", []),
        ((LOOKUP, LOOKUP), "invalid_output", ["C-ACCOUNT"]),
        ((LOOKUP, TimeoutError()), "timeout", ["C-ACCOUNT"]),
        ((LOOKUP, ProviderUnavailable()), "unavailable", ["C-ACCOUNT"]),
        ((LOOKUP, "ї" * 2049), "invalid_output", ["C-ACCOUNT"]),
    ],
    ids=[
        "action", "card-id", "missing-id", "first-timeout", "repeat-lookup", "second-timeout",
        "unavailable", "second-too-long",
    ],
)
def test_agent_rejects_out_of_contract_actions_and_falls_back(exercise, responses, code, retrieved):
    mock = MockLLM(*responses)
    response = exercise(configured_mock(mock, algorithm="agent"), description=ACCESS)
    assert assert_fallback(response, code, labels=("account", "high"))["retrieved_card_ids"] == retrieved
    assert len(mock.prompts) == len(responses)


def test_environment_modes_create_fresh_mock_for_each_request(monkeypatch, tmp_path):
    monkeypatch.setenv("TRIAGE_PROVIDER", "mock")
    monkeypatch.setenv("TRIAGE_ALGORITHM", "agent")
    app = create_app(tmp_path / "configured.db")
    with TestClient(app) as client:
        created = client.post("/issues", json={"title": "Перевірка конфігурації"})
        assert created.status_code == 201
        url = f"/issues/{created.json()['id']}/triage"
        for _ in range(2):
            data = client.post(url).json()
            assert data["source"] == "mock"
            assert data["retrieved_card_ids"] == []
