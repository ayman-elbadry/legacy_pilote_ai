import hashlib
import time

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.agents.code_transformer import CodeTransformer
from app.agents.legacy_analyst import LegacyAnalyst
from app.agents.migration_planner import MigrationPlanner
from app.agents.regression_verifier import RegressionVerifier
from app.database.models import Migration
from app.schemas.domain import Verdict
from app.tools.git_tools import checkpoint, diff, rollback
from app.tools.sandbox_tools import compare_baseline
from app.tools.patch_tools import is_test
from app.tools.tree_sitter_tools import scan_repository
from app.workflows.state import MigrationState


def build_graph(context, checkpointer):
    ctx = context

    def guarded(name, function):
        def node(state):
            ctx.current_state = state
            ctx.guard(state)
            if ctx.store.get(Migration, ctx.migration_id).status == "pause_requested":
                ctx.persist(state, "paused")
                interrupt({"kind": "pause", "message": "Resume requested by user"})
            ctx.event(name, "started", {})
            result = function(state)
            ctx.persist(result, result.get("status", "running"))
            ctx.event(name, "completed", {})
            return result

        return node

    def analyze(state):
        state["status"] = "running"
        return LegacyAnalyst(ctx).run(state)

    def preflight(state):
        describe = getattr(ctx.sandbox, "describe", None)
        state["runner_info"] = describe() if describe else {"name": "controlled-test-double"}
        state["runner_name"] = state["runner_info"]["name"]
        if state["runner_name"] == "local" and not state.get("fixture_authorization"):
            # Inventory is non-executing and does not need a provider or local trust.
            state["analysis_report"] = scan_repository(ctx.root, state.get("configuration") != "D")
            state["status"] = "awaiting_code_review"
            state["blocked_reason"] = {"kind": "original_code_review", "execution_started": False}
            state["final_report"] = {
                "verdict": "BLOCKED",
                "partial": True,
                "reason": "HUMAN_REVIEW_REQUIRED: external project inventoried without execution. Prepare a developer review with scripts/review_local_project.py; plan approval alone never authorizes local code.",
            }
        return state

    def baseline(state):
        if ctx.validation_mode == "static":
            state["baseline_results"] = None
            state["test_profile"] = __import__("app.tools.static_migration", fromlist=["classify_tests"]).classify_tests(ctx.root)
            ctx.event("regression_verifier", "baseline_not_executed", {"mode": "static", "tests_run": 0,
                                                                      "reason": "Project execution and imports are prohibited in this mode"})
            return state
        result = ctx.sandbox.run(ctx.root, state["source_version"]).model_dump(mode="json")
        state["baseline_results"] = result
        ctx.event("regression_verifier", "baseline", result)
        if result["verdict"] == "BLOCKED" and state.get("runner_name") == "local":
            state["status"] = "blocked"
            state["final_report"] = {"verdict": "BLOCKED", "partial": True, "reason": result["reason"]}
        return state

    def single_prepare(state):
        files = sorted(
            p.relative_to(ctx.root).as_posix()
            for p in ctx.root.rglob("*.py")
            if ".git" not in p.parts and not is_test(p.relative_to(ctx.root).as_posix())
        )
        if not files:
            raise ValueError("No transformable Python source")
        state["migration_plan"] = [
            {
                "id": "single-llm" if state["configuration"] == "A" else "fissix-only",
                "description": "Single LLM migration baseline"
                if state["configuration"] == "A"
                else "Fissix-only reference",
                "files": files,
                "priority": 1,
                "risk": "high",
                "human_review": True,
                "dependencies": [],
                "acceptance": ["Same baseline tests pass"],
                "status": "pending",
                "attempts": 0,
            }
        ]
        state["status"] = "running"
        return state

    def approval(state):
        ctx.persist(state, "awaiting_approval")
        answer = interrupt({"kind": "plan_approval", "plan": state["migration_plan"]})
        if not isinstance(answer, dict) or not answer.get("approved"):
            raise ValueError("Plan rejected; migration stays blocked")
        excluded = set(answer.get("excluded_tasks", []))
        known = {task["id"] for task in state["migration_plan"]}
        if not excluded.issubset(known):
            raise ValueError("Unknown excluded task")
        if any(task["human_review"] and task["id"] not in excluded for task in state["migration_plan"]):
            if not answer.get("acknowledge_risks"):
                raise ValueError("Explicit risk acknowledgment required for semantic changes")
        for task in state["migration_plan"]:
            if task["id"] in excluded:
                task["status"] = "excluded"
            if task["id"] not in excluded and excluded.intersection(task["dependencies"]):
                raise ValueError("A selected task depends on an excluded task")
        state["human_approval"] = True
        state["status"] = "running"
        return state

    def select_task(state):
        state["current_task"] = next(
            (i for i, task in enumerate(state["migration_plan"]) if task["status"] == "pending"), -1
        )
        return state

    def create_checkpoint(state):
        task = state["migration_plan"][state["current_task"]]
        state["task_checkpoint"] = checkpoint(ctx.root, "Before task " + task["id"])
        state.setdefault("checkpoints", []).append({"task": task["id"], "commit": state["task_checkpoint"]})
        return state

    def transform(state):
        task = state["migration_plan"][state["current_task"]]
        task["attempts"] += 1
        state["iteration_count"] = state.get("iteration_count", 0) + 1
        state["transformation_error"] = ""
        if task["attempts"] > 1:
            rollback(ctx.root, state["task_checkpoint"])
            for change in state.get("code_changes", []):
                if change["task"] == task["id"] and change["attempt"] < task["attempts"]:
                    change["rolled_back"] = True
            ctx.event("workflow", "rollback", {"task": task["id"], "attempt": task["attempts"] - 1,
                                                "reason": "retry from task checkpoint", "commit": state["task_checkpoint"]})
        try:
            return CodeTransformer(ctx).run(state)
        except (ValueError, SyntaxError) as exc:
            state["transformation_error"] = str(exc)[:1500]
            state.setdefault("previous_errors", []).append(state["transformation_error"])
            return state

    def verify(state):
        if state.get("transformation_error"):
            state["verification"] = {"verdict": "FAILED", "reason": state["transformation_error"]}
        else:
            if ctx.validation_mode == "static":
                state = RegressionVerifier(ctx).run_static(state)
            elif state["configuration"] in {"A", "E"}:
                result = ctx.sandbox.run(ctx.root, "3").model_dump(mode="json")
                verdict, reason = compare_baseline(state["baseline_results"], result)
                state["verification"] = {"verdict": str(verdict), "reason": reason, "result": result}
                state.setdefault("test_results", []).append(result)
            else:
                state = RegressionVerifier(ctx).run(state)
        if state["verification"]["verdict"] == Verdict.FAILED:
            error_hash = hashlib.sha256(state["verification"]["reason"].encode()).hexdigest()
            state.setdefault("error_fingerprints", []).append(error_hash)
        for change in state.get("code_changes", []):
            if change["task"] == state["migration_plan"][state["current_task"]]["id"] and change["attempt"] == state["migration_plan"][state["current_task"]]["attempts"]:
                change["verification"] = {key: state["verification"].get(key) for key in ("verdict", "reason", "stage")}
        return state

    def route_verdict(state):
        if state["verification"]["verdict"] == Verdict.BLOCKED and state.get("runner_name") == "local":
            if (state.get("fixture_authorization") or {}).get(
                "kind"
            ) == "reviewed_project" and "HUMAN_REVIEW_REQUIRED" in state["verification"]["reason"]:
                return "code_review"
            return "rollback"
        if state["verification"]["verdict"] != Verdict.FAILED:
            return "accept"
        fingerprints = state.get("error_fingerprints", [])
        task = state["migration_plan"][state["current_task"]]
        if (
            state.get("needs_replan")
            and state.get("replan_count", 0) < 1
            and state["configuration"] not in {"A", "B", "E"}
        ):
            return "replan"
        if (
            task["attempts"] >= task.get("attempt_limit", state["max_attempts"])
            or state["configuration"] in {"A", "B", "E"}
            or len(fingerprints) >= 3
            and len(set(fingerprints[-3:])) == 1
        ):
            return "rollback"
        return "transform"

    def accept(state):
        task = state["migration_plan"][state["current_task"]]
        task["status"] = ("static_checked" if ctx.validation_mode == "static" else
                          "converted" if state["verification"].get("syntax_validated") else
                          "passed" if state["verification"]["verdict"] == Verdict.PASSED else "needs_review")
        state.setdefault("completed_tasks", []).append(task["id"])
        commit = checkpoint(ctx.root, "Applied task " + task["id"])
        ctx.event("code_transformer", "checkpoint", {"commit": commit, "task": task["id"]})
        return state

    def code_review(state):
        ctx.persist(state, "awaiting_code_review")
        interrupt(
            {
                "kind": "code_review",
                "message": "Review the exact workspace diff using the developer CLI, then resume. No test process was started for this variant.",
            }
        )
        state["status"] = "running"
        return state

    def rollback_task(state):
        task = state["migration_plan"][state["current_task"]]
        rollback(ctx.root, state["task_checkpoint"])
        for change in state.get("code_changes", []):
            if change["task"] == task["id"]:
                change["rolled_back"] = True
        task["status"] = "failed"
        state.setdefault("failed_tasks", []).append(task["id"])
        state["status"] = "human_review_required"
        state["final_report"] = {
            "verdict": Verdict.HUMAN_REVIEW_REQUIRED,
            "reason": "Task failed; checkpoint restored",
            "task": task["id"],
            "verification": state["verification"],
            "partial": True,
        }
        ctx.event("workflow", "rollback", {"commit": state["task_checkpoint"], "task": task["id"]})
        if state["verification"]["verdict"] == "BLOCKED":
            state["status"] = "blocked"
            state["final_report"].update(verdict="BLOCKED", reason=state["verification"]["reason"])
        return state

    def replan(state):
        rollback(ctx.root, state["task_checkpoint"])
        for change in state.get("code_changes", []):
            if change["task"] == state["migration_plan"][state["current_task"]]["id"]:
                change["rolled_back"] = True
        ctx.event("workflow", "rollback", {"reason": "replan", "commit": state["task_checkpoint"]})
        state["replan_count"] = state.get("replan_count", 0) + 1
        state["needs_replan"] = False
        return MigrationPlanner(ctx).run(state)

    def finalize(state):
        if ctx.validation_mode == "static":
            from app.tools.static_migration import finalize_static

            return finalize_static(ctx, state)
        result = ctx.sandbox.run(ctx.root, "3").model_dump(mode="json")
        if result["verdict"] == "BLOCKED" and "HUMAN_REVIEW_REQUIRED" in result["reason"] and (
            state.get("fixture_authorization") or {}).get("kind") == "reviewed_project":
            ctx.persist(state, "awaiting_code_review")
            interrupt({"kind": "code_review", "message": "Review the exact final variant before global execution"})
            result = ctx.sandbox.run(ctx.root, "3").model_dump(mode="json")
        verdict, reason = compare_baseline(state["baseline_results"], result)
        tasks = state["migration_plan"]
        syntax = scan_repository(ctx.root, state.get("configuration") != "D")
        adapted = result.get("evidence", {}).get("test_adaptations", {}).get("files", {})
        unresolved = [i["file"] for i in syntax["inventory"] if not i["python3_syntax"] and i["file"] not in adapted]
        unresolved.extend(i["file"] for i in syntax["skipped"])
        if unresolved and verdict == Verdict.PASSED:
            verdict, reason = (
                Verdict.INCONCLUSIVE,
                "Unvalidated Python sources remain: " + ", ".join(unresolved[:10]),
            )
        if any(task["status"] not in {"passed", "converted"} for task in tasks) and verdict == Verdict.PASSED:
            verdict, reason = Verdict.INCONCLUSIVE, "Some tasks excluded or not fully verified"
        state["status"] = "completed" if verdict == Verdict.PASSED else "incomplete"
        from app.services.project_storage import assert_original

        state["original_integrity"] = assert_original(ctx.settings, ctx.project)
        state["final_report"] = {
            "verdict": str(verdict),
            "reason": reason,
            "global_tests": result,
            "unvalidated_sources": unresolved,
            "partial": verdict != Verdict.PASSED,
            "limitations": [
                "Passing tests are not proof of complete functional equivalence",
                "Only unittest discovery is currently supported by the execution runners",
                "Project dependencies are not installed automatically",
            ]
            + state.get("runner_info", {}).get("security_limitations", []),
            "runner": state.get("runner_info", {}),
            "diff": diff(ctx.root, state["initial_checkpoint"]),
        }
        return state

    graph = StateGraph(MigrationState)
    nodes = {
        "preflight": preflight,
        "analyze": analyze,
        "single_prepare": single_prepare,
        "baseline": baseline,
        "plan": MigrationPlanner(ctx).run,
        "approval": approval,
        "select": select_task,
        "checkpoint": create_checkpoint,
        "transform": transform,
        "verify": verify,
        "accept": accept,
        "rollback": rollback_task,
        "replan": replan,
        "finalize": finalize,
        "code_review": code_review,
    }
    for name, fn in nodes.items():
        graph.add_node(name, guarded(name, fn))
    graph.add_edge(START, "preflight")
    graph.add_conditional_edges(
        "preflight",
        lambda state: (
            "stop"
            if state.get("status") in {"blocked", "awaiting_code_review"}
            else ("single_prepare" if state.get("configuration") in {"A", "E"} else "analyze")
        ),
        {"stop": END, "single_prepare": "single_prepare", "analyze": "analyze"},
    )
    graph.add_edge("single_prepare", "baseline")
    graph.add_conditional_edges(
        "baseline",
        lambda state: (
            "stop"
            if state.get("status") == "blocked"
            else ("approval" if state.get("configuration") in {"A", "E"} else "plan")
        ),
        {"approval": "approval", "plan": "plan", "stop": END},
    )
    for source, target in [
        ("analyze", "baseline"),
        ("plan", "approval"),
        ("approval", "select"),
        ("checkpoint", "transform"),
        ("transform", "verify"),
        ("accept", "select"),
        ("replan", "approval"),
        ("rollback", END),
        ("finalize", END),
        ("code_review", "verify"),
    ]:
        graph.add_edge(source, target)
    graph.add_conditional_edges(
        "select",
        lambda state: "finalize" if state["current_task"] == -1 else "checkpoint",
        {"finalize": "finalize", "checkpoint": "checkpoint"},
    )
    graph.add_conditional_edges(
        "verify",
        route_verdict,
        {name: name for name in ["accept", "transform", "rollback", "replan", "code_review"]},
    )
    return graph.compile(checkpointer=checkpointer)


