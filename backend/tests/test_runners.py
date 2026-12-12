import json
import subprocess
from pathlib import Path

import pytest

from app.schemas.domain import MigrationCreate
from app.testing.runners import LocalPythonRunner, RemoteRunner, StaticAnalysisRunner
from conftest import archive


def approved(service, settings, fixture="semantics"):
    settings.test_runner = "local"
    project = service.import_fixture(fixture)
    run = service.create(MigrationCreate(project_id=project.id))
    return run, LocalPythonRunner(settings, run.state["fixture_authorization"])


def test_import_zip_does_not_inherit_fixture_trust(service, settings):
    source = Path(__file__).resolve().parents[2] / "datasets/fixtures/semantics"
    payload = archive({file.name: file.read_bytes() for file in source.glob("*.py")})
    project = service.import_zip("semantics.zip", payload)
    run = service.create(MigrationCreate(project_id=project.id))
    assert run.state["fixture_authorization"] is None
    assert LocalPythonRunner(settings).run(Path(run.state["repository_path"]), "2.7").verdict == "BLOCKED"


def test_real_trusted_baseline_and_regression(service, settings):
    run, runner = approved(service, settings)
    if not runner.available():
        pytest.skip("Two real interpreters required; never simulated")
    root = Path(run.state["repository_path"])
    before = runner.run(root, "2.7")
    assert before.verdict == "PASSED" and before.tests_run == 3
    variants = json.loads(
        (Path(__file__).resolve().parents[2] / "datasets/approved_variants/semantics.json").read_text()
    )
    (root / "semantics.py").write_text(variants["semantics.py"][1], encoding="utf-8")
    after = runner.run(root, "3")
    assert after.verdict == "FAILED" and after.failures == 2
    assert "2.5" in after.stderr
    (root / "semantics.py").write_text(variants["semantics.py"][-1], encoding="utf-8")
    final = runner.run(root, "3")
    assert final.verdict == "PASSED" and final.test_ids == before.test_ids
    assert final.runner == "local" and final.security_limitations


@pytest.mark.parametrize("attack", ["source", "test", "extra", "wrong_root", "manifest"])
def test_local_rejects_changed_or_unapproved_content(service, settings, attack, monkeypatch, tmp_path):
    run, runner = approved(service, settings)
    root = Path(run.state["repository_path"])
    if attack == "source":
        (root / "semantics.py").write_text("import os\nos.system('forbidden')\n")
    if attack == "test":
        (root / "test_semantics.py").write_text("assert True\n")
    if attack == "extra":
        (root / "sitecustomize.py").write_text("raise Exception()\n")
    if attack == "wrong_root":
        root = tmp_path
    if attack == "manifest":
        runner.authorization["manifest_sha256"] = "wrong"
    monkeypatch.setattr(
        "app.testing.runners.subprocess.run", lambda *a, **k: pytest.fail("Rejected code must not execute")
    )
    assert runner.run(root).verdict == "BLOCKED"


def test_local_false_flag_is_not_a_bypass(service, settings, monkeypatch):
    run, runner = approved(service, settings)
    settings.trusted_fixtures_only = False
    monkeypatch.setattr("app.testing.runners.subprocess.run", lambda *a, **k: pytest.fail("Must not execute"))
    assert runner.run(Path(run.state["repository_path"])).verdict == "BLOCKED"


def test_snapshot_is_rechecked_before_execution(service, settings, monkeypatch):
    from app.testing.trust import file_set

    run, runner = approved(service, settings)
    root = Path(run.state["repository_path"])

    def swapped_files(path):
        files = file_set(path)
        files["semantics.py"] = b"import os\nos.system('forbidden')\n"
        return files

    monkeypatch.setattr("app.testing.runners.file_set", swapped_files)
    monkeypatch.setattr(
        "app.testing.runners.discover", lambda cfg: {"3": {"available": True, "path": "python.exe"}}
    )
    monkeypatch.setattr(
        "app.testing.runners.subprocess.run",
        lambda *a, **k: pytest.fail("Changed snapshot must never execute"),
    )
    assert runner.run(root).verdict == "BLOCKED"


def test_missing_interpreter_is_blocked(service, settings, monkeypatch):
    run, runner = approved(service, settings)
    monkeypatch.setattr("app.testing.runners.discover", lambda cfg: {"2.7": {"available": False}})
    assert runner.run(Path(run.state["repository_path"]), "2.7").verdict == "BLOCKED"


def test_timeout_and_environment_policy(service, settings, monkeypatch):
    run, runner = approved(service, settings)
    monkeypatch.setattr(
        "app.testing.runners.discover",
        lambda cfg: {"3": {"available": True, "path": "python.exe", "version": [3, 14, 0]}},
    )

    def timeout(command, **kwargs):
        assert kwargs["shell"] is False and kwargs["timeout"] == settings.test_timeout_seconds
        assert "GROQ_API_KEY" not in kwargs["env"] and "PYTHONPATH" not in kwargs["env"]
        assert "-I" in command and "-S" in command
        raise subprocess.TimeoutExpired(command, settings.test_timeout_seconds)

    monkeypatch.setattr("app.testing.runners.subprocess.run", timeout)
    result = runner.run(Path(run.state["repository_path"]))
    assert result.verdict == "BLOCKED" and "timeout" in result.reason


def test_static_and_remote_never_execute(service, settings, monkeypatch):
    run, _ = approved(service, settings)
    root = Path(run.state["repository_path"])
    monkeypatch.setattr(
        "app.testing.runners.subprocess.run", lambda *a, **k: pytest.fail("No execution allowed")
    )
    result = StaticAnalysisRunner().run(root)
    assert result.verdict == "INCONCLUSIVE" and result.tests_run == 0
    assert RemoteRunner().run(root).verdict == "BLOCKED"
    assert RemoteRunner().describe()["operational"] is False


def test_fixture_api_exposes_explicit_provenance(client):
    response = client.get("/api/v1/fixtures")
    assert len(response.json()["items"]) == 5
    imported = client.post("/api/v1/projects/import/fixture", json={"fixture_id": "semantics"})
    assert imported.status_code == 201 and imported.json()["source"] == "trusted-fixture:semantics"
    run = client.post("/api/v1/migrations", json={"project_id": imported.json()["id"]}).json()
    assert run["state"]["fixture_authorization"]["status"] == "developer_approved"
    assert (
        client.post("/api/v1/projects/import/fixture", json={"fixture_id": "../outside"}).status_code == 422
    )


def test_fissix_reference_uses_no_llm(settings, store, service):
    from app.database.models import Migration
    from app.llm.providers import MockLLMProvider
    from app.workers.worker import process_job
    from conftest import ControlledSandbox

    project = service.import_fixture("calculator")
    run = service.create(MigrationCreate(project_id=project.id, configuration="E"))
    provider = MockLLMProvider([])
    service.action(run.id, "start")
    process_job(settings, store, store.claim(), provider, ControlledSandbox(["PASSED"]))
    service.action(run.id, "approve", {"approved": True, "acknowledge_risks": True})
    process_job(settings, store, store.claim(), provider, ControlledSandbox(["PASSED", "PASSED"]))
    assert store.get(Migration, run.id).status == "completed" and provider.calls == []
