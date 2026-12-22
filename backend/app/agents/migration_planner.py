from app.agents.base_agent import BaseAgent
from app.agents.prompt_context import small_sources, test_evidence, project_context, static_project_context
from app.tools.patch_tools import is_test
from app.schemas.domain import AgentDecision


class MigrationPlanner(BaseAgent):
    name = "migration_planner"
    role = """Build small incremental Python migration tasks using exact files from the inventory.
Return tasks with unique IDs, dependencies, test acceptance criteria and human_review for semantic changes.
Tests must be preserved. Division, bytes/text, input and iterator semantics require human review.
For a multi-module application, first propose coherent syntax/import groups using phase=syntax and validation_scope=syntax. These steps parse converted files without executing an incomplete application. Then propose semantic/integration tasks with global validation after all Python 2 syntax groups are converted. A targeted scope may name exact existing test files in tests; it never replaces mandatory global final validation.
Group coupled imports and package modules together where useful, using the dependency preview. Preserve protected tests; the separate mechanical-test-copy review handles their syntax.
Do not split the same file across tasks when that would leave a known regression between tasks.
On replan use previous errors and memory; do not repeat a known failing approach."""
    allowed = frozenset({"read_source_file", "parse_with_tree_sitter"})

    def run(self, state):
        analysis = state["analysis_report"]
        static = getattr(self.context, "validation_mode", "dynamic") == "static"
        files = [item["file"] for item in analysis["inventory"] if not is_test(item["file"])]
        saved = next((row for row in reversed(state.get("agent_decisions", []))
                      if row.get("agent") == self.name and row.get("tasks")), None)
        if static and saved is None:
            saved = next((row for row in reversed(self.context.store.recall(state["migration_id"], self.name)) if row.get("tasks")), None)
        recover = static and saved and not state.get("migration_plan") and not state.get("code_changes") and "Plan targets a missing or protected test file" in state.get("previous_errors", [])
        if recover:
            import hashlib
            from app.core.security import safe_path

            # Reuse only a genuine persisted decision for the exact unchanged input.
            if any(not row.get("sha256") or hashlib.sha256(safe_path(self.context.root, row["file"]).read_bytes()).hexdigest() != row["sha256"] for row in analysis["inventory"]):
                raise ValueError("Cannot reuse a planner decision after source changes")
            decision = AgentDecision.model_validate({key: value for key, value in saved.items() if key != "agent"})
            self.context.event(self.name, "decision_reused", {"reason": "Unchanged source; apply narrower protected-file policy before human approval", "new_provider_call": False})
            if not any(row.get("agent") == self.name and row.get("tasks") for row in state.get("agent_decisions", [])):
                state.setdefault("agent_decisions", []).append({"agent": self.name, **decision.model_dump()})
        else:
            decision = self.decide(
            state,
            {
                "files": files,
                "structure": static_project_context(analysis) if getattr(self.context, "validation_mode", "dynamic") == "static" else project_context(analysis),
                "baseline": test_evidence(state.get("baseline_results")),
                "sources": small_sources(self, files) if len(files) <= 6 else {},
                "analyst_summary": analysis.get("summary", ""),
                "previous_errors": state.get("previous_errors", []),
                "objectives": state.get("objectives", "Preserve all behavior"),
                "validation_mode": getattr(self.context, "validation_mode", "dynamic"),
            },
            )
        if static:
            inventory = {row["file"] for row in analysis["inventory"]}
            for task in decision.tasks:
                protected = [name for name in task.files if name in inventory and is_test(name)]
                writable = [name for name in task.files if name in files]
                if protected and writable and all(name in inventory for name in task.files):
                    original = task.model_dump()
                    task.files = writable
                    task.description = "Production files only; protected tests are read-only references. " + task.description
                    task.acceptance.append("Protected test originals remain unchanged; mechanical copies require separate independent review; no execution")
                    task.human_review = True
                    self.context.event(self.name, "protected_scope_restricted", {"original_task": original, "restricted_task": task.model_dump(), "read_only_tests": protected})
        ids = [task.id for task in decision.tasks]
        if len(set(ids)) != len(ids) or not ids:
            raise ValueError("Plan must have at least one task and unique IDs")
        ordered = []
        pending = list(decision.tasks)
        known = set()
        while pending:
            ready = [t for t in pending if set(t.dependencies).issubset(known)]
            if not ready:
                raise ValueError("Plan has circular or unknown dependencies")
            for task in ready:
                ordered.append(task)
                known.add(task.id)
                pending.remove(task)
        decision.tasks = ordered
        known = set()
        high_risk_files = {issue["file"] for issue in analysis["issues"] if issue["risk"] == "high"}
        for task in decision.tasks:
            if not task.files or any(file not in files for file in task.files):
                raise ValueError("Plan targets a missing or protected test file")
            if not set(task.dependencies).issubset(known):
                raise ValueError("Dependencies must precede each task; cycles are forbidden")
            if high_risk_files.intersection(task.files) or task.risk == "high":
                task.human_review = True
            task.status, task.attempts = "pending", 0
            known.add(task.id)
        legacy_files = {
            i["file"]
            for i in analysis["inventory"]
            if i.get("python3_syntax") is False and i["file"] in files
        }
        converted = set()
        for task in decision.tasks:
            converted.update(legacy_files.intersection(task.files))
            if getattr(self.context, "validation_mode", "dynamic") != "static" and task.validation_scope != "syntax" and legacy_files - converted:
                raise ValueError("Use syntax-only groups until all coupled Python 2 modules are converted before running tests")
            if task.validation_scope == "targeted" and (not task.tests or any(name not in analysis.get("tests", []) for name in task.tests)):
                raise ValueError("Targeted validation must name existing protected test files")
        state["migration_plan"] = [task.model_dump() for task in decision.tasks]
        static = getattr(self.context, "validation_mode", "dynamic") == "static"
        if static:
            from app.schemas.domain import MigrationTask

            # A generic deterministic base covers the entire non-test inventory.
            ident = "initial-syntax"
            while ident in known:
                ident += "-base"
            if len(files) > 100:
                raise ValueError("Split the application into reviewed syntax groups of at most 100 files")
            first = MigrationTask(id=ident, description="Fissix conversion of the complete application inventory without execution",
                                  files=files, phase="syntax", validation_scope="syntax", human_review=True)
            for task in state["migration_plan"]:
                task["dependencies"] = [ident, *task["dependencies"]]
            state["migration_plan"].insert(0, first.model_dump())
        if not any(task.validation_scope == "global" for task in decision.tasks) or (static and all(task.phase == "syntax" for task in decision.tasks)):
            from app.schemas.domain import MigrationTask

            ident = "global-integration"
            while ident in known:
                ident += "-final"
            state["migration_plan"].append(MigrationTask(
                id=ident, description="Static integration review of the converted application; no execution" if static else "Integration gate: execute the complete protected test suite after all syntax groups",
                files=files[:100], dependencies=[task.id for task in decision.tasks], phase="integration",
                validation_scope="global", risk="high", human_review=True,
                acceptance=["All application modules parse; behavior remains unvalidated"] if static else ["Actual global Python 3 tests match the real Python 2 baseline", "Review exact variants before local execution"]
            ).model_dump())
        return state
