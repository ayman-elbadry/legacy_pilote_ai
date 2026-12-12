import httpx
import pytest

from app.llm.providers import ChatProvider, ProviderError
from app.schemas.domain import AgentDecision


def mock_client(monkeypatch, handler):
    original = httpx.Client
    monkeypatch.setattr(
        "app.llm.providers.httpx.Client", lambda **kwargs: original(transport=httpx.MockTransport(handler))
    )


def test_groq_structured_output_and_model(settings, monkeypatch):
    settings.groq_api_key = "fake-test-key"

    def handler(request):
        assert request.headers["Authorization"] == "Bearer fake-test-key"
        assert "test-only-model" in request.content.decode()
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": '{"summary":"Evidence checked"}'}}],
                "usage": {"total_tokens": 25},
            },
        )

    mock_client(monkeypatch, handler)
    value, usage = ChatProvider(settings).complete("Role", {"facts": []}, AgentDecision, 1000)
    assert value.summary == "Evidence checked" and usage == 25


def test_ollama_structured_output(settings, monkeypatch):
    settings.llm_provider = "ollama"
    mock_client(
        monkeypatch,
        lambda request: httpx.Response(
            200,
            json={
                "message": {"content": '{"summary":"Local evidence"}'},
                "prompt_eval_count": 10,
                "eval_count": 5,
            },
        ),
    )
    value, usage = ChatProvider(settings).complete("Role", {}, AgentDecision, 1000)
    assert value.summary == "Local evidence" and usage == 15


@pytest.mark.parametrize("function_name", ["submit_structured_result", "functions.submit_structured_result"])
def test_groq_forces_structured_submission_instead_of_native_project_tools(
    settings, monkeypatch, function_name
):
    import json

    settings.groq_api_key = "fake-test-key"
    settings.groq_response_mode = "tools"

    def handler(request):
        body = json.loads(request.content)
        assert body["tool_choice"]["function"]["name"] == "submit_structured_result"
        assert body["tools"][0]["function"]["parameters"] == AgentDecision.model_json_schema()
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": None,
                            "tool_calls": [
                                {
                                    "function": {
                                        "name": function_name,
                                        "arguments": '{"summary":"Request source", "tools":[{"tool":"read_source_file","arguments":{"file":"app.py"}}]}',
                                    }
                                }
                            ],
                        }
                    }
                ],
                "usage": {"total_tokens": 50},
            },
        )

    mock_client(monkeypatch, handler)
    value, usage = ChatProvider(settings).complete("Role", {}, AgentDecision, 1000)
    assert value.tools[0].arguments == {"file": "app.py"} and usage == 50


@pytest.mark.parametrize("status,message", [(429, "quota"), (401, "HTTP 401"), (500, "HTTP 500")])
def test_provider_http_errors_do_not_leak_keys(settings, monkeypatch, status, message):
    settings.groq_api_key = "secret-test-value"
    mock_client(monkeypatch, lambda request: httpx.Response(status, text="secret-test-value upstream"))
    with pytest.raises(ProviderError, match=message) as caught:
        ChatProvider(settings).complete("Role", {}, AgentDecision, 1000)
    assert "secret-test-value" not in str(caught.value)


def test_provider_rejects_invalid_json(settings, monkeypatch):
    settings.groq_api_key = "test-key"
    mock_client(
        monkeypatch,
        lambda request: httpx.Response(200, json={"choices": [{"message": {"content": "not JSON"}}]}),
    )
    with pytest.raises(ProviderError, match="structured output"):
        ChatProvider(settings).complete("Role", {}, AgentDecision, 1000)


def test_rate_limit_retry_is_bounded_and_obeys_delay(settings, monkeypatch):
    settings.groq_api_key = "fake-test-key"
    settings.llm_rate_limit_retries = 2
    waits, calls = [], []
    monkeypatch.setattr("app.llm.providers.time.sleep", waits.append)

    def handler(request):
        calls.append(request)
        return httpx.Response(
            429,
            headers={"Retry-After": "3"},
            json={"error": {"message": "TPM Limit: 8000 Used: 7000 Requested: 3000 secret-test-value"}},
        )

    mock_client(monkeypatch, handler)
    with pytest.raises(ProviderError) as caught:
        ChatProvider(settings).complete("Role", {}, AgentDecision, 1000)
    assert len(calls) == 3 and waits == [3, 3]
    assert caught.value.retry_after == 3 and caught.value.http_status == 429
    assert "TPM" in str(caught.value) and "secret-test-value" not in str(caught.value)


@pytest.mark.parametrize(
    "provider,model,key", [("groq", "", "key"), ("groq", "model", ""), ("mock", "model", "key")]
)
def test_provider_config_required(settings, provider, model, key):
    settings.llm_provider, settings.llm_model, settings.groq_api_key = provider, model, key
    with pytest.raises(ProviderError):
        ChatProvider(settings).complete("Role", {}, AgentDecision, 1000)
