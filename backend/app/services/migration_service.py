import io
import json
import zipfile
from pathlib import Path

from app.database.models import Experiment, Migration, Project, uid
from app.tools.git_tools import initialize_git
from app.tools.repository_tools import extract_zip, import_github
from app.testing.trust import authorize_project, source_fixture
from app.services.project_storage import seal_project, assert_original, copy_project, project_metadata


class MigrationService:
    def __init__(self, settings, store):
        self.settings, self.store = settings, store

    def import_zip(self, name, data):
        project_id = uid()
        target = self.settings.data_dir / "projects" / project_id / "original"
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
        project = Project(id=project_id, name=Path(name or "project.zip").stem[:200], source="zip", path=result["path"])
        seal_project(self.settings, project, data, Path(name or "project.zip").name)
        return self.store.add(project)

    def import_github(self, request):
        project_id = uid()
        target = self.settings.data_dir / "projects" / project_id / "original"
        result = import_github(request.url, request.ref, target, self.settings)
        project = Project(id=project_id, name=result["name"], source=request.url + "@" + result["commit"], path=result["path"])
        seal_project(self.settings, project, result.get("archive_data"), result["name"] + "-" + result["commit"] + ".zip")
        return self.store.add(project)

    def import_fixture(self, fixture_id):
        source = source_fixture(fixture_id)
        project_id = uid()
        root = copy_project(source, self.settings.data_dir / "projects" / project_id / "original")
        project = Project(id=project_id, name=fixture_id, source="trusted-fixture:" + fixture_id, path=str(root))
        seal_project(self.settings, project)
        return self.store.add(project)

    def create(self, request):
        project = self.store.get(Project, request.project_id)
        integrity = assert_original(self.settings, project)
        migration_id = uid()
        run_directory = self.settings.data_dir / "migrations" / migration_id
        root = copy_project(Path(project.path), run_directory / "workspace")
        for name in ("checkpoints", "logs", "test_results", "report"):
            (run_directory / name).mkdir(parents=True, exist_ok=True)
        commit = initialize_git(root)
        state = {
            **request.model_dump(),
            "token_budget": request.token_budget or self.settings.max_tokens_per_run,
            "initial_token_budget": request.token_budget or self.settings.max_tokens_per_run,
            "migration_id": migration_id,
            "repository_path": str(root),
            "source_language": "python",
            "initial_checkpoint": commit,
            "original_integrity": integrity,
            "project_name": request.project_name or project.name,
            "file_count": len(project_metadata(self.settings, project)["files"]),
            "run_directory": str(run_directory.resolve()),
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
            "fixture_authorization": None if request.validation_mode == "static" else authorize_project(project, root, self.settings),
            "runner_name": "static" if request.validation_mode == "static" else self.settings.test_runner,
            "static_checks": [],
        }
        return self.store.add(
            Migration(id=migration_id, project_id=project.id, state=state, status="created")
        )

    def fork_static(self, migration_id):
        from app.schemas.domain import MigrationCreate

        previous = self.store.get(Migration, migration_id)
        if previous.status in {"queued", "running", "analyzing", "pause_requested", "cancel_requested"}:
            raise ValueError("Pause or stop the current migration before creating a linked static run")
        fields = {key: previous.state[key] for key in MigrationCreate.model_fields if key in previous.state}
        from app.llm.budget import effective_budget, PRESETS
        fields["token_budget"] = effective_budget(previous.state, self.settings.max_tokens_per_run)
        fields["confirm_custom_budget"] = fields["token_budget"] not in PRESETS
        item = self.create(MigrationCreate(**{**fields, "project_id": previous.project_id, "validation_mode": "static"}))
        self.store.save_state(item.id, {**item.state, "linked_migration_id": previous.id})
        self.store.event(item.id, "user", "static_fork", {"linked_migration_id": previous.id, "execution_authorized": False})
        return self.action(item.id, "start")

    def action(self, migration_id, action, payload=None):
        migration = self.store.get(Migration, migration_id)
        if action not in {"cancel", "pause"}:
            assert_original(self.settings, self.store.get(Project, migration.project_id))
        allowed = {
            "start": {"created"},
            "approve": {"awaiting_approval"},
            "resume": {"paused", "blocked", "error", "awaiting_code_review"},
            "retry": {"human_review_required", "incomplete", "candidate_ready"},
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
        if action == "resume":
            from app.llm.budget import overview
            budget = overview(migration.state, self.settings.max_tokens_per_run)
            reason = migration.state.get("blocked_reason") or {}
            needed = (budget["next_call"] or {}).get("required_for_next_call", 0)
            if budget["remaining"] < max(256, needed):
                raise ValueError("Increase the local token budget before resuming; no new job or provider call was created")
            if reason.get("kind") == "quota" and reason.get("retry_available_at"):
                from datetime import datetime, timezone
                if datetime.fromisoformat(reason["retry_available_at"]) > datetime.now(timezone.utc):
                    raise ValueError("Provider quota wait is still active; increasing a local budget cannot bypass it")
        if action in {"pause", "cancel"}:
            status = (
                "pause_requested"
                if action == "pause"
                else ("cancel_requested" if migration.status in {"running", "analyzing"} else "cancelled")
            )
            self.store.set_status(migration_id, status)
        else:
            if action == "resume" and migration.state.get("validation_mode") != "static":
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
            if action == "approve" and payload and payload.get("token_budget") is not None:
                from app.schemas.domain import Approval

                approved = Approval.model_validate(payload)
                if not approved.approved:
                    raise ValueError("A token budget requires explicit plan approval")
                self.store.save_state(migration_id, {**migration.state, "approved_token_budget": approved.token_budget})
            self.store.enqueue(migration_id, action, payload, allowed_statuses=allowed[action])
        self.store.event(migration_id, "user", action, payload or {})
        if action == "cancel" and status == "cancelled":
            from app.services.report_pdf import publish_at_boundary
            publish_at_boundary(self.settings, self.store, migration_id)
        return self.store.get(Migration, migration_id)

    def progress(self, migration_id):
        item = self.store.get(Migration, migration_id)
        state, records, cursor = item.state, [], 0
        while batch := self.store.events(migration_id, cursor):
            records.extend(batch)
            cursor = batch[-1].id
        names = ("legacy_analyst", "migration_planner", "code_transformer", "regression_verifier")
        phases = {"analyze": names[0], "plan": names[1], "transform": names[2], "verify": names[3],
                  "baseline": names[3], "finalize": names[3]}
        agents = {name: "WAITING" for name in names}
        active = None
        for event in records:
            name = phases.get(event.agent, event.agent)
            if name not in agents:
                continue
            if event.kind == "started":
                agents[name], active = "RUNNING", name
            elif event.kind in {"completed", "decision", "verdict"}:
                agents[name] = "COMPLETED"
                if active == name:
                    active = None
            elif event.kind == "retry":
                agents[name], active = "RETRYING", name
        if item.status not in {"running", "analyzing"}:
            for name in names:
                if agents[name] in {"RUNNING", "RETRYING"}:
                    agents[name] = "FAILED" if item.status == "error" else "BLOCKED"
            active = None
        tasks = state.get("migration_plan", [])
        done = sum(task["status"] in {"passed", "converted", "needs_review", "static_checked"} for task in tasks)
        calls = sum(event.agent == "provider" and event.kind == "request" for event in records)
        # Legacy/Ollama providers have only completion telemetry; do not invent retry counts.
        known_calls = calls or sum(event.kind == "llm" for event in records)
        active_seconds = state.get("execution_time", 0)
        if item.status in {"running", "analyzing", "pause_requested", "cancel_requested"}:
            from datetime import datetime, timezone
            from sqlalchemy import select
            from app.database.models import Job

            with self.store.sessions() as session:
                started = session.scalar(select(Job.started_at).where(Job.migration_id == item.id, Job.status == "running").order_by(Job.started_at.desc()))
            if started:
                active_seconds += max(0, (datetime.now(timezone.utc) - started.replace(tzinfo=started.tzinfo or timezone.utc)).total_seconds())
        return {"migration_id": item.id, "status": item.status, "project_name": state.get("project_name"),
                "source_version": state.get("source_version"), "target_version": state.get("target_version"),
                "files": state.get("file_count"), "tasks": len(tasks), "tasks_completed": done,
                "progress": round(done / len(tasks) * 100, 1) if tasks else 0,
                "active_agent": active, "agents": agents, "llm_calls": known_calls,
                "llm_calls_basis": "provider_requests" if calls else "recorded_completions_only",
                "tokens": state.get("token_usage", 0), "attempts": state.get("iteration_count", 0),
                "active_seconds": active_seconds,
                "last_event": {"id": records[-1].id, "agent": records[-1].agent, "kind": records[-1].kind,
                               "created_at": records[-1].created_at} if records else None,
                "blocked_reason": state.get("blocked_reason")}

    def workspace_files(self, migration_id):
        from app.services.project_storage import fingerprints

        item = self.store.get(Migration, migration_id)
        project = self.store.get(Project, item.project_id)
        integrity = assert_original(self.settings, project)
        original = fingerprints(project.path)
        current = fingerprints(item.state["repository_path"])
        return {"original": sorted(original), "current": sorted(current),
                "modified": [name for name in sorted(set(original) | set(current)) if original.get(name) != current.get(name)],
                "original_integrity": integrity}

    def file_pair(self, migration_id, file):
        from app.tools.tree_sitter_tools import read_source
        from app.core.security import safe_path

        item = self.store.get(Migration, migration_id)
        project = self.store.get(Project, item.project_id)
        assert_original(self.settings, project)
        values = {"file": file, "binary": False}
        for label, root in (("original", Path(project.path)), ("current", Path(item.state["repository_path"]))):
            path = safe_path(root, file)
            try:
                value = read_source(root, file) if path.is_file() else ""
                if "\x00" in value:
                    raise UnicodeError("Binary asset")
                values[label] = value
            except (UnicodeError, SyntaxError):
                values[label], values["binary"] = None, True
        return values

    def export_filename(self, migration_id):
        import re
        import unicodedata

        item = self.store.get(Migration, migration_id)
        name = unicodedata.normalize("NFKD", item.state.get("project_name") or "project").encode("ascii", "ignore").decode()
        name = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip(".-")[:160] or "project"
        name = re.sub(r"(?i)(python|py)[-_]?2(?:\.7)?$", "Python3", name)
        if item.state.get("validation_mode") == "static" and item.status == "candidate_ready":
            return name + "-UNVALIDATED.zip"
        return name + (".zip" if item.status == "completed" else "-PARTIAL-UNVALIDATED.zip")

    def report(self, migration_id):
        item = self.store.get(Migration, migration_id)
        state = item.state
        project = self.store.get(Project, item.project_id)
        from app.services.project_storage import verify_original

        observed_failures = {name for row in state.get("test_results", []) for name in row.get("failed_test_ids", []) + row.get("error_test_ids", [])}
        final = state.get("final_report") or {}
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
            "original_integrity": verify_original(self.settings, project),
            "project_name": project.name,
            "test_categories": state.get("test_categories", {"business": "see unittest evidence", "integration": "not separately classified", "gui": "not_executed", "manual": "not_executed"}),
            "files_analyzed": len((state.get("analysis_report") or {}).get("inventory", [])),
            "files_modified": len({row["file"] for row in state.get("code_changes", []) if not row.get("rolled_back")}),
            "tasks_successful": sum(task["status"] in {"passed", "converted", "static_checked"} for task in state.get("migration_plan", [])),
            "tasks_failed": len(state.get("failed_tasks", [])),
            "regressions": {"observed_test_ids": sorted(observed_failures),
                            "corrected_test_ids": sorted(observed_failures) if final.get("verdict") == "PASSED" else None,
                            "count_basis": "Actual failing test IDs when available; unknown for older harness results"},
            "history": state.get("report_history", []),
            "validation_mode": state.get("validation_mode", "dynamic"),
            "static_checks": state.get("static_checks", []),
            "external_validation_observations": state.get("external_validation_observations", []),
            "test_profile": state.get("test_profile"),
            "test_adaptations": state.get("test_adaptations"),
            "linked_migration_id": state.get("linked_migration_id"),
            "token_budget": __import__("app.llm.budget", fromlist=["overview"]).overview(state, self.settings.max_tokens_per_run),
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
        assert_original(self.settings, self.store.get(Project, item.project_id))
        output = io.BytesIO()
        report = self.report(migration_id)
        execution_files = None
        if item.status == "completed" and (item.state.get("fixture_authorization") or {}).get("kind") == "reviewed_project":
            from app.testing.developer_review import reviewed_execution_files
            from app.testing.trust import file_set, verify_authorization

            verify_authorization(root, item.state["fixture_authorization"])
            execution_files, adaptations = reviewed_execution_files(file_set(root), item.state["fixture_authorization"], "3")
            report["test_adaptations"] = adaptations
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
                    if execution_files is not None:
                        archive.writestr("project/" + relative, execution_files[relative])
                    else:
                        archive.write(file, "project/" + relative)
            partial = item.status != "completed" or (item.state.get("final_report") or {}).get("verdict") != "PASSED"
            archive.writestr("VALIDATION_STATUS.txt", "PARTIAL / NOT VALIDATED\n" if partial else "Global automated tests passed. See report for GUI/manual limitations.\n")
            if item.state.get("validation_mode") == "static":
                archive.writestr("STATIC_CANDIDATE.txt", "UNVALIDATED PYTHON 3 CANDIDATE. Source/AST review only. No project modules imported or executed. No functional tests passed in this run.\n")
                from app.testing.test_adaptation import prepare_test_copies

                copies = prepare_test_copies(root)
                archive.writestr("test-adaptations/manifest.json", json.dumps(copies, ensure_ascii=False, indent=2))
                for name, row in copies["files"].items():
                    archive.writestr("test-adaptations/python3/" + name, row["source"])
                archive.writestr("test-adaptations/REVIEW_REQUIRED.md", "Original tests and assertions are unchanged in project/. These are separate mechanical Fissix copies, NOT independently approved and NOT executed. Review them and obtain execution authorization before overlaying them into an isolated execution snapshot.\n")
            instructions = "# Exported migration\n\n" + ("PARTIAL / NOT VALIDATED. Inspect errors and do not assume the application works.\n\n" if partial else "Global automated tests passed; review GUI/manual limitations in report.json.\n\n")
            instructions += "Use a separately configured Python 3 interpreter, standard library and the project's reviewed dependencies. No dependencies were installed automatically.\n\nFrom this directory: `python -B -m unittest discover -s tests -p 'test*.py' -v` (adjust the test directory to the actual project).\n"
            if item.state.get("validation_mode") == "static":
                instructions = "# Python 3 candidate — FUNCTIONALLY UNVALIDATED\n\nNo project module was imported or executed by this migration. Original tests remain unchanged here, including any Python 2 syntax. Separate mechanical copies are in ../test-adaptations/python3/ and REQUIRE independent review.\n\nDo not run this candidate on an unprotected host without the required trust authorization. After authorization, use a reviewed isolated environment, copy the approved test adaptations into its disposable snapshot, then execute the Python 2 baseline and Python 3 target suites. GUI tests require a separate Windows session and explicit permission. Historical baseline JSON is not target runtime evidence.\n"
            if (root / "main.py").is_file() and item.state.get("validation_mode") != "static":
                instructions += "\nAn entry point main.py is present: `python -B main.py`. Consult its documented arguments before choosing a data file. GUI execution is a separate validation step.\n"
            archive.writestr("project/MIGRATION_RUN.md", instructions)
            archive.writestr("report.json", json.dumps(report, ensure_ascii=False, indent=2))
            archive.writestr("plan.json", json.dumps(item.state.get("migration_plan", []), indent=2))
            archive.writestr("tests.json", json.dumps(item.state.get("test_results", []), indent=2))
            from app.services.report_pdf import generate_artifacts
            pdf, patch = generate_artifacts(self.settings, self.store, migration_id)
            archive.writestr("migration.pdf", pdf)
            archive.writestr("migration.patch", patch or b"")
            records, cursor = [], 0
            while batch := self.store.events(migration_id, cursor):
                records.extend({"id": event.id, "agent": event.agent, "kind": event.kind,
                                "created_at": event.created_at.isoformat(), "payload": event.payload} for event in batch)
                cursor = batch[-1].id
            from app.core.security import public_payload

            archive.writestr("traces.json", json.dumps(public_payload(records), ensure_ascii=False, indent=2))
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
