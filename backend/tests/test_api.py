import io
import zipfile

from app.database.models import Migration
from app.schemas.domain import MigrationCreate
from conftest import archive


def import_project(client):
    response = client.post(
        "/api/v1/projects/import/zip",
        files={"file": ("project.zip", archive({"app.py": "print 1\n"}), "application/zip")},
    )
    assert response.status_code == 201
    return response.json()


def test_health_settings_and_empty_lists(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "groq_api_key" not in client.get("/api/v1/settings").text
    assert client.get("/api/v1/projects").json()["items"] == []
    assert client.get("/api/v1/migrations").json()["items"] == []


def test_lightweight_list_preserves_full_detail_evidence(client):
    project = import_project(client)
    migration = client.post("/api/v1/migrations", json={"project_id": project["id"]}).json()
    store = client.app.state.store
    saved = store.get(Migration, migration["id"])
    saved.state["analysis_report"] = {"large_evidence": "x" * 100000}
    store.save_state(saved.id, saved.state, saved.status)
    full = client.get("/api/v1/migrations")
    brief = client.get("/api/v1/migrations?summary=true")
    row = brief.json()["items"][0]
    assert row["id"] == saved.id and row["state"]["configuration"] == "C"
    assert len(brief.content) < len(full.content) / 4
    assert (
        client.get("/api/v1/migrations/" + saved.id).json()["state"]["analysis_report"]
        == saved.state["analysis_report"]
    )


def test_import_create_start_and_cancel(client):
    project = import_project(client)
    assert client.get("/api/v1/projects/" + project["id"]).status_code == 200
    response = client.post("/api/v1/migrations", json={"project_id": project["id"]})
    assert response.status_code == 201
    migration = response.json()
    path = "/api/v1/migrations/" + migration["id"]
    assert client.get(path).json()["status"] == "created"
    assert client.post(path + "/start").status_code == 202
    assert client.post(path + "/start").status_code == 409
    assert client.get(path + "/events").json()[0]["kind"] == "start"
    assert client.post(path + "/cancel").status_code == 202
    assert client.get(path).json()["status"] == "cancelled"


def test_reject_invalid_imports_and_parameters(client):
    assert (
        client.post("/api/v1/projects/import/zip", files={"file": ("bad.zip", b"not a zip")}).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/projects/import/zip", files={"file": ("bad.zip", archive({"../escape": "bad"}))}
        ).status_code
        == 400
    )
    assert (
        client.post("/api/v1/projects/import/github", json={"url": "http://localhost/private"}).status_code
        == 400
    )
    assert client.get("/api/v1/migrations?limit=0").status_code == 422
    assert client.get("/api/v1/projects/missing").status_code == 404
    assert client.post("/api/v1/migrations", json={"project_id": "missing"}).status_code == 404
    project = import_project(client)
    assert (
        client.post("/api/v1/migrations", json={"project_id": project["id"], "max_attempts": 0}).status_code
        == 422
    )


def test_reports_sections_and_export(client):
    project = import_project(client)
    migration = client.post("/api/v1/migrations", json={"project_id": project["id"]}).json()
    path = "/api/v1/migrations/" + migration["id"]
    assert client.get(path + "/download").status_code == 409
    assert client.post(path + "/cancel").status_code == 202
    assert client.get(path + "/report").json()["status"] == "cancelled"
    assert client.get(path + "/report?format=pdf").content.startswith(b"%PDF")
    assert client.get(path + "/report?format=invalid").status_code == 409
    for section in ["analysis", "plan", "agents", "diff", "tests", "metrics"]:
        assert client.get(path + "/" + section).status_code == 200
    assert client.get(path + "/unknown").status_code == 404
    response = client.get(path + "/download")
    with zipfile.ZipFile(io.BytesIO(response.content)) as bundle:
        assert "project/app.py" in bundle.namelist()
        assert "report.json" in bundle.namelist()
        assert not any(".git/" in name for name in bundle.namelist())


def test_api_token(settings):
    from fastapi.testclient import TestClient
    from app.main import create_app

    settings.api_token = "test-platform-token"
    with TestClient(create_app(settings)) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/api/v1/projects").status_code == 401
        assert (
            client.get(
                "/api/v1/projects", headers={"Authorization": "Bearer test-platform-token"}
            ).status_code
            == 200
        )


def test_approval_rules_and_plan_exclusion(client):
    project = import_project(client)
    migration = client.post("/api/v1/migrations", json={"project_id": project["id"]}).json()
    store = client.app.state.store
    state = migration["state"]
    state["migration_plan"] = [
        {"id": "risk", "human_review": True, "dependencies": []},
        {"id": "second", "human_review": False, "dependencies": ["risk"]},
    ]
    store.save_state(migration["id"], state, "awaiting_approval")
    path = "/api/v1/migrations/" + migration["id"] + "/approve"
    assert client.post(path, json={"approved": True}).status_code == 409
    assert client.post(path, json={"approved": True, "excluded_tasks": ["unknown"]}).status_code == 409
    assert client.post(path, json={"approved": True, "excluded_tasks": ["risk"]}).status_code == 409
    assert client.post(path, json={"approved": True, "acknowledge_risks": True}).status_code == 202


def test_experiment_creates_five_reviewable_runs(client):
    project = import_project(client)
    response = client.post(
        "/api/v1/experiments", json={"name": "Measured protocol", "project_ids": [project["id"]]}
    )
    assert response.status_code == 201
    experiment = response.json()
    assert len(experiment["migration_ids"]) == 5
    assert client.get("/api/v1/experiments").json()["items"]
    runs = client.get("/api/v1/experiments/" + experiment["id"]).json()["runs"]
    assert {run["state"]["configuration"] for run in runs} == set("ABCDE")
    assert all(run["status"] == "queued" for run in runs)


def test_repository_queue_and_memory(service, store):
    project = service.import_zip("p.zip", archive({"app.py": "value = 1\n"}))
    migration = service.create(MigrationCreate(project_id=project.id))
    service.action(migration.id, "start")
    job = store.claim()
    assert job.migration_id == migration.id
    assert store.claim() is None
    store.remember(migration.id, "analyst", {"fact": "one"})
    assert store.recall(migration.id, "analyst") == [{"fact": "one"}]
    store.set_status(migration.id, "pause_requested")
    store.save_state(migration.id, migration.state, "running")
    assert store.get(Migration, migration.id).status == "pause_requested"
