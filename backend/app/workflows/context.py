import time
from pathlib import Path

from app.agents.base_agent import BudgetExceeded
from app.database.models import Migration
from app.schemas.domain import PatchProposal
from app.tools.code_analysis_tools import run_static_analysis
from app.tools.patch_tools import apply_proposal, deterministic_migration
from app.tools.tree_sitter_tools import parse_source, read_source, scan_repository


class RunCancelled(RuntimeError):
    pass


class WorkflowContext:
    def __init__(self, settings, store, migration_id, provider, sandbox):
        self.settings, self.store, self.migration_id = settings, store, migration_id
        self.provider, self.sandbox = provider, sandbox
        self.root = Path(store.get(Migration, migration_id).state["repository_path"])
        self.started = time.monotonic()
        self.current_state = {}
        self.tools = {
            "scan_repository": lambda use_tree_sitter=True: scan_repository(
                self.root,
                use_tree_sitter and store.get(Migration, migration_id).state.get("configuration") != "D",
            ),
            "read_source_file": lambda file: read_source(self.root, file, settings.max_source_bytes),
            "parse_with_tree_sitter": lambda file: parse_source(read_source(self.root, file)),
            "run_static_analysis": lambda: run_static_analysis(self.root),
            "deterministic_migration": deterministic_migration,
            "apply_patch": lambda proposal, allowed_files: apply_proposal(
                self.root, PatchProposal.model_validate(proposal), allowed_files
            ),
            "run_unit_tests": lambda version="3": sandbox.run(self.root, version).model_dump(mode="json"),
        }
        if store.get(Migration, migration_id).state.get("configuration") == "D":
            self.tools.pop("parse_with_tree_sitter")

    def event(self, agent, kind, payload):
        self.store.event(self.migration_id, agent, kind, payload)

    def persist(self, state, status):
        state["status"] = status
        self.current_state = state
        self.store.save_state(self.migration_id, state, status)

    def guard(self, state):
        status = self.store.get(Migration, self.migration_id).status
        if status in {"cancel_requested", "cancelled"}:
            raise RunCancelled("Migration cancelled by user")
        if time.monotonic() - self.started + state.get("execution_time", 0) > self.settings.max_run_seconds:
            raise BudgetExceeded("Global execution time limit reached")
        if (
            max(state.get("token_usage", 0), state.get("token_budget_used", 0))
            >= self.settings.max_tokens_per_run
        ):
            raise BudgetExceeded("Token budget exhausted")
