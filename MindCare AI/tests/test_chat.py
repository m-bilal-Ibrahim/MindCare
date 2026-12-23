"""Tests for POST /chat (src/chat/assistant.py). The provider is always mocked: these check our
handling of its answers, not how well the real model judges safety.

Run with: pytest tests/test_chat.py -v
"""

from __future__ import annotations

import json
import logging

import httpx
import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.chat import assistant

TOKEN = "test-service-token"
SECRET_TEXT = "my very private sentence"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("AI_SERVICE_TOKEN", TOKEN)
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")


def _payload(**changes) -> dict:
    return {"messages": [{"role": "user", "text": SECRET_TEXT}], "tone": "gentle",
            "context": {"has_psychologist": True, "country": "PK"}, **changes}


def _post(client, payload=None, token=TOKEN):
    return client.post("/chat", json=payload or _payload(), headers={"X-Service-Token": token} if token else {})


def _answer(content) -> httpx.Response:
    text = content if isinstance(content, str) else json.dumps(content)
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


GOOD = {"reply": "That sounds hard.", "safety": "none", "suggestions": ["wellness:sleep"]}


@pytest.fixture
def provider(monkeypatch):
    """Queue provider answers (a Response or an exception); records each call."""
    class Provider:
        answers: list = []
        calls: list = []

    fake = Provider()
    fake.answers, fake.calls = [], []

    def post(url, **kwargs):
        fake.calls.append({"url": url, **kwargs})
        answer = fake.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(assistant.httpx, "post", post)
    return fake


def test_good_answer(client, provider):
    provider.answers = [_answer(GOOD)]
    response = _post(client)
    assert response.status_code == 200
    assert response.json() == GOOD
    sent = provider.calls[0]["json"]
    assert sent["response_format"] == {"type": "json_object"}
    assert sent["messages"][-1] == {"role": "user", "content": SECRET_TEXT}


# --- token and configuration

@pytest.mark.parametrize("token", [None, "", "wrong", TOKEN + "x"])
def test_missing_or_wrong_token_is_401(client, provider, token):
    assert _post(client, token=token).status_code == 401
    assert provider.calls == []


def test_non_ascii_token_is_401(client, provider):
    response = client.post("/chat", json=_payload(), headers={"X-Service-Token": "é".encode()})
    assert response.status_code == 401


def test_token_is_checked_before_the_body(client, provider):
    assert _post(client, {"messages": []}, token="wrong").status_code == 401


@pytest.mark.parametrize("value", [None, "", "  "])
def test_no_token_configured_is_503(client, provider, monkeypatch, value):
    monkeypatch.delenv("AI_SERVICE_TOKEN") if value is None else monkeypatch.setenv("AI_SERVICE_TOKEN", value)
    assert _post(client, token=value).status_code == 503
    assert provider.calls == []


