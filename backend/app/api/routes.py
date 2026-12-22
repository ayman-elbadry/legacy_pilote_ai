import asyncio
import json
from pathlib import Path

from fastapi import APIRouter, File, Query, Request, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.responses import Response, StreamingResponse

from app.database.models import Experiment, Migration, Project
from app.schemas.domain import Approval, ExperimentCreate, GithubImport, MigrationCreate, FixtureImport, BudgetUpdate
from app.testing.interpreters import discover
from app.testing.trust import manifest

router = APIRouter(prefix="/api/v1")


def services(request):
    return request.app.state.service, request.app.state.store


@router.get("/settings")
def settings(request: Request):
    cfg = request.app.state.settings
    return {
        "provider": cfg.llm_provider,
        "model": cfg.llm_model,
        "llm_configured": bool(cfg.llm_model and (cfg.groq_api_key if cfg.llm_provider == "groq" else True)),
        "max_attempts": cfg.max_agent_iterations,
        "max_tokens": cfg.max_tokens_per_run,
        "sandbox_available": request.app.state.sandbox.available(),
        "single_operator": True,
        "runner": request.app.state.sandbox.describe(),
        "python_versions": discover(cfg),
        "supported_languages": ["python"],
        "tested_versions": {"source": "2.7.18", "target": "3.14"},
        "migration_modes": [{"id": "static", "executes_project": False, "functional_validation": False},
                            {"id": "dynamic", "executes_project": True, "requires_execution_authorization": True}],
    }


@router.get("/migrations/{migration_id}/budget")
def migration_budget(request: Request, migration_id: str):
    from app.llm.budget import overview
    state = services(request)[1].get(Migration, migration_id).state
    return overview(state, request.app.state.settings.max_tokens_per_run)


@router.post("/migrations/{migration_id}/budget")
def update_migration_budget(request: Request, migration_id: str, body: BudgetUpdate):
    return services(request)[1].increase_budget(migration_id, body.token_budget, request.app.state.settings.max_tokens_per_run)


@router.get("/fixtures")
def fixtures():
    data, fingerprint = manifest()
    return {
        "items": [
            {"id": key, "approved": value["developer_approved"], "audit": value["audit"]}
            for key, value in data["fixtures"].items()
        ],
        "manifest_sha256": fingerprint,
    }


@router.post("/projects/import/fixture", status_code=201)
def import_fixture(request: Request, body: FixtureImport):
    return services(request)[0].import_fixture(body.fixture_id)


@router.post("/projects/import/zip", status_code=201)
async def upload_zip(request: Request, file: UploadFile = File(...)):
    service, _ = services(request)
    # Read only the configured upload limit + one byte, rather than loading an unbounded body.
    data = await file.read(request.app.state.settings.max_archive_bytes + 1)
    from starlette.concurrency import run_in_threadpool

    return await run_in_threadpool(service.import_zip, file.filename, data)


@router.post("/projects/import/github", status_code=201)
def github_import(request: Request, body: GithubImport):
    return services(request)[0].import_github(body)


