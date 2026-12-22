"""Durable database queue consumer. Start separately with python -m app.workers.worker."""

import threading
import time
from datetime import timedelta
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver
from sqlalchemy import select

from app.agents.base_agent import BudgetExceeded
from app.core.config import get_settings
from app.database.models import Job, Migration, now
from app.database.session import database, initialize
from app.llm.providers import ChatProvider, ProviderError
from app.repositories.store import Store
from app.services.report_pdf import publish_at_boundary
from app.tools.git_tools import rollback, git
from app.testing.runners import create_runner, StaticAnalysisRunner
from app.database.models import Project
from app.workflows.context import RunCancelled, WorkflowContext
from app.workflows.migration_graph import execute_graph, build_graph
from app.workflows.recovery import RecoveryConflict


def process_job(settings, store, job, provider=None, sandbox=None):
    migration = store.get(Migration, job.migration_id)
    if migration.status in {"cancelled", "cancel_requested"}:
        store.set_status(migration.id, "cancelled")
        store.finish_job(job.id, "cancelled")
        publish_at_boundary(settings, store, migration.id)
        return
    authorization = migration.state.get("fixture_authorization")
    project = store.get(Project, migration.project_id)
    if authorization and (
        project.source != authorization.get("source")
        or str(Path(project.path).resolve()) != authorization.get("origin_path")
    ):
        authorization = None
    # Static migrations never acquire a dynamic runner, even if a caller supplies one.
    runner = StaticAnalysisRunner() if migration.state.get("validation_mode") == "static" else (sandbox or create_runner(settings, authorization))
    context = WorkflowContext(settings, store, migration.id, provider or ChatProvider(settings), runner)
    context.current_state = migration.state.copy()
    if isinstance(context.provider, ChatProvider):
        context.provider.observe = lambda kind, payload: context.event("provider", kind, payload)
        context.provider.before_request = lambda: context.guard(context.current_state)
    store.set_status(migration.id, "running")
    try:
        with SqliteSaver.from_conn_string(str(settings.data_dir / "graph_checkpoints.sqlite")) as saver:
            restart_preflight = bool(job.payload.get("restart_preflight"))
            if job.action == "resume" and ((migration.state.get("blocked_reason") or {}).get("kind") in {"local_budget", "BudgetExceeded", "quota", "connection", "format", "context"}):
                graph = build_graph(context, saver)
                snapshot = graph.get_state({"configurable": {"thread_id": migration.id}})
                if "verify" in snapshot.next:
                    from app.workflows.recovery import restore_recorded_patch
                    restore_recorded_patch(context, snapshot.values)
            if job.action in {"resume", "retry", "approve"}:
                for key in ("initial_checkpoint", "task_checkpoint"):
                    commit = migration.state.get(key)
                    if commit:
                        if len(commit) != 40 or any(character not in "0123456789abcdef" for character in commit):
                            raise ValueError("Invalid saved Git checkpoint")
                        git(context.root, "cat-file", "-e", commit + "^{commit}")
            if job.action == "resume" and (migration.state.get("blocked_reason") or {}).get("kind") == "worker_interruption":
                graph = build_graph(context, saver)
                snapshot = graph.get_state({"configurable": {"thread_id": migration.id}})
                if not snapshot.values:
                    restart_preflight = True
                elif "transform" in snapshot.next and snapshot.values.get("task_checkpoint"):
                    # Replay an interrupted write from the committed task boundary,
                    # preserving the results of preceding completed tasks.
                    rollback(context.root, snapshot.values["task_checkpoint"])
                    context.event("workflow", "recovery_rollback", {"commit": snapshot.values["task_checkpoint"],
                                                                   "reason": "Replay interrupted transform from saved checkpoint"})
                elif snapshot.next:
                    import hashlib
                    from app.tools.tree_sitter_tools import read_source

                    latest = {}
                    for change in snapshot.values.get("code_changes", []):
                        if not change.get("rolled_back"):
                            latest[change["file"]] = change
                    for file, change in latest.items():
                        if hashlib.sha256(read_source(context.root, file).encode()).hexdigest() != change["sha256"]:
                            raise ValueError("Interrupted workspace differs from its saved patch; inspect before resuming")
                context.event("workflow", "recovery_checked", {"next_nodes": list(snapshot.next),
                                                               "original_preserved": True})
            initial = (
                migration.state if job.action == "start" or restart_preflight else None
            )
            resume = (
                job.payload
                if job.action == "approve"
                else (True if migration.state.get("status") in {"paused", "awaiting_code_review"}
                      and not restart_preflight else None)
            )
            execute_graph(context, saver, initial, resume, retry=job.action == "retry")
        current = store.get(Migration, migration.id)
        if current.status == "cancel_requested":
            context.persist(context.current_state, "cancelled")
        store.finish_job(job.id, "completed")
    except Exception as exc:
        state = context.current_state
        status = (
            "cancelled"
            if isinstance(exc, RunCancelled)
            else ("blocked" if isinstance(exc, (ProviderError, BudgetExceeded, RecoveryConflict)) else "error")
        )
        if state.get("task_checkpoint") and not isinstance(exc, (ProviderError, BudgetExceeded, RecoveryConflict)):
            try:
                rollback(context.root, state["task_checkpoint"])
            except (ValueError, RuntimeError, OSError) as recovery_error:
                state.setdefault("previous_errors", []).append("Rollback failed; workspace needs inspection: " + str(recovery_error)[:1000])
                context.event("workflow", "rollback_failed", {"checkpoint": state["task_checkpoint"],
                                                              "message": str(recovery_error)[:1000]})
        state.setdefault("previous_errors", []).append(str(exc)[:2000])
        from app.llm.diagnostics import failure_info
        state["blocked_reason"] = failure_info(exc)
        if status=="blocked" and store.get(Migration,migration.id).status=="pause_requested":
            status="paused"
        state["execution_time"] = state.get("execution_time", 0) + time.monotonic() - context.started
        context.persist(state, status)
        context.event(
            "workflow",
            "error",
            {
                "type": type(exc).__name__,
                "message": str(exc)[:2000],
                "retry_after": getattr(exc, "retry_after", None),
                "http_status": getattr(exc, "http_status", None),
                "provider_kind": getattr(exc, "kind", None),
            },
        )
        store.finish_job(job.id, status)
    finally:
        publish_at_boundary(settings, store, migration.id)


