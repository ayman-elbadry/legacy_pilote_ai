from pathlib import Path

import pytest
from langgraph.checkpoint.sqlite import SqliteSaver

from app.agents.base_agent import BaseAgent, BudgetExceeded
from app.agents.migration_planner import MigrationPlanner
from app.database.models import Migration
from app.llm.providers import MockLLMProvider, ProviderError
from app.tools.tree_sitter_tools import read_source
from app.workflows.context import RunCancelled, WorkflowContext
from app.workflows.migration_graph import build_graph, execute_graph
from app.workers.worker import process_job
from conftest import ControlledSandbox, decision, plan


def start(settings, store, migration, provider, sandbox):
    context = WorkflowContext(settings, store, migration.id, provider, sandbox)
    with SqliteSaver.from_conn_string(str(settings.data_dir / "checkpoints.db")) as saver:
        result = execute_graph(context, saver, initial=migration.state)
    return context, result


def approve(settings, store, migration, provider, sandbox, acknowledge=True):
    context = WorkflowContext(settings, store, migration.id, provider, sandbox)
    with SqliteSaver.from_conn_string(str(settings.data_dir / "checkpoints.db")) as saver:
        result = execute_graph(context, saver, resume={"approved": True, "acknowledge_risks": acknowledge})
    return result


def test_real_graph_persistence_approval_and_transformation(settings, store, make_migration):
    migration = make_migration()
    provider = MockLLMProvider([decision(), plan()])
    sandbox = ControlledSandbox(["PASSED", "PASSED", "PASSED"])
    _, state = start(settings, store, migration, provider, sandbox)
    assert store.get(Migration, migration.id).status == "awaiting_approval"
    assert "print xrange" in read_source(Path(state["repository_path"]), "app.py")
    # Re-open SQLite saver and reconstruct graph to prove durable interrupt resume.
    final = approve(settings, store, migration, provider, sandbox)
    assert final["status"] == "completed"
    assert final["migration_plan"][0]["status"] == "passed"
    assert "print(range(3))" in read_source(Path(final["repository_path"]), "app.py")
    assert final["code_changes"][0]["diff"]
    assert len(store.events(migration.id)) > 12


def test_approval_preserves_elapsed_budget_from_before_interrupt(settings, store, make_migration):
    migration = make_migration()
    provider = MockLLMProvider([decision(), plan()])
    sandbox = ControlledSandbox(["PASSED", "PASSED", "PASSED"])
    start(settings, store, migration, provider, sandbox)
    saved = store.get(Migration, migration.id)
    saved.state["execution_time"] = 120.0
    store.save_state(saved.id, saved.state, saved.status)
    final = approve(settings, store, migration, provider, sandbox)
    assert final["status"] == "completed" and final["execution_time"] >= 120


def test_feedback_repairs_real_file(settings, store, make_migration):
    migration = make_migration("def half(n):\n    return n / 2\n")
    provider = MockLLMProvider(
        [
            decision(),
            plan(),
            decision(),
            {
                "summary": "Preserve integer division",
                "edits": [{"file": "app.py", "old": "n / 2", "new": "n // 2"}],
            },
        ]
    )
    sandbox = ControlledSandbox(["PASSED", "FAILED", "PASSED", "PASSED"])
    start(settings, store, migration, provider, sandbox)
    state = approve(settings, store, migration, provider, sandbox)
    assert state["iteration_count"] == 2
    assert state["test_results"][0]["verdict"] == "FAILED"
    assert state["final_report"]["verdict"] == "PASSED"
    assert "n // 2" in read_source(Path(state["repository_path"]), "app.py")
    assert store.recall(migration.id, "code_transformer")


def test_repeated_failure_rolls_back(settings, store, make_migration):
    migration = make_migration(attempts=1)
    provider = MockLLMProvider([decision(), plan(), decision()])
    sandbox = ControlledSandbox(["PASSED", "FAILED"])
    start(settings, store, migration, provider, sandbox)
    state = approve(settings, store, migration, provider, sandbox)
    assert state["status"] == "human_review_required"
    assert read_source(Path(state["repository_path"]), "app.py") == "print xrange(3)\n"
    assert any(event.kind == "rollback" for event in store.events(migration.id))


