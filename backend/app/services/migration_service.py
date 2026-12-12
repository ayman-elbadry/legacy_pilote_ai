import io
import json
import zipfile
from pathlib import Path

from app.database.models import Experiment, Migration, Project, uid
from app.tools.git_tools import initialize_git
from app.tools.repository_tools import extract_zip, import_github, isolated_workspace
from app.testing.trust import authorize_project, source_fixture


class MigrationService:
    def __init__(self, settings, store):
        self.settings, self.store = settings, store

    def import_zip(self, name, data):
        target = self.settings.data_dir / "projects" / uid()
        try:
            result = extract_zip(data, target, self.settings)
        except zipfile.BadZipFile:
            from app.core.security import UnsafeInput

            raise UnsafeInput("Invalid ZIP archive") from None
        except OSError:
            from app.core.security import UnsafeInput

            raise UnsafeInput(
                "Archive cannot be extracted; check conflicting filenames and local storage"
            ) from None
        return self.store.add(
            Project(name=Path(name or "project.zip").stem[:200], source="zip", path=result["path"])
        )

    def import_github(self, request):
        target = self.settings.data_dir / "projects" / uid()
        result = import_github(request.url, request.ref, target, self.settings)
        return self.store.add(
            Project(name=result["name"], source=request.url + "@" + result["commit"], path=result["path"])
        )

    def import_fixture(self, fixture_id):
        source = source_fixture(fixture_id)
        root = isolated_workspace(source, self.settings.data_dir / "projects")
        return self.store.add(
            Project(name=fixture_id, source="trusted-fixture:" + fixture_id, path=str(root))
        )

    def create(self, request):
        project = self.store.get(Project, request.project_id)
        root = isolated_workspace(Path(project.path), self.settings.data_dir / "workspaces")
        commit = initialize_git(root)
        migration_id = uid()
        state = {
            **request.model_dump(),
            "migration_id": migration_id,
            "repository_path": str(root),
            "source_language": "python",
            "initial_checkpoint": commit,
            "completed_tasks": [],
            "failed_tasks": [],
            "previous_errors": [],
            "test_results": [],
            "agent_decisions": [],
            "iteration_count": 0,
            "token_usage": 0,
            "execution_time": 0,
            "human_approval": False,
            "status": "created",
            "code_changes": [],
            "checkpoints": [],
            "fixture_authorization": authorize_project(project, root, self.settings),
            "runner_name": self.settings.test_runner,
        }
        return self.store.add(
            Migration(id=migration_id, project_id=project.id, state=state, status="created")
        )

    def action(self, migration_id, action, payload=None):
        migration = self.store.get(Migration, migration_id)
        allowed = {
            "start": {"created"},
            "approve": {"awaiting_approval"},
            "resume": {"paused", "blocked", "error", "awaiting_code_review"},
            "pause": {"running", "analyzing"},
            "cancel": {
                "created",
                "running",
                "analyzing",
                "awaiting_approval",
                "paused",
                "blocked",
                "error",
                "queued",
                "awaiting_code_review",
            },
        }
        if migration.status not in allowed[action]:
            raise ValueError(f"Cannot {action} migration in state {migration.status}")
        if action in {"pause", "cancel"}:
            status = (
                "pause_requested"
                if action == "pause"
                else ("cancel_requested" if migration.status in {"running", "analyzing"} else "cancelled")
            )
            self.store.set_status(migration_id, status)
        else:
            if action == "resume":
                from app.testing.trust import verify_authorization

                state = dict(migration.state)
                if not state.get("fixture_authorization"):
                    project = self.store.get(Project, migration.project_id)
                    state["fixture_authorization"] = authorize_project(
                        project, Path(state["repository_path"]), self.settings
                    )
                    if state["fixture_authorization"] and not state.get("baseline_results"):
                        payload = {"restart_preflight": True}
                if migration.status == "awaiting_code_review":
                    verify_authorization(Path(state["repository_path"]), state.get("fixture_authorization"))
                self.store.save_state(migration_id, state)
            self.store.enqueue(migration_id, action, payload, allowed_statuses=allowed[action])
        self.store.event(migration_id, "user", action, payload or {})
        return self.store.get(Migration, migration_id)

    def report(self, migration_id):
        item = self.store.get(Migration, migration_id)
        state = item.state
        return {
            "migration_id": item.id,
            "status": item.status,
            "analysis": state.get("analysis_report"),
            "plan": state.get("migration_plan", []),
            "baseline": state.get("baseline_results"),
            "tests": state.get("test_results", []),
            "changes": state.get("code_changes", []),
            "decisions": state.get("agent_decisions", []),
            "final": state.get("final_report"),
            "tokens": state.get("token_usage", 0),
            "execution_time": state.get("execution_time", 0),
            "runner": state.get("runner_info", {"name": state.get("runner_name", "unknown")}),
            "fixture_authorization": state.get("fixture_authorization"),
            "errors": state.get("previous_errors", []),
        }

    def export(self, migration_id):
        item = self.store.get(Migration, migration_id)
        if item.status in {
            "created",
            "queued",
            "running",
            "analyzing",
            "pause_requested",
            "cancel_requested",
        }:
            raise ValueError("Wait until the worker stops before downloading a consistent artifact")
        root = Path(item.state["repository_path"])
        output = io.BytesIO()
        report = self.report(migration_id)
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            for file in sorted(root.rglob("*")):
                from app.core.security import safe_path, sensitive_file, has_secret

                relative = file.relative_to(root).as_posix()
                if ".git" in file.relative_to(root).parts:
                    continue
                if file.is_symlink() or file.is_junction():
                    raise ValueError("Unsafe link in export")
                if file.is_file():
                    safe_path(root, relative)
                    if sensitive_file(relative) or has_secret(file.read_bytes()):
                        raise ValueError("Remove private configuration and secrets before exporting")
                    archive.write(file, "project/" + file.relative_to(root).as_posix())
            archive.writestr("report.json", json.dumps(report, ensure_ascii=False, indent=2))
            archive.writestr("plan.json", json.dumps(item.state.get("migration_plan", []), indent=2))
            archive.writestr("tests.json", json.dumps(item.state.get("test_results", []), indent=2))
            archive.writestr("migration.patch", (item.state.get("final_report") or {}).get("diff", ""))
        return output.getvalue()

    def experiment(self, request):
        # An experiment produces reviewable plans. Each run still requires human approval.
        from app.schemas.domain import MigrationCreate

        for project_id in request.project_ids:
            self.store.get(Project, project_id)
        runs = []
        for _ in range(request.repetitions):
            for project_id in request.project_ids:
                for configuration in "ABCDE":
                    run = self.create(MigrationCreate(project_id=project_id, configuration=configuration))
                    self.action(run.id, "start")
                    runs.append(run.id)
        return self.store.add(
            Experiment(
                name=request.name,
                parameters={
                    **request.model_dump(),
                    "provider": self.settings.llm_provider,
                    "model": self.settings.llm_model,
                    "temperature": self.settings.llm_temperature,
                    "max_tokens": self.settings.max_tokens_per_run,
                    "max_seconds": self.settings.max_run_seconds,
                    "test_runner": self.settings.test_runner,
                },
                migration_ids=runs,
            )
        )
