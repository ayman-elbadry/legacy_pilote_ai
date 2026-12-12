"""Real approved-fixture workflow; no mock results, responses or patches.

--approve-reviewed-plan is explicitly required for the human gate in automation.
Stop the normal queue worker first: this script claims and processes its own jobs.
"""

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.core.config import Settings
from app.database.models import Job, Migration
from app.database.session import database, initialize
from app.repositories.store import Store
from app.schemas.domain import MigrationCreate
from app.services.migration_service import MigrationService
from app.workers.worker import process_job
from app.testing.trust import verify_fixture


def run(fixture, configuration, approve=False, run_id=None, settings=None, output_dir=None, on_created=None):
    cfg = (settings or Settings()).prepare()
    engine, sessions = database(cfg)
    initialize(engine)
    store = Store(sessions)
    service = MigrationService(cfg, store)
    started = time.monotonic()
    if run_id:
        migration = store.get(Migration, run_id)
        if not migration.state.get("fixture_authorization"):
            raise ValueError("Only approved fixture runs may be resumed by this script")
        action = "start" if migration.status == "created" else "resume"
        service.action(migration.id, action)
    else:
        project = service.import_fixture(fixture)
        migration = service.create(
            MigrationCreate(project_id=project.id, configuration=configuration, max_attempts=3)
        )
        if on_created:
            on_created(migration.id)
        service.action(migration.id, "start")
        action = "start"
    # Claim this migration's job, without processing unrelated queued work.
    from sqlalchemy import select, update

    with store.sessions.begin() as session:
        job = session.scalar(select(Job).where(Job.migration_id == migration.id, Job.status == "queued"))
        if not job:
            raise RuntimeError("Expected queued migration job")
        session.execute(update(Job).where(Job.id == job.id, Job.status == "queued").values(status="running"))
        session.refresh(job)
    print("Running", migration.id, fixture, configuration, action, flush=True)
    process_job(cfg, store, job)
    saved = store.get(Migration, migration.id)
    approval_count = 0
    while saved.status == "awaiting_approval" and approve and approval_count < 2:
        approval_count += 1
        authorization = saved.state["fixture_authorization"]
        verify_fixture(Path(authorization["origin_path"]), authorization["fixture_id"], original=True)
        tasks = saved.state["migration_plan"]
        permitted = {name for name in authorization["files"] if not Path(name).name.startswith("test")}
        if any(not set(task["files"]).issubset(permitted) for task in tasks):
            raise ValueError("Plan targets unapproved files")
        payload = {"approved": True, "excluded_tasks": [], "acknowledge_risks": True}
        store.event(
            saved.id,
            "developer-review",
            "plan_review",
            {
                "authorization": "Explicit user mission: approved-fixture developer-reviewed experiment; no external execution",
                "plan": tasks,
                "approved": True,
                "risk_acknowledgment": "Integer-division contract in audited fixture tests",
            },
        )
        service.action(saved.id, "approve", payload)
        with store.sessions.begin() as session:
            job = session.scalar(select(Job).where(Job.migration_id == saved.id, Job.status == "queued"))
            session.execute(update(Job).where(Job.id == job.id).values(status="running"))
            session.refresh(job)
        process_job(cfg, store, job)
        saved = store.get(Migration, migration.id)
    saved = store.get(Migration, migration.id)
    report = service.report(saved.id)
    measured = datetime.now(timezone.utc)
    created = saved.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    report.update(
        configuration=configuration,
        fixture=fixture,
        model=cfg.llm_model,
        provider=cfg.llm_provider,
        measured_at=measured.isoformat(),
        created_at=created.isoformat(),
        elapsed_from_creation_seconds=(measured - created).total_seconds(),
        wall_seconds=time.monotonic() - started,
        protocol={
            "temperature": cfg.llm_temperature,
            "max_tokens": cfg.max_tokens_per_run,
            "max_attempts": saved.state["max_attempts"],
            "max_output_tokens": cfg.llm_max_output_tokens,
            "max_run_seconds": cfg.max_run_seconds,
            "rate_limit_retries": cfg.llm_rate_limit_retries,
            "manifest_sha256": saved.state["fixture_authorization"]["manifest_sha256"],
            "response_mode": cfg.groq_response_mode,
            "reasoning_effort": cfg.groq_reasoning_effort,
            "structured_retries": cfg.llm_structured_retries,
            "transport_retries": cfg.llm_transport_retries,
            "risk_detector": "shared-tokenizer-v2",
        },
    )
    report["events"] = [
        {
            "id": item.id,
            "agent": item.agent,
            "kind": item.kind,
            "payload": item.payload,
            "created_at": item.created_at.isoformat(),
        }
        for item in store.events(saved.id, limit=1000)
    ]
    directory = Path(output_dir) if output_dir else ROOT / "experiments/local-runs"
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / (saved.id + ".json")
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    result = {
        "migration_id": saved.id,
        "fixture": fixture,
        "configuration": configuration,
        "status": saved.status,
        "verdict": report.get("final", {}).get("verdict") if report.get("final") else None,
        "tokens": report["tokens"],
        "attempts": saved.state.get("iteration_count", 0),
        "baseline": (report.get("baseline") or {}).get("verdict"),
        "errors": [value[-400:] for value in report["errors"][-1:]],
    }
    print(json.dumps(result, ensure_ascii=False), flush=True)
    engine.dispose()
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--fixture", choices=["calculator", "products", "files", "imports", "semantics"], default="semantics"
    )
    parser.add_argument("--configuration", choices=list("ABCDE"), default="C")
    parser.add_argument("--approve-reviewed-plan", action="store_true")
    parser.add_argument("--resume")
    args = parser.parse_args()
    run(args.fixture, args.configuration, args.approve_reviewed_plan, args.resume)
