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
from app.tools.git_tools import rollback
from app.testing.runners import create_runner
from app.database.models import Project
from app.workflows.context import RunCancelled, WorkflowContext
from app.workflows.migration_graph import execute_graph


def process_job(settings, store, job, provider=None, sandbox=None):
    migration = store.get(Migration, job.migration_id)
    if migration.status in {"cancelled", "cancel_requested"}:
        store.set_status(migration.id, "cancelled")
        store.finish_job(job.id, "cancelled")
        return
    authorization = migration.state.get("fixture_authorization")
    project = store.get(Project, migration.project_id)
    if authorization and (
        project.source != authorization.get("source")
        or str(Path(project.path).resolve()) != authorization.get("origin_path")
    ):
        authorization = None
    runner = sandbox or create_runner(settings, authorization)
    context = WorkflowContext(settings, store, migration.id, provider or ChatProvider(settings), runner)
    context.current_state = migration.state.copy()
    if isinstance(context.provider, ChatProvider):
        context.provider.observe = lambda kind, payload: context.event("provider", kind, payload)
        context.provider.before_request = lambda: context.guard(context.current_state)
    store.set_status(migration.id, "running")
    try:
        with SqliteSaver.from_conn_string(str(settings.data_dir / "graph_checkpoints.sqlite")) as saver:
            initial = (
                migration.state if job.action == "start" or job.payload.get("restart_preflight") else None
            )
            resume = (
                job.payload
                if job.action == "approve"
                else (True if migration.state.get("status") in {"paused", "awaiting_code_review"} else None)
            )
            execute_graph(context, saver, initial, resume)
        current = store.get(Migration, migration.id)
        if current.status == "cancel_requested":
            context.persist(context.current_state, "cancelled")
        store.finish_job(job.id, "completed")
    except Exception as exc:
        state = context.current_state
        status = (
            "cancelled"
            if isinstance(exc, RunCancelled)
            else ("blocked" if isinstance(exc, (ProviderError, BudgetExceeded)) else "error")
        )
        if state.get("task_checkpoint") and not isinstance(exc, ProviderError):
            rollback(context.root, state["task_checkpoint"])
        state.setdefault("previous_errors", []).append(str(exc)[:2000])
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


def heartbeat(store, job_id, stop):
    while not stop.wait(5):
        with store.sessions.begin() as session:
            session.get(Job, job_id).heartbeat_at = now()


def recover_stale(store):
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
                migration.state = state


def main():
    settings = get_settings()
    engine, sessions = database(settings)
    initialize(engine)
    store = Store(sessions)
    print("LegacyPilot worker ready; Ctrl+C to stop", flush=True)
    try:
        while True:
            recover_stale(store)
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
