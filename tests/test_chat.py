import json

import httpx
import pytest

from chat import SYSTEM_PROMPT, TIMEOUT, ChatError, ChatSession


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    for name, value in {
        "LLM_BASE_URL": "https://example.invalid/v1/",
        "LLM_MODEL": "demo",
        "LLM_API_KEY": "test-only",
    }.items():
        monkeypatch.setenv(name, value)


def answer(text):
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


def test_conversation():
    requests = []
    responses = iter([answer("Молоко"), answer("Второй ответ"), answer("Чай")])

    def handle(request):
        assert request.method == "POST"
        assert str(request.url) == "https://example.invalid/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer test-only"
        assert set(request.extensions["timeout"].values()) == {TIMEOUT}
        body = json.loads(request.content)
        assert body["model"] == "demo"
        requests.append(body["messages"])
        return next(responses)

    transport = httpx.MockTransport(handle)
    session = ChatSession()
    assert session.ask("Что купить?", transport=transport) == "Молоко"
    assert session.ask("Почему?", transport=transport) == "Второй ответ"
    session.clear()
    assert session.ask("Что пить?", transport=transport) == "Чай"
    system = {"role": "system", "content": SYSTEM_PROMPT}
    assert requests[0] == [system, {"role": "user", "content": "Что купить?"}]
    assert requests[1] == [
        *requests[0],
        {"role": "assistant", "content": "Молоко"},
        {"role": "user", "content": "Почему?"},
    ]
    assert requests[2] == [system, {"role": "user", "content": "Что пить?"}]


@pytest.mark.parametrize(
    "failure",
    [
        httpx.ReadTimeout("timeout"),
        httpx.ConnectError("network"),
        httpx.Response(429),
        httpx.Response(200, content=b"not json"),
        httpx.Response(200, json={"choices": []}),
        answer(None),
        answer("  "),
    ],
)
def test_error_preserves_history(failure):
    def handle(request):
        if isinstance(failure, Exception):
            raise failure
        return failure

    session = ChatSession()
    session.ask("Первый", transport=httpx.MockTransport(lambda _: answer("Ответ")))
    before = session.history.copy()
    with pytest.raises(ChatError):
        session.ask("Второй", transport=httpx.MockTransport(handle))
    assert session.history == before


@pytest.mark.parametrize("name", ["LLM_API_KEY", "LLM_MODEL", "LLM_BASE_URL"])
def test_missing_setting(monkeypatch, name):
    monkeypatch.delenv(name)
    with pytest.raises(ChatError, match="задайте"):
        ChatSession().ask(
            "Чай?", transport=httpx.MockTransport(lambda _: pytest.fail())
        )


def test_invalid_url(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "отсутствует адрес")
    with pytest.raises(ChatError, match="проверьте настройки"):
        ChatSession().ask(
            "Чай?", transport=httpx.MockTransport(lambda _: pytest.fail())
        )


def test_invalid_header_setting(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "два слова")
    with pytest.raises(ChatError, match="проверьте настройки"):
        ChatSession().ask(
            "Чай?", transport=httpx.MockTransport(lambda _: pytest.fail())
        )