@pytest.mark.parametrize("baseline", ["BLOCKED", "INCONCLUSIVE", "FAILED"])
def test_missing_baseline_never_fully_validated(settings, store, make_migration, baseline):
    migration = make_migration()
    provider = MockLLMProvider([decision(), plan()])
    sandbox = ControlledSandbox([baseline, "PASSED", "PASSED"])
    start(settings, store, migration, provider, sandbox)
    state = approve(settings, store, migration, provider, sandbox)
    assert state["status"] == "incomplete"
    assert state["final_report"]["verdict"] == "INCONCLUSIVE"


def test_risk_requires_explicit_approval(settings, store, make_migration):
    migration = make_migration("def half(n):\n    return n / 2\n")
    provider = MockLLMProvider([decision(), plan()])
    sandbox = ControlledSandbox(["PASSED"])
    _, state = start(settings, store, migration, provider, sandbox)
    assert state["migration_plan"][0]["human_review"]
    with pytest.raises(ValueError, match="risk acknowledgment"):
        approve(settings, store, migration, provider, sandbox, False)


def test_replan_returns_to_human_approval(settings, store, make_migration):
    migration = make_migration()
    provider = MockLLMProvider([decision(), plan(), decision(replan=True), plan()])
    sandbox = ControlledSandbox(["PASSED", "FAILED"])
    start(settings, store, migration, provider, sandbox)
    state = approve(settings, store, migration, provider, sandbox)
    assert state["replan_count"] == 1
    assert state["status"] == "awaiting_approval"
    assert read_source(Path(state["repository_path"]), "app.py") == "print xrange(3)\n"


def test_llm_only_configuration_makes_one_call(settings, store, make_migration):
    migration = make_migration(configuration="A")
    provider = MockLLMProvider(
        [
            {
                "summary": "One LLM migration",
                "edits": [{"file": "app.py", "old": "print xrange(3)", "new": "print(range(3))"}],
            }
        ]
    )
    sandbox = ControlledSandbox(["PASSED", "PASSED", "PASSED"])
    start(settings, store, migration, provider, sandbox)
    state = approve(settings, store, migration, provider, sandbox)
    assert len(provider.calls) == 1
    assert state["status"] == "completed"


def test_no_feedback_configuration_has_no_retry(settings, store, make_migration):
    migration = make_migration(configuration="B")
    provider = MockLLMProvider([decision(), plan(), decision()])
    sandbox = ControlledSandbox(["PASSED", "FAILED"])
    start(settings, store, migration, provider, sandbox)
    state = approve(settings, store, migration, provider, sandbox)
    assert state["iteration_count"] == 1
    assert state["status"] == "human_review_required"


def test_ablation_does_not_call_tree_sitter(settings, store, make_migration, monkeypatch):
    migration = make_migration("value = 1\n", configuration="D")
    monkeypatch.setattr(
        "app.tools.tree_sitter_tools.Parser", lambda *args: pytest.fail("No Tree-sitter in ablation")
    )
    provider = MockLLMProvider([decision(), plan()])
    sandbox = ControlledSandbox(["PASSED", "PASSED", "PASSED"])
    start(settings, store, migration, provider, sandbox)
    state = approve(settings, store, migration, provider, sandbox)
    assert state["analysis_report"]["parser"] == "ast only"


def test_quota_is_recorded_as_blocked(settings, store, service, make_migration):
    migration = make_migration()
    service.action(migration.id, "start")
    job = store.claim()
    process_job(
        settings, store, job, MockLLMProvider([ProviderError("LLM quota reached")]), ControlledSandbox([])
    )
    saved = store.get(Migration, migration.id)
    assert saved.status == "blocked"
    assert saved.state["analysis_report"]["metrics"]["python_files"] == 2
    assert "quota" in saved.state["previous_errors"][-1]


def test_provider_resume_preserves_tested_patch_and_spent_tokens(settings, store, service, make_migration):
    migration = make_migration()
    service.action(migration.id, "start")
    process_job(
        settings, store, store.claim(), MockLLMProvider([decision(), plan()]), ControlledSandbox(["PASSED"])
    )
    service.action(migration.id, "approve", {"approved": True, "acknowledge_risks": True})
    interrupted = MockLLMProvider(
        [
            decision(tools=[{"tool": "read_source_file", "arguments": {"file": "app.py"}}]),
            ProviderError("LLM quota reached", retry_after=3, http_status=429),
        ]
    )
    process_job(settings, store, store.claim(), interrupted, ControlledSandbox(["FAILED"]))
    saved = store.get(Migration, migration.id)
    assert saved.status == "blocked" and saved.state["token_usage"] == 300
    root = Path(saved.state["repository_path"])
    assert "print(range(3))" in read_source(root, "app.py")
    service.action(migration.id, "resume")
    process_job(settings, store, store.claim(), MockLLMProvider([]), ControlledSandbox(["PASSED", "PASSED"]))
    final = store.get(Migration, migration.id)
    assert final.status == "completed" and final.state["token_usage"] == 300
    assert final.state["iteration_count"] == 1
    assert [item["verdict"] for item in final.state["test_results"]] == ["FAILED", "PASSED"]
    assert any("LLM quota" in value for value in final.state["previous_errors"])


