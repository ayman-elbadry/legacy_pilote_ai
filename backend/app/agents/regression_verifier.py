import ast

from app.agents.base_agent import BaseAgent
from app.agents.prompt_context import small_sources, test_evidence
from app.schemas.domain import Verdict
from app.tools.sandbox_tools import compare_baseline


class RegressionVerifier(BaseAgent):
    name = "regression_verifier"
    role = """Review executable test evidence and identify actionable repairs or replan when dependencies block.
The deterministic test verdict is authoritative; recommendations cannot turn missing evidence into PASSED.
For assertion failures or NameError within an approved task prefer repair (replan=false).
Replan only when dependency incompatibility or the task scope prevents a targeted repair."""
    allowed = frozenset({"run_unit_tests", "read_source_file", "run_static_analysis"})

    def run(self, state):
        task = state["migration_plan"][state["current_task"]]
        syntax_errors = []
        for file in task["files"]:
            try:
                ast.parse(self.tool("read_source_file", file=file), filename=file)
            except SyntaxError as exc:
                syntax_errors.append(str(exc))
        if syntax_errors:
            result = {"verdict": Verdict.FAILED, "reason": "; ".join(syntax_errors), "tests_run": 0}
        else:
            result = self.tool("run_unit_tests", version="3")
        verdict, reason = compare_baseline(state["baseline_results"], result)
        state["verification"] = {"verdict": str(verdict), "reason": reason, "result": result}
        state.setdefault("test_results", []).append(
            {"task": task["id"], "attempt": task["attempts"], **result}
        )
        if verdict == Verdict.FAILED:
            feedback = (result.get("stderr", "") + "\n" + result.get("stdout", "")).strip()
            state.setdefault("previous_errors", []).append(feedback[-8000:] or reason)
            self.context.store.remember(
                state["migration_id"],
                "code_transformer",
                {"error": reason, "changes": state.get("current_diff", [])},
            )
            if state.get("configuration") == "B":
                self.context.event(self.name, "verdict", state["verification"])
                return state
            decision = self.decide(
                state,
                {
                    "verification": {
                        "verdict": str(verdict),
                        "reason": reason,
                        "result": test_evidence(result),
                    },
                    "task": task,
                    "sources": small_sources(
                        self, task["files"] + state.get("analysis_report", {}).get("tests", [])
                    ),
                },
            )
            state["needs_replan"] = decision.replan
        self.context.event(self.name, "verdict", state["verification"])
        return state