def heartbeat(store, job_id, stop):
    while not stop.wait(5):
        with store.sessions.begin() as session:
            session.get(Job, job_id).heartbeat_at = now()


def recover_stale(store, settings=None):
    interrupted = []
    with store.sessions.begin() as session:
        stale = session.scalars(
            select(Job).where(Job.status == "running", Job.heartbeat_at < now() - timedelta(seconds=60))
        )
        for job in stale:
            job.status = "interrupted"
            migration = session.get(Migration, job.migration_id)
            if migration.status not in {"completed", "cancelled"}:
                migration.status = "blocked"
                state = dict(migration.state)
                state.setdefault("previous_errors", []).append(
                    "Worker interrupted: heartbeat expired. Resume from the saved LangGraph checkpoint."
                )
                state["blocked_reason"] = {"kind": "worker_interruption", "workspace_preserved": True,
                                           "checkpoint": state.get("task_checkpoint") or state.get("initial_checkpoint")}
                migration.state = state
                interrupted.append(migration.id)
    if settings is not None:
        for migration_id in interrupted:
            publish_at_boundary(settings, store, migration_id)


def main():
    settings = get_settings()
    engine, sessions = database(settings)
    initialize(engine)
    store = Store(sessions)
    print("LegacyPilot worker ready; Ctrl+C to stop", flush=True)
    try:
        while True:
            recover_stale(store, settings)
            job = store.claim()
            if not job:
                time.sleep(1)
                continue
            stop = threading.Event()
            thread = threading.Thread(target=heartbeat, args=(store, job.id, stop), daemon=True)
            thread.start()
            try:
                process_job(settings, store, job)
            finally:
                stop.set()
                thread.join(timeout=6)
    except KeyboardInterrupt:
        print("Worker stopped", flush=True)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
