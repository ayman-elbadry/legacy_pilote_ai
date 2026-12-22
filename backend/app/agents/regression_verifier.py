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
    role += "\nOriginal accepted input types and callback payload types are behavioral requirements. A Python 2 basestring boundary becoming str-only is a regression if bytes were accepted, even though str-only APIs are common Python 3 style. An inserted list() around a user-defined values/items/keys method returning a business dictionary can be a Fissix regression. Do not dismiss these reproduced external failures as caller misuse when the immutable original contract establishes compatibility. Missing runtime evidence is not PASSED; source repair does not itself prove external tests now pass."
    allowed = frozenset({"run_unit_tests", "read_source_file", "run_static_analysis"})

    def run_static(self, state):
        from app.schemas.domain import StaticReview
        from app.tools.static_migration import inspect_static, bounded_sources, test_contract_preview

        task = state["migration_plan"][state["current_task"]]
        evidence = inspect_static(self.context.root, task["files"])
        remaining = self.context.settings.max_tokens_per_run - max(state.get("token_usage", 0), state.get("token_budget_used", 0))
        sources = bounded_sources(self, state, task["files"], maximum=min(4000, max(1200, remaining - 6000)))
        compact_evidence = {**evidence, "semantic_review_candidates": evidence["semantic_review_candidates"][:10]}
        if task.get("phase") == "syntax" and not state.get("current_diff"):
            review = StaticReview(summary="Unchanged syntax group inspected with AST; no redundant LLM call", uncertainties=["Semantic and functional behavior still require separate review/validation"])
        else:
            review = self.ask(state, {"mode": "static", "task": task, "evidence": compact_evidence,
                         "external_observation": __import__("app.tools.static_migration", fromlist=["external_observation_context"]).external_observation_context(self.context,state),
                         "original_contracts": __import__("app.tools.static_migration", fromlist=["original_contract_preview"]).original_contract_preview(self.context,state),
                         "sources": sources, "test_contracts": test_contract_preview(self.context.root, sources, 1000),
                         "evidence_interpretation": "sources show CURRENT file spans; diff '-' lines show OLD removed source, never current defects. Separate spans can omit class scopes and repeat method names: this is NOT file corruption. Original tests are protected Python 2 design contracts, not migrated production or executable Python 3 tests. Report their copy-review need as uncertainty, never require editing originals. 'import package.submodule' binds 'package' in Python; do not invent a missing package binding. Ground any repair in a quoted CURRENT source expression, not a removed diff line or an omitted section.",
                         "changes": [{"file": row["file"], "diff": row.get("diff", "")[:300]} for row in state.get("current_diff", [])[:4]],
                         "instructions": "Review concrete migration defects only. Python 3 '/' on int operands returns float, NEVER integer floor division. Python 2 integral '/' floors, including negatives. Check integer monetary cents, row/index calculations and original contracts: unchanged '/' can be a real migration defect; do not call it preserved integer division. True division can be correct for float/Decimal or future division. Earlier agent claims are fallible and not evidence. For a syntax phase, defer semantic concerns to following tasks; do not block syntax conversion because planned semantic fixes remain. Missing runtime evidence is an uncertainty, never a reason to invent PASSED or request execution. repair_required only for a definite defect within this task's scope. Unresolved types/import execution/IO/GUI behavior must remain explicit uncertainties, not verified claims."}, StaticReview)
        failed = bool(evidence["syntax_errors"]) or (review.repair_required and task.get("phase") != "syntax")
        findings = review.findings + [row["file"] + ": " + row["error"] for row in evidence["syntax_errors"]]
        state.setdefault("static_feedback", []).extend(findings)
        if failed:
            state.setdefault("previous_errors", []).append("Static review: " + "; ".join(findings or [review.summary]))
            self.context.store.remember(state["migration_id"], "code_transformer", {"error": review.summary,
                                                                                  "changes": state.get("current_diff", [])})
        result = {"verdict": "FAILED" if failed else "INCONCLUSIVE", "stage": "static",
                  "review_source": "deterministic_syntax" if task.get("phase") == "syntax" and not state.get("current_diff") else "llm",
                  "static_checked": not failed, "reason": review.summary, "tests_run": 0,
                  "review": review.model_dump(), "evidence": evidence, "task": task["id"], "attempt": task["attempts"]}
        state["verification"] = result
        state.setdefault("static_checks", []).append(result)
        state.setdefault("agent_decisions", []).append({"agent": self.name, **review.model_dump()})
        self.context.event(self.name, "static_review", result)
        return state

    def run(self, state):
        task = state["migration_plan"][state["current_task"]]
        syntax_errors = []
        for file in task["files"]:
            try:
                ast.parse(self.tool("read_source_file", file=file), filename=file)
            except SyntaxError as exc:
                syntax_errors.append(str(exc))
        if task.get("validation_scope") == "syntax" and not syntax_errors:
            state["verification"] = {"verdict": "INCONCLUSIVE", "reason": "Converted group parses; runtime/global validation still required",
                                     "stage": "syntax", "syntax_validated": True, "tests_run": 0}
            self.context.event(self.name, "syntax_validation", state["verification"])
            return state
        if syntax_errors:
            result = {"verdict": Verdict.FAILED, "reason": "; ".join(syntax_errors), "tests_run": 0}
        else:
            arguments = {"version": "3"}
            if task.get("validation_scope") == "targeted":
                arguments["test_files"] = task["tests"]
            result = self.tool("run_unit_tests", **arguments)
        baseline = state["baseline_results"]
        if task.get("validation_scope") == "targeted":
            modules = [name[:-3].replace("/", ".") for name in task["tests"]]
            identifiers = [name for name in baseline.get("test_ids", []) if any(name.startswith(module + ".") for module in modules)]
            baseline = {**baseline, "test_ids": identifiers, "tests_run": len(identifiers)}
        verdict, reason = compare_baseline(baseline, result)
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
