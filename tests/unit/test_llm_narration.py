import httpx

from omnitwin.agents import llm


def test_narration_preserves_offline_mode_and_checks_live_provider_response(monkeypatch):
    monkeypatch.setattr(llm, "get_config", lambda: {"llm": {"provider": "openai", "model": "test-model"}})
    monkeypatch.delenv("NEXUSTWIN_LLM_API_KEY", raising=False)
    monkeypatch.delenv("OMNITWIN_LLM_API_KEY", raising=False)
    assert llm.rephrase("Demand is 42 units") == ("Demand is 42 units", "offline")

    monkeypatch.setenv("NEXUSTWIN_LLM_API_KEY", "unit-test-placeholder")
    narration = "The demand was 42 units"

    def respond(url, **kwargs):
        assert url == "https://api.openai.com/v1/chat/completions"
        assert kwargs["headers"]["Authorization"] == "Bearer unit-test-placeholder"
        assert kwargs["json"]["model"] == "test-model"
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": narration}}]},
        )

    monkeypatch.setattr(llm.httpx, "post", respond)
    assert llm.rephrase("Demand is 42 units") == ("The demand was 42 units", "openai")
    narration = "The demand was 900 units"
    assert llm.rephrase("Demand is 42 units") == ("Demand is 42 units", "openai-failed-fallback")
