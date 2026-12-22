from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, StrictBool

from app.database.models import Migration, Project
from app.services import desktop_demo as demo

router = APIRouter(prefix="/api/v1")
Side = Literal["original", "migrated"]


class Launch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    side: Side
    action: Literal["app", "business", "gui"]
    confirmed: StrictBool


def context(request, kind, item_id):
    store = request.app.state.store
    migration = store.get(Migration, str(item_id)) if kind == "migrations" else None
    project = store.get(Project, migration.project_id if migration else str(item_id))
    return request.app.state.settings, project, migration


Scope = Literal["migrations", "projects"]


@router.get("/{kind}/{item_id}/desktop-demo")
def overview(request: Request, kind: Scope, item_id: UUID):
    view = demo.describe(*context(request, kind, item_id))
    if view["recorded_id"] and str(item_id) != view["recorded_id"]:
        try:
            request.app.state.store.get(Migration, view["recorded_id"])
        except LookupError:
            view["recorded_id"] = None
    return view


@router.post("/{kind}/{item_id}/desktop-demo", status_code=202)
def launch(request: Request, kind: Scope, item_id: UUID, body: Launch):
    if not body.confirmed or request.client is None or request.client.host not in {"127.0.0.1", "::1"}:
        raise HTTPException(403, "Une confirmation explicite sur le poste local est requise.")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Origine externe refusée.")
    try:
        return demo.start(*context(request, kind, item_id), body.side, body.action)
    except OSError as exc:
        raise HTTPException(409, "Le banc externe audité est indisponible.") from exc


def attachment(data, name):
    mime = {"pdf": "application/pdf", "zip": "application/zip", "png": "image/png",
            "json": "application/json", "log": "text/plain"}.get(name.split(".")[-1])
    return Response(data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{name}"',
                                                     "X-Content-Type-Options": "nosniff"})


@router.get("/{kind}/{item_id}/desktop-demo/{side}/runs/{run_id}/{name}")
def output(request: Request, kind: Scope, item_id: UUID, side: Side, run_id: UUID, name: str):
    settings, project, migration = context(request, kind, item_id)
    if side == "migrated" and migration is None:
        raise HTTPException(404)
    try:
        data = demo.live_file(demo.scope(settings, project, migration, side), run_id, name)
    except FileNotFoundError as exc:
        raise HTTPException(404, "Ce fichier de résultat est indisponible.") from exc
    return attachment(data, name)


@router.get("/migrations/{item_id}/desktop-demo/proofs/{side}/{name}")
def proof(request: Request, item_id: UUID, side: Side, name: str):
    _, _, migration = context(request, "migrations", item_id)
    if migration.id != demo.RECORDED_RUN:
        raise HTTPException(404, "Aucune preuve externe enregistrée pour cette migration.")
    if name in {"project.zip", "report.pdf"}:
        path, sha = (demo.BUNDLE, demo.BUNDLE_SHA) if name == "project.zip" else (demo.PDF, demo.PDF_SHA)
        return attachment(demo.checked_bytes(path, sha), path.name)
    with demo.bundle() as archive:
        if name not in demo.read_evidence(archive, side, "gui")["captures"]:
            raise HTTPException(404)
        data = archive.read(f"evidence/{demo.EVIDENCE[side][1]}/gui/{name}")
    return attachment(data, name)