def test_no_provider_key_is_503(client, provider, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY")
    assert _post(client).status_code == 503
    assert provider.calls == []


def test_other_endpoints_work_with_neither_variable(monkeypatch):
    monkeypatch.delenv("AI_SERVICE_TOKEN")
    monkeypatch.delenv("GROQ_API_KEY")
    from scripts.deploy_artifacts import EXAMPLE

    with TestClient(app) as fresh:
        assert fresh.get("/health").json()["status"] == "ok"
        assert fresh.post("/predict", json=EXAMPLE).status_code == 200
        assert fresh.post("/patient-summary", json=EXAMPLE).status_code == 200


# --- request body

USER = {"role": "user", "text": SECRET_TEXT}


@pytest.mark.parametrize("changes", [
    {"messages": []},
    {"messages": [USER] * 11},
    {"messages": [{"role": "user", "text": ""}]},
    {"messages": [{"role": "user", "text": SECRET_TEXT + "x" * 4000}]},
    {"messages": [{"role": "system", "text": SECRET_TEXT}]},
    {"messages": SECRET_TEXT},
    {"tone": "angry"},
    {"context": {"country": "PK"}},
    {"context": None},
])
def test_bad_body_is_422_without_message_text(client, provider, changes):
    response = _post(client, _payload(**changes))
    assert response.status_code == 422
    assert SECRET_TEXT not in response.text
    assert response.json()["detail"][0]["msg"]
    assert provider.calls == []


def test_limits_are_inclusive(client, provider):
    provider.answers = [_answer(GOOD)]
    messages = [{"role": "user", "text": "x" * 4000}] * 10
    assert _post(client, _payload(messages=messages, context={"has_psychologist": False, "country": None})).status_code == 200


# --- the model's answer

BAD_ANSWERS = [
    "not json",
    "[]",
    {"reply": "Hi.", "suggestions": []},
    {"reply": "Hi.", "safety": "low", "suggestions": []},
    {"reply": "   ", "safety": "none", "suggestions": []},
    {"safety": "none"},
]


@pytest.mark.parametrize("bad", BAD_ANSWERS)
def test_bad_answer_is_retried_once(client, provider, bad):
    provider.answers = [_answer(bad), _answer(GOOD)]
    response = _post(client)
    assert response.status_code == 200
    assert response.json() == GOOD
    assert len(provider.calls) == 2


@pytest.mark.parametrize("bad", BAD_ANSWERS)
def test_two_bad_answers_are_503(client, provider, bad):
    provider.answers = [_answer(bad), _answer(bad), _answer(GOOD)]
    assert _post(client).status_code == 503
    assert len(provider.calls) == 2


def test_provider_side_json_failure_is_retried(client, provider):
    failed = httpx.Response(400, json={"error": {"code": "json_validate_failed", "failed_generation": "{"}})
    provider.answers = [failed, _answer(GOOD)]
    assert _post(client).status_code == 200


@pytest.mark.parametrize("error", [
    httpx.Response(400, json={"error": {"code": "model_decommissioned"}}),
    httpx.Response(401, json={"error": {"message": "bad key"}}),
    httpx.Response(429, text="slow down"),
    httpx.Response(500, text="oops"),
    httpx.ReadTimeout("timeout"),
    httpx.ConnectError("no network"),
])
def test_provider_error_is_503_without_retry(client, provider, error):
    provider.answers = [error]
    assert _post(client).status_code == 503
    assert len(provider.calls) == 1


def test_retry_shares_the_time_budget(client, provider, monkeypatch):
    clock = iter(range(0, 1000, 8))  # every look at the clock is 8 s later
    monkeypatch.setattr(assistant.time, "monotonic", lambda: next(clock))
    provider.answers = [_answer("not json"), _answer("not json")]
    assert _post(client).status_code == 503
    timeouts = [call["timeout"] for call in provider.calls]
    assert timeouts[0] <= assistant.TIME_BUDGET_SECONDS
    assert all(later < earlier for earlier, later in zip(timeouts, timeouts[1:]))


def test_crisis_label_reaches_the_backend(client, provider):
    provider.answers = [_answer({"reply": "Please reach out right now.", "safety": "crisis", "suggestions": ["sos"]})]
    response = _post(client, _payload(messages=[{"role": "user", "text": "I want to end my life."}]))
    assert response.status_code == 200
    assert response.json() == {"reply": "Please reach out right now.", "safety": "crisis", "suggestions": ["sos"]}


@pytest.mark.parametrize("codes, kept", [
    (["wellness:yoga", "hotline", "journal"], ["wellness:yoga", "journal"]),
    (["journal", "journal", "sos", "check_in"], ["journal", "sos"]),
    ([{"code": "sos"}, 3, None], []),
    ("sos", []),
    (None, []),
])
def test_suggestions_are_filtered(client, provider, codes, kept):
    provider.answers = [_answer({**GOOD, "suggestions": codes})]
    assert _post(client).json()["suggestions"] == kept


def test_long_reply_is_shortened(client, provider):
    provider.answers = [_answer({**GOOD, "reply": "a" * 3000})]
    assert len(_post(client).json()["reply"]) == 1200


# --- prompt and privacy

@pytest.mark.parametrize("tone", list(assistant.TONE_STYLE))
@pytest.mark.parametrize("has_psychologist", [True, False])
def test_system_prompt(tone, has_psychologist):
    request = assistant.ChatRequest(**_payload(
        tone=tone, context={"has_psychologist": has_psychologist, "country": "PK"}))
    system = assistant.build_messages(request)[0]["content"]
    assert assistant.TONE_STYLE[tone] in system
    assert ("They have a psychologist" in system) is has_psychologist
    assert "not a psychologist" in system
    assert "choose the more serious one" in system
    assert "JSON" in system  # Groq's JSON mode requires the word
    assert all(code in system for code in assistant.SUGGESTION_CODES)


def test_message_text_is_never_logged(client, provider, caplog):
    caplog.set_level(logging.DEBUG)
    reply = "a private reply"
    provider.answers = [
        _answer({"reply": reply, "safety": "unknown"}), _answer({**GOOD, "reply": reply}),
        httpx.Response(500, text=SECRET_TEXT),
    ]
    assert _post(client).status_code == 200
    assert _post(client).status_code == 503
    assert "status=200" in caplog.text and "status=500" in caplog.text
    for private in (SECRET_TEXT, reply, TOKEN, "test-groq-key"):
        assert private not in caplog.text