def test_pause_resume_at_node_boundary(settings, store, make_migration):
    migration = make_migration()
    store.set_status(migration.id, "pause_requested")
    provider = MockLLMProvider([decision(), plan()])
    sandbox = ControlledSandbox(["PASSED"])
    _, state = start(settings, store, migration, provider, sandbox)
    assert state["status"] == "paused"
    store.set_status(migration.id, "running")
    ctx = WorkflowContext(settings, store, migration.id, provider, sandbox)
    with SqliteSaver.from_conn_string(str(settings.data_dir / "checkpoints.db")) as saver:
        resumed = execute_graph(ctx, saver, resume=True)
    assert resumed["status"] == "awaiting_approval"


def test_guard_cancellation_budget_and_tool_allowlist(settings, store, make_migration):
    migration = make_migration()
    ctx = WorkflowContext(settings, store, migration.id, MockLLMProvider([]), ControlledSandbox([]))
    with pytest.raises(ValueError, match="not allowed"):
        BaseAgent(ctx).tool("run_unit_tests")
    with pytest.raises(BudgetExceeded):
        ctx.guard({"token_usage": settings.max_tokens_per_run})
    store.set_status(migration.id, "cancel_requested")
    with pytest.raises(RunCancelled):
        ctx.guard({})


def test_prompt_injection_is_data_and_tools_restricted(settings, store, make_migration):
    migration = make_migration()
    provider = MockLLMProvider([decision(tools=[{"tool": "run_unit_tests"}])])
    with pytest.raises(ValueError, match="not allowed"):
        start(settings, store, migration, provider, ControlledSandbox([]))
    assert "UNTRUSTED DATA" in provider.calls[0]["system"]


@pytest.mark.parametrize(
    "tasks",
    [
        [],
        [{"id": "x", "description": "bad", "files": ["test_app.py"]}],
        [{"id": "x", "description": "bad", "files": ["app.py"], "dependencies": ["x"]}],
    ],
)
def test_invalid_plans_rejected(settings, store, make_migration, tasks):
    migration = make_migration()
    provider = MockLLMProvider([decision(tasks=tasks)])
    ctx = WorkflowContext(settings, store, migration.id, provider, ControlledSandbox([]))
    state = {**migration.state, "analysis_report": {"inventory": [{"file": "app.py"}], "issues": []}}
    with pytest.raises(ValueError):
        MigrationPlanner(ctx).run(state)


def test_graph_has_conditional_feedback_edges(settings, store, make_migration):
    migration = make_migration()
    ctx = WorkflowContext(settings, store, migration.id, MockLLMProvider([]), ControlledSandbox([]))
    graph = build_graph(ctx, None)
    diagram = graph.get_graph().draw_mermaid()
    assert "verify" in diagram and "replan" in diagram and "transform" in diagram


def test_agent_repairs_invalid_tool_arguments_with_bounded_feedback(settings, store, make_migration):
    from app.agents.legacy_analyst import LegacyAnalyst

    migration = make_migration()
    provider = MockLLMProvider(
        [
            decision(tools=[{"tool": "read_source_file", "arguments": {"files": ["app.py"]}}]),
            decision(tools=[{"tool": "read_source_file", "arguments": {"file": "app.py"}}]),
            decision(),
        ]
    )
    ctx = WorkflowContext(settings, store, migration.id, provider, ControlledSandbox([]))
    state = LegacyAnalyst(ctx).run(migration.state.copy())
    assert "Invalid arguments" in provider.calls[1]["payload"]["additional_observations"][0]["error"]
    assert "file" in provider.calls[0]["system"] and "arguments_schema" in provider.calls[0]["system"]
    assert state["agent_decisions"][-1]["agent"] == "legacy_analyst"
    events = [event for event in store.events(migration.id) if event.kind == "tool"]
    assert any(event.payload["status"] == "error" for event in events)
    assert any(
        event.payload["name"] == "read_source_file" and event.payload["status"] == "ok" for event in events
    )
