import asyncio
import io
import json
from pathlib import Path

from fastapi import APIRouter, File, Query, Request, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.responses import Response, StreamingResponse

from app.database.models import Experiment, Migration, Project
from app.schemas.domain import Approval, ExperimentCreate, GithubImport, MigrationCreate, FixtureImport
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
    }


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
        headers={"Content-Disposition": f'attachment; filename="legacypilot-{migration_id}.zip"'},
    )


@router.get("/migrations/{migration_id}/report")
def report(request: Request, migration_id: str, format: str = "json"):
    data = services(request)[0].report(migration_id)
    if format == "pdf":
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
        from xml.sax.saxutils import escape

        output = io.BytesIO()
        styles = getSampleStyleSheet()
        content = [Paragraph("LegacyPilot AI — Rapport de migration", styles["Title"]), Spacer(1, 20)]
        for key in ["migration_id", "status", "final", "baseline", "tokens", "execution_time", "errors"]:
            content.append(
                Paragraph(
                    escape(f"{key}: {json.dumps(data.get(key), ensure_ascii=False)}"), styles["BodyText"]
                )
            )
            content.append(Spacer(1, 12))
        SimpleDocTemplate(output).build(content)
        return Response(output.getvalue(), media_type="application/pdf")
    if format != "json":
        raise ValueError("Report format must be json or pdf")
    return data


@router.get("/migrations/{migration_id}/{section}")
def migration_section(request: Request, migration_id: str, section: str):
    state = services(request)[1].get(Migration, migration_id).state
    sections = {
        "analysis": "analysis_report",
        "plan": "migration_plan",
        "agents": "agent_decisions",
        "diff": "code_changes",
        "tests": "test_results",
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
