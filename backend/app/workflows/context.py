import time
from pathlib import Path

from app.agents.base_agent import BudgetExceeded
from app.database.models import Migration, Project
from app.services.project_storage import assert_original
from app.core.security import safe_path
from app.schemas.domain import PatchProposal
from app.tools.code_analysis_tools import run_static_analysis
from app.tools.patch_tools import apply_proposal, deterministic_migration
from app.tools.tree_sitter_tools import parse_source, read_source, scan_repository


class RunCancelled(RuntimeError):
    pass


class WorkflowContext:
    def __init__(self, settings, store, migration_id, provider, sandbox):
        from app.llm.budget import effective_budget
        limit = effective_budget(store.get(Migration, migration_id).state, settings.max_tokens_per_run)
        if limit is not None:
            # An explicit human plan approval scopes this budget to one run.
            settings = settings.model_copy(update={"max_tokens_per_run": limit})
        duration = store.get(Migration, migration_id).state.get("approved_execution_seconds")
        if duration is not None:
            # Trusted operator approval for one run; keep the validated global bounds.
            settings = type(settings).model_validate({**settings.model_dump(), "max_run_seconds": duration})
        self.settings, self.store, self.migration_id = settings, store, migration_id
        self.provider, self.sandbox = provider, sandbox
        self.root = Path(store.get(Migration, migration_id).state["repository_path"])
        self.validation_mode = store.get(Migration, migration_id).state.get("validation_mode", "dynamic")
        self.project = store.get(Project, store.get(Migration, migration_id).project_id)
        original = Path(self.project.path).resolve()
        workspace = self.root.resolve()
        if workspace == original or workspace.is_relative_to(original) or original.is_relative_to(workspace):
            raise ValueError("Agent workspace must be independent from the protected original")
        self.started = time.monotonic()
        self.current_state = {}
        self.evidence_cache = {}
        self.tools = {
            "scan_repository": lambda use_tree_sitter=True: scan_repository(
                self.root,
                use_tree_sitter and store.get(Migration, migration_id).state.get("configuration") != "D",
            ),
            "read_source_file": lambda file: read_source(self.root, file, settings.max_source_bytes),
            "parse_with_tree_sitter": lambda file: parse_source(read_source(self.root, file)),
            "run_static_analysis": lambda: run_static_analysis(self.root),
            "deterministic_migration": lambda source, file=None: deterministic_migration(
                source, filename=str(safe_path(self.root, file)) if file else "source.py"
            ),
            "apply_patch": lambda proposal, allowed_files: apply_proposal(
                self.root, PatchProposal.model_validate(proposal), allowed_files
            ),
            "run_unit_tests": lambda version="3", test_files=None: (
                sandbox.run(self.root, version, test_files=test_files) if test_files
                else sandbox.run(self.root, version)
            ).model_dump(mode="json"),
        }
        if store.get(Migration, migration_id).state.get("configuration") == "D":
            self.tools.pop("parse_with_tree_sitter")
        if self.validation_mode == "static":
            from app.tools.static_migration import inspect_static

            self.tools.pop("run_unit_tests")
            self.tools["run_static_analysis"] = lambda: inspect_static(self.root)

    def event(self, agent, kind, payload):
        record = self.store.event(self.migration_id, agent, kind, payload)
        directory = self.current_state.get("run_directory")
        if directory:
            import json

            path = Path(directory) / "logs" / "events.jsonl"
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as output:
                output.write(json.dumps({"id": record.id, "agent": agent, "kind": kind,
                                         "created_at": record.created_at.isoformat(), "payload": record.payload}, ensure_ascii=False) + "\n")

    def persist(self, state, status):
        state["status"] = status
        self.current_state = state
        self.store.save_state(self.migration_id, state, status)
        directory = state.get("run_directory")
        if directory:
            import json

            directory = Path(directory)
            for key, relative in (("baseline_results", "test_results/baseline.json"),
                                  ("test_results", "test_results/observations.json"),
                                  ("final_report", "report/report.json"), ("checkpoints", "checkpoints/index.json")):
                if state.get(key) is not None:
                    path = directory / relative
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(json.dumps(state[key], ensure_ascii=False, indent=2), encoding="utf-8")

    def guard(self, state):
        status = self.store.get(Migration, self.migration_id).status
        if status in {"cancel_requested", "cancelled"}:
            raise RunCancelled("Migration cancelled by user")
        state["original_integrity"] = assert_original(self.settings, self.project)
        if time.monotonic() - self.started + state.get("execution_time", 0) > self.settings.max_run_seconds:
            raise BudgetExceeded("Global execution time limit reached", kind="execution_time_limit")
        if (
            max(state.get("token_usage", 0), state.get("token_budget_used", 0))
            >= self.settings.max_tokens_per_run
        ):
            raise BudgetExceeded("Token budget exhausted", details={"limit": self.settings.max_tokens_per_run,
                                                                  "consumed": max(state.get("token_usage", 0), state.get("token_budget_used", 0))})