def execute_graph(ctx, checkpointer, initial=None, resume=None, retry=False):
    from langgraph.types import Command

    graph = build_graph(ctx, checkpointer)
    config = {"configurable": {"thread_id": ctx.migration_id}, "recursion_limit": 250}
    if retry:
        import copy

        state = copy.deepcopy(ctx.current_state)
        tasks = state.get("migration_plan", [])
        candidates = [task for task in tasks if task["status"] == "failed"] or [
            task for task in tasks if task.get("validation_scope", "global") == "global"][-1:]
        if not candidates or not state.get("human_approval"):
            raise ValueError("No approved failed/integration task to retry")
        task = candidates[0]
        task["status"] = "pending"
        task["attempt_limit"] = task["attempts"] + state["max_attempts"]
        state["failed_tasks"] = [name for name in state.get("failed_tasks", []) if name != task["id"]]
        state["completed_tasks"] = [name for name in state.get("completed_tasks", []) if name != task["id"]]
        state.setdefault("report_history", []).append(state.get("final_report"))
        state["final_report"] = None
        state["status"] = "running"
        state["error_fingerprints"] = []
        graph.update_state(config, state, as_node="approval")
        ctx.persist(state, "running")
        ctx.event("workflow", "retry", {"task": task["id"], "attempt_limit": task["attempt_limit"],
                                        "baseline_preserved": True, "plan_preserved": True})
    if initial is None and resume is None and not retry:
        snapshot = graph.get_state(config)
        if snapshot.values:
            counters = {
                key: max(snapshot.values.get(key, 0), ctx.current_state.get(key, 0))
                for key in ("token_usage", "token_budget_used", "execution_time")
            }
            counters["blocked_reason"] = {}
            if ctx.current_state.get("approved_token_budget") is not None:
                counters["approved_token_budget"] = ctx.current_state["approved_token_budget"]
            for field in ("token_budget", "initial_token_budget", "approved_execution_seconds"):
                if ctx.current_state.get(field) is not None:
                    counters[field] = ctx.current_state[field]
            # A failed verifier node may have executed tests before a provider error.
            # Preserve those actual observations even though the node checkpoint did not commit.
            for key in ("test_results", "previous_errors", "agent_decisions", "static_checks"):
                persisted = ctx.current_state.get(key, [])
                captured = snapshot.values.get(key, [])
                if len(persisted) > len(captured) and persisted[: len(captured)] == captured:
                    counters[key] = persisted
            graph.update_state(config, counters)
    if resume is not None:
        # Elapsed time is persisted after invoke returns, outside the previous node's
        # graph checkpoint. Restore it atomically with the approval/pause resume.
        snapshot = graph.get_state(config)
        persisted = ctx.current_state or ctx.store.get(Migration, ctx.migration_id).state
        counters = {
            key: max(snapshot.values.get(key, 0), persisted.get(key, 0))
            for key in ("token_usage", "token_budget_used", "execution_time")
        }
        counters["blocked_reason"] = {}
        if persisted.get("approved_token_budget") is not None:
            counters["approved_token_budget"] = persisted["approved_token_budget"]
        for field in ("token_budget", "initial_token_budget", "approved_execution_seconds"):
            if persisted.get(field) is not None:
                counters[field] = persisted[field]
        for field in ("external_validation_observations", "previous_errors", "static_feedback"):
            saved, captured = persisted.get(field, []), snapshot.values.get(field, [])
            if len(saved)>len(captured) and saved[:len(captured)]==captured:
                counters[field] = saved
        payload = Command(resume=resume, update=counters)
    else:
        payload = {**initial, "blocked_reason": {}} if initial is not None else None
    result = graph.invoke(payload, config)
    state = {key: value for key, value in result.items() if not key.startswith("__")}
    state["execution_time"] = state.get("execution_time", 0) + time.monotonic() - ctx.started
    if "__interrupt__" in result:
        kind = result["__interrupt__"][0].value.get("kind")
        ctx.persist(
            state,
            "paused"
            if kind == "pause"
            else "awaiting_code_review"
            if kind == "code_review"
            else "awaiting_approval",
        )
    else:
        ctx.persist(state, state.get("status", "running"))
    return state
