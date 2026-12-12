from app.agents.base_agent import BaseAgent
from app.agents.prompt_context import small_sources, test_evidence, project_context
from app.tools.patch_tools import is_test


class MigrationPlanner(BaseAgent):
    name = "migration_planner"
    role = """Build small incremental Python migration tasks using exact files from the inventory.
Return tasks with unique IDs, dependencies, test acceptance criteria and human_review for semantic changes.
Tests must be preserved. Division, bytes/text, input and iterator semantics require human review.
Group coupled edits within the same source file into ONE task: the full existing test suite runs after each task.
Group mutually dependent modules together. All modules with Python 2 syntax needed by the full test suite must be converted in the SAME atomic task, before its first Python 3 tests. Use the dependency preview and read relevant modules progressively.
Do not split the same file across tasks when that would leave a known regression between tasks.
On replan use previous errors and memory; do not repeat a known failing approach."""
    allowed = frozenset({"read_source_file", "parse_with_tree_sitter"})

    def run(self, state):
        analysis = state["analysis_report"]
        files = [item["file"] for item in analysis["inventory"] if not is_test(item["file"])]
        decision = self.decide(
            state,
            {
                "files": files,
                "structure": project_context(analysis),
                "baseline": test_evidence(state.get("baseline_results")),
                "sources": small_sources(self, files) if len(files) <= 6 else {},
                "analyst_summary": analysis.get("summary", ""),
                "previous_errors": state.get("previous_errors", []),
            },
        )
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
        owners = {task.id for task in decision.tasks if legacy_files.intersection(task.files)}
        if len(owners) > 1:
            raise ValueError(
                "Group Python 2 syntax conversions into one atomic task: the complete test suite runs after each task"
            )
        state["migration_plan"] = [task.model_dump() for task in decision.tasks]
        return state