@router.get("/projects")
def projects(request: Request, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    items = services(request)[1].list(Project, limit, offset)
    return {"items": items, "limit": limit, "offset": offset}


@router.get("/projects/{project_id}")
def project(request: Request, project_id: str):
    return services(request)[1].get(Project, project_id)


@router.get("/projects/{project_id}/inventory")
def project_inventory(request: Request, project_id: str):
    from app.services.project_storage import project_metadata

    project = services(request)[1].get(Project, project_id)
    return project_metadata(request.app.state.settings, project)


@router.get("/projects/{project_id}/source")
def project_source(request: Request, project_id: str, file: str = Query(min_length=1, max_length=500)):
    from app.tools.tree_sitter_tools import read_source
    from app.services.project_storage import assert_original

    project = services(request)[1].get(Project, project_id)
    assert_original(request.app.state.settings, project)
    try:
        source = read_source(Path(project.path), file)
        if "\x00" in source:
            raise UnicodeError("Binary asset")
    except (SyntaxError, UnicodeError):
        return {"file": file, "source": None, "binary": True, "version": "original"}
    return {"file": file, "source": source, "binary": False, "version": "original"}


@router.get("/projects/{project_id}/download")
def download_original(request: Request, project_id: str):
    from app.services.project_storage import original_archive

    project = services(request)[1].get(Project, project_id)
    return Response(original_archive(request.app.state.settings, project), media_type="application/zip",
                    headers={"Content-Disposition": 'attachment; filename="original-project.zip"'})


@router.post("/migrations", status_code=201)
def create_migration(request: Request, body: MigrationCreate):
    return services(request)[0].create(body)


@router.get("/migrations")
def migrations(
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    summary: bool = False,
):
    items = services(request)[1].list(Migration, limit, offset)
    if summary:
        fields = {
            "configuration",
            "completed_tasks",
            "failed_tasks",
            "token_usage",
            "execution_time",
            "iteration_count",
            "migration_plan",
            "runner_name",
            "source_version",
            "target_version",
        }
        items = [
            {
                "id": item.id,
                "project_id": item.project_id,
                "status": item.status,
                "created_at": item.created_at,
                "state": {key: value for key, value in item.state.items() if key in fields},
            }
            for item in items
        ]
    return {"items": items, "limit": limit, "offset": offset}


@router.get("/migrations/{migration_id}")
def migration(request: Request, migration_id: str):
    return services(request)[1].get(Migration, migration_id)


@router.get("/migrations/{migration_id}/progress")
def migration_progress(request: Request, migration_id: str):
    return services(request)[0].progress(migration_id)


@router.get("/migrations/{migration_id}/files")
def workspace_files(request: Request, migration_id: str):
    return services(request)[0].workspace_files(migration_id)


@router.post("/migrations/{migration_id}/fork-static", status_code=202)
def fork_static(request: Request, migration_id: str):
    return services(request)[0].fork_static(migration_id)


@router.get("/migrations/{migration_id}/test-profile")
def test_profile(request: Request, migration_id: str):
    from app.tools.static_migration import classify_tests

    item = services(request)[1].get(Migration, migration_id)
    return classify_tests(Path(item.state["repository_path"]))


@router.get("/migrations/{migration_id}/file")
def workspace_file(request: Request, migration_id: str, file: str = Query(min_length=1, max_length=500)):
    return services(request)[0].file_pair(migration_id, file)


@router.get("/migrations/{migration_id}/source")
def migration_source(request: Request, migration_id: str, file: str = Query(min_length=1, max_length=500)):
    from app.tools.tree_sitter_tools import read_source

    _, store = services(request)
    item = store.get(Migration, migration_id)
    project = store.get(Project, item.project_id)
    return {"file": file, "source": read_source(Path(project.path), file), "version": "original"}


@router.get("/migrations/{migration_id}/review")
def review_candidate(request: Request, migration_id: str):
    from app.testing.developer_review import inspect_content

    item = services(request)[1].get(Migration, migration_id)
    return {
        "migration_id": item.id,
        "project_id": item.project_id,
        "status": item.status,
        "candidate": inspect_content(item.state["repository_path"]),
        "approval": "Interactive developer CLI only; no HTTP grant endpoint",
        "sandbox": False,
    }


@router.post("/migrations/{migration_id}/review/prepare")
def prepare_code_review(request: Request, migration_id: str):
    from app.testing.developer_review import prepare_review

    _, store = services(request)
    item = store.get(Migration, migration_id)
    if item.status not in {"created", "awaiting_code_review", "blocked", "paused", "cancelled", "incomplete", "human_review_required"}:
        raise ValueError("Wait for a safe stopped workflow boundary before preparing a review")
    project = store.get(Project, item.project_id)
    original = not item.state.get("fixture_authorization")
    root = Path(project.path if original else item.state["repository_path"])
    return prepare_review(request.app.state.settings, project, root, None if original else item)


@router.post("/migrations/{migration_id}/start", status_code=202)
def start(request: Request, migration_id: str):
    return services(request)[0].action(migration_id, "start")


@router.post("/migrations/{migration_id}/approve", status_code=202)
def approve(request: Request, migration_id: str, body: Approval):
    service, store = services(request)
    state = store.get(Migration, migration_id).state
    if not body.approved:
        return service.action(migration_id, "cancel")
    excluded = set(body.excluded_tasks)
    tasks = state.get("migration_plan", [])
    if not excluded.issubset({task["id"] for task in tasks}):
        raise ValueError("Unknown excluded task")
    if (
        any(task["human_review"] and task["id"] not in excluded for task in tasks)
        and not body.acknowledge_risks
    ):
        raise ValueError("Acknowledge semantic risks before approval")
    if any(task["id"] not in excluded and excluded.intersection(task["dependencies"]) for task in tasks):
        raise ValueError("Task depends on excluded task")
    return service.action(migration_id, "approve", body.model_dump())


@router.post("/migrations/{migration_id}/pause", status_code=202)
def pause(request: Request, migration_id: str):
    return services(request)[0].action(migration_id, "pause")


@router.post("/migrations/{migration_id}/resume", status_code=202)
def resume(request: Request, migration_id: str):
    return services(request)[0].action(migration_id, "resume")


@router.post("/migrations/{migration_id}/cancel", status_code=202)
def cancel(request: Request, migration_id: str):
    return services(request)[0].action(migration_id, "cancel")


@router.post("/migrations/{migration_id}/retry", status_code=202)
def retry(request: Request, migration_id: str):
    return services(request)[0].action(migration_id, "retry")


@router.get("/migrations/{migration_id}/events")
async def events(request: Request, migration_id: str, after: int = Query(0, ge=0), stream: bool = False):
    _, store = services(request)
    store.get(Migration, migration_id)
    if not stream:
        return store.events(migration_id, after)

    async def generate():
        cursor = after
        while not await request.is_disconnected():
            records = store.events(migration_id, cursor)
            for event in records:
                cursor = event.id
                yield f"id: {cursor}\ndata: {json.dumps(jsonable_encoder(event))}\n\n"
            yield ": heartbeat\n\n"
            await asyncio.sleep(1)

    return StreamingResponse(
        generate(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )


@router.get("/migrations/{migration_id}/download")
def download(request: Request, migration_id: str):
    return Response(
        services(request)[0].export(migration_id),
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="' + services(request)[0].export_filename(migration_id) + '"'},
    )


@router.get("/migrations/{migration_id}/report")
def report(request: Request, migration_id: str, format: str = "json"):
    service, store = services(request)
    if format == "pdf":
        from app.services.report_pdf import generate

        return Response(generate(request.app.state.settings, store, migration_id), media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="migration-{migration_id}.pdf"',
                                 "Cache-Control": "no-store"})
    if format != "json":
        raise ValueError("Report format must be json or pdf")
    return service.report(migration_id)


@router.get("/migrations/{migration_id}/artifacts/{kind}")
def migration_artifact(request: Request, migration_id: str, kind: str):
    service, store = services(request)
    item = store.get(Migration, migration_id)
    if kind == "tests":
        content = {"baseline": item.state.get("baseline_results"), "observations": item.state.get("test_results", []),
                   "global": (item.state.get("final_report") or {}).get("global_tests"),
                   "gui": "not_executed", "manual": "not_executed"}
    elif kind == "traces":
        records, cursor = [], 0
        while batch := store.events(migration_id, cursor):
            records.extend(jsonable_encoder(event) for event in batch)
            cursor = batch[-1].id
        content = records
    elif kind == "diff":
        from app.tools.git_tools import diff

        if item.status in {"queued", "running", "analyzing", "pause_requested", "cancel_requested"}:
            raise ValueError("Wait for a stopped worker boundary before exporting a consistent Git diff")
        return Response(diff(Path(item.state["repository_path"]), item.state["initial_checkpoint"]),
                        media_type="text/plain", headers={"Content-Disposition": 'attachment; filename="migration.patch"'})
    else:
        raise LookupError("Unknown artifact")
    from app.core.security import public_payload

    return Response(json.dumps(public_payload(content), ensure_ascii=False, indent=2), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="{kind}.json"'})


@router.get("/migrations/{migration_id}/{section}")
def migration_section(request: Request, migration_id: str, section: str):
    state = services(request)[1].get(Migration, migration_id).state
    sections = {
        "analysis": "analysis_report",
        "plan": "migration_plan",
        "agents": "agent_decisions",
        "diff": "code_changes",
        "tests": "test_results",
        "static-checks": "static_checks",
    }
    if section == "metrics":
        return {
            **(state.get("analysis_report") or {}).get("metrics", {}),
            "tokens": state.get("token_usage", 0),
            "iterations": state.get("iteration_count", 0),
            "duration": state.get("execution_time", 0),
            "coverage": None,
        }
    if section not in sections:
        raise LookupError("Unknown migration section")
    return state.get(sections[section])


@router.post("/experiments", status_code=201)
def experiment_create(request: Request, body: ExperimentCreate):
    return services(request)[0].experiment(body)


@router.get("/research/campaigns")
def recorded_campaigns():
    root = Path(__file__).resolve().parents[3]
    campaigns = []
    for name, relative in [
        ("Initiale — moteur historique", "experiments/local_summary.json"),
        ("Répétée — moteur figé d6a7521", "experiments/reliability-v2/summary.json"),
    ]:
        path = root / relative
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            campaigns.append(
                {
                    "name": name,
                    "source": relative,
                    "observations": data["observations"],
                    "unexecuted": data.get("unexecuted", 0),
                    "planned": data.get("planned", 25),
                    "configurations": data["configurations"],
                    "denominators": data.get("denominators", {}),
                    "historical_engine": True,
                }
            )
    return {
        "items": campaigns,
        "notice": "Historical recorded studies; product audit changes are not mixed into the frozen campaign. Unknown counters remain unknown.",
    }


@router.get("/experiments")
def experiments(request: Request, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    return {"items": services(request)[1].list(Experiment, limit, offset), "limit": limit, "offset": offset}


@router.get("/experiments/{experiment_id}")
def experiment(request: Request, experiment_id: str):
    _, store = services(request)
    item = store.get(Experiment, experiment_id)
    return {"experiment": item, "runs": [store.get(Migration, key) for key in item.migration_ids]}
