import json
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from app.agents.legacy_analyst import LegacyAnalyst
from app.llm.providers import ChatProvider, MockLLMProvider, ProviderError
from app.schemas.domain import AgentDecision
from app.tools.tree_sitter_tools import parse_source
from app.workflows.context import WorkflowContext
from conftest import ControlledSandbox, decision


def test_repeated_reads_do_not_reexecute_tool_and_finalization_is_requested(settings, store, make_migration):
    m = make_migration()
    response = decision(tools=[{"tool": "read_source_file", "arguments": {"file": "app.py"}}])
    provider = MockLLMProvider([response, response, decision()])
    ctx = WorkflowContext(settings, store, m.id, provider, ControlledSandbox([]))
    LegacyAnalyst(ctx).run(m.state.copy())
    actual = [
        e
        for e in store.events(m.id)
        if e.kind == "tool"
        and e.payload.get("name") == "read_source_file"
        and e.payload.get("arguments", {}).get("file") == "app.py"
    ]
    assert len(actual) == 1
    assert provider.calls[-1]["payload"]["must_finalize"] is True
    assert provider.calls[-1]["payload"]["additional_observations"][0]["result"] == "print xrange(3)\n"


def test_schema_rejects_unknown_fields_instead_of_silently_ignoring_actions():
    with pytest.raises(ValidationError):
        AgentDecision.model_validate({"summary": "x", "execute_shell": "ignored before"})


@pytest.mark.parametrize("fixture", ["calculator", "products", "files", "imports", "semantics"])
def test_ablation_keeps_identical_risk_rules_on_all_original_fixtures(fixture):
    for path in (Path(__file__).resolve().parents[2] / "datasets/fixtures" / fixture).glob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert parse_source(source, True)["issues"] == parse_source(source, False)["issues"]
        assert parse_source(source, False)["tree_sitter_errors"] is None


def test_json_retry_validates_without_executing_tools_and_counts_invalid_response_tokens(
    settings, monkeypatch
):
    settings.groq_api_key = "fake-test-key"
    bodies = []

    def handler(request):
        body = json.loads(request.content)
        bodies.append(body)
        assert "tools" not in body and body["response_format"]["type"] == "json_object"
        text = '{"summary":"bad","shell":"forbidden"}' if len(bodies) == 1 else '{"summary":"valid"}'
        return httpx.Response(
            200, json={"choices": [{"message": {"content": text}}], "usage": {"total_tokens": 10}}
        )

    original = httpx.Client
    monkeypatch.setattr(
        "app.llm.providers.httpx.Client", lambda **kwargs: original(transport=httpx.MockTransport(handler))
    )
    value, tokens = ChatProvider(settings).complete("Role", {}, AgentDecision, 1000)
    assert value.summary == "valid" and tokens == 20 and len(bodies) == 2


def test_provider_failure_metadata_is_sanitized(settings, monkeypatch):
    settings.groq_api_key = "fake-test-key"
    original = httpx.Client

    def handler(request):
        return httpx.Response(
            400, json={"error": {"code": "tool_use_failed", "message": "fake-test-key private generation"}}
        )

    monkeypatch.setattr(
        "app.llm.providers.httpx.Client", lambda **kwargs: original(transport=httpx.MockTransport(handler))
    )
    records = []
    p = ChatProvider(settings)
    p.observe = lambda kind, payload: records.append((kind, payload))
    with pytest.raises(ProviderError) as e:
        p.complete("Role", {}, AgentDecision, 1000)
    assert e.value.kind == "format" and e.value.http_status == 400
    assert "fake-test-key" not in str(records) + str(e.value)
