import pytest

from app.services.llm_client import DeepSeekClient, DeepSeekConfigurationError, DeepSeekSettings


def test_deepseek_settings_require_api_key(monkeypatch) -> None:
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)

    with pytest.raises(DeepSeekConfigurationError):
        DeepSeekSettings.from_env()


def test_deepseek_client_posts_openai_compatible_payload(monkeypatch) -> None:
    captured = {}

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"choices": [{"message": {"content": "connected"}}]}

    class FakeClient:
        def __init__(self, timeout: float) -> None:
            captured["timeout"] = timeout

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb) -> None:
            return None

        def post(self, url: str, json: dict, headers: dict):
            captured["url"] = url
            captured["json"] = json
            captured["headers"] = headers
            return FakeResponse()

    monkeypatch.setattr("app.services.llm_client.httpx.Client", FakeClient)
    settings = DeepSeekSettings(api_key="test-key", model="deepseek-v4-flash", base_url="https://api.deepseek.com")
    client = DeepSeekClient(settings=settings)

    result = client.chat([{"role": "user", "content": "ping"}], max_tokens=12)

    assert result == "connected"
    assert captured["url"] == "https://api.deepseek.com/chat/completions"
    assert captured["json"]["model"] == "deepseek-v4-flash"
    assert captured["json"]["messages"][0]["content"] == "ping"
    assert captured["json"]["max_tokens"] == 12
    assert captured["headers"]["Authorization"] == "Bearer test-key"
