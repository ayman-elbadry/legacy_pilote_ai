"""Acceptance regressions: real local execution only of developer-authored test code.

Human grants below are controlled test setup, never approval of an external project.
"""

import io
import json
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from sqlalchemy import select

from app.agents.legacy_analyst import LegacyAnalyst
from app.agents.migration_planner import MigrationPlanner
from app.database.models import Job, Migration
from app.llm.providers import MockLLMProvider
from app.schemas.domain import MigrationCreate, PatchProposal
from app.testing.developer_review import inspect_content, grant_review, authority
from app.testing.runners import LocalPythonRunner
from app.testing.trust import TrustError
from app.tools.patch_tools import apply_proposal
from app.tools.patch_tools import is_test
from app.workers.worker import process_job
from app.workflows.context import WorkflowContext
from conftest import ControlledSandbox, archive, decision


@pytest.mark.parametrize("name", ["test/helper.py", "Tests/helper.py", "pkg/behavior_test.py"])
def test_test_helpers_are_protected(name):
    assert is_test(name)


@pytest.mark.parametrize("name", [".", "directory/.", "bad?.py", "bad*.py", "folder/bad|.py"])
def test_invalid_windows_archive_names_return_actionable_error(client, name):
    response = client.post(
        "/api/v1/projects/import/zip", files={"file": ("invalid.zip", archive({name: "bad"}))}
    )
    assert response.status_code == 400
    assert "detail" in response.json()


def test_conflicting_archive_paths_do_not_return_server_error(client):
    response = client.post(
        "/api/v1/projects/import/zip",
        files={"file": ("invalid.zip", archive({"a": "file", "a/b.py": "value = 1"}))},
    )
    assert response.status_code == 400


def test_atomic_enqueue_prevents_concurrent_double_start(service, store, make_migration):
    migration = make_migration()
    barrier = threading.Barrier(2)
    original = store.enqueue

    def raced(*args, **kwargs):
        barrier.wait(timeout=10)
        return original(*args, **kwargs)

    store.enqueue = raced

    def start():
        try:
            return service.action(migration.id, "start").status
        except ValueError:
            return "rejected"

    with ThreadPoolExecutor(2) as executor:
        results = list(executor.map(lambda _: start(), range(2)))
    assert sorted(results) == ["queued", "rejected"]
    with store.sessions() as session:
        assert len(list(session.scalars(select(Job)))) == 1


@pytest.mark.parametrize("files", [{".env": "SECRET=value"}, {"app.py": "KEY='gsk_" + "a" * 40 + "'"}])
def test_private_imports_are_refused_without_echo(client, files):
    response = client.post("/api/v1/projects/import/zip", files={"file": ("private.zip", archive(files))})
    assert response.status_code == 400
    assert "gsk_" not in response.text


def test_source_cache_invalidates_after_change(settings, store, make_migration):
    migration = make_migration("value = 1\n")
    context = WorkflowContext(settings, store, migration.id, MockLLMProvider([]), ControlledSandbox([]))
    agent = LegacyAnalyst(context)
    assert "1" in agent.tool("read_source_file", file="app.py")
    (context.root / "app.py").write_text("value = 2\n")
    assert "2" in agent.tool("read_source_file", file="app.py")


def test_multifile_encoding_error_does_not_write_first_file(tmp_path):
    (tmp_path / "a.py").write_bytes(b"value = 1\n")
    (tmp_path / "b.py").write_bytes(b"# coding: latin-1\nvalue = 1\n")
    proposal = PatchProposal.model_validate(
        {
            "summary": "encoding test",
            "edits": [
                {"file": "a.py", "old": "value = 1", "new": "value = 2"},
                {"file": "b.py", "old": "value = 1", "new": "value = '\U0001f600'"},
            ],
        }
    )
    with pytest.raises(UnicodeError):
        apply_proposal(tmp_path, proposal, ["a.py", "b.py"])
    assert (tmp_path / "a.py").read_bytes() == b"value = 1\n"


def test_planner_sorts_valid_dependencies(settings, store, make_migration):
    migration = make_migration()
    provider = MockLLMProvider(
        [
            decision(
                tasks=[
                    {"id": "second", "description": "second", "files": ["app.py"], "dependencies": ["first"]},
                    {"id": "first", "description": "first", "files": ["app.py"]},
                ]
            )
        ]
    )
    ctx = WorkflowContext(settings, store, migration.id, provider, ControlledSandbox([]))
    state = {**migration.state, "analysis_report": {"inventory": [{"file": "app.py"}], "issues": []}}
    assert [t["id"] for t in MigrationPlanner(ctx).run(state)["migration_plan"]] == ["first", "second"]


def test_unknown_zip_has_static_inventory_without_provider(settings, store, service):
    settings.test_runner = "local"
    project = service.import_zip("external.zip", archive({"app.py": "print 1\n"}))
    migration = service.create(MigrationCreate(project_id=project.id))
    service.action(migration.id, "start")
    provider = MockLLMProvider([])
    process_job(settings, store, store.claim(), provider)
    result = store.get(Migration, migration.id)
    assert result.status == "awaiting_code_review" and not provider.calls
    assert result.state["blocked_reason"]["execution_started"] is False
    assert result.state["analysis_report"]["metrics"]["python_files"] == 1
    assert "HUMAN_REVIEW_REQUIRED" in result.state["final_report"]["reason"]


def test_tampered_review_registry_cannot_authorize_execution(settings, store, service):
    project = service.import_zip("review-test.zip", archive({"app.py": "value = 1\n"}))
    root = Path(project.path)
    grant_review(settings, project, root, inspect_content(root), "unit-test developer")
    path = authority(settings) / (project.id + ".json")
    record = json.loads(path.read_text())
    record["record"]["origin_sha256"] = "forged"
    path.write_text(json.dumps(record))
    with pytest.raises(TrustError, match="signature"):
        service.create(MigrationCreate(project_id=project.id))


def test_flagged_execution_requires_isolation(settings, service):
    project = service.import_zip("danger.zip", archive({"app.py": "import subprocess\n"}))
    root = Path(project.path)
    with pytest.raises(TrustError, match="isolation|isolated"):
        grant_review(settings, project, root, inspect_content(root), "unit-test developer")


def test_real_thirty_module_execution_review_resume_and_export(settings, store, service):
    """No LLM here: actual Fissix, Py2/Py3, queue, LangGraph, Git and ZIP export."""
    settings.test_runner = "local"
    if not LocalPythonRunner(settings).available():
        pytest.skip("Real Python 2.7 and Python 3 interpreters required")
    files = {"business/__init__.py": ""}
    for n in range(30):
        dependency = "from . import m%02d\n" % (n - 1) if n else ""
        files["business/m%02d.py" % n] = (
            dependency + "class Counter(object):\n    def total(self, n):\n        return sum(xrange(n))\n"
        )
    files["test_business.py"] = (
        "import unittest\nfrom business import "
        + ", ".join("m%02d" % n for n in range(30))
        + "\n\nclass BusinessTests(unittest.TestCase):\n"
        + "".join(
            "    def test_%02d(self):\n        self.assertEqual(m%02d.Counter().total(4), 6)\n" % (n, n)
            for n in range(30)
        )
    )
    project = service.import_zip("developer-authored-medium.zip", archive(files))
    original = Path(project.path)
    grant_review(
        settings,
        project,
        original,
        inspect_content(original),
        "unit-test developer: all literal sources reviewed",
    )
    migration = service.create(MigrationCreate(project_id=project.id, configuration="E"))
    service.action(migration.id, "start")
    process_job(settings, store, store.claim(), MockLLMProvider([]))
    initial = store.get(Migration, migration.id)
    assert initial.status == "awaiting_approval" and initial.state["baseline_results"]["tests_run"] == 30
    service.action(migration.id, "approve", {"approved": True, "acknowledge_risks": True})
    process_job(settings, store, store.claim(), MockLLMProvider([]))
    waiting = store.get(Migration, migration.id)
    assert waiting.status == "awaiting_code_review"
    workspace = Path(waiting.state["repository_path"])
    with pytest.raises(TrustError, match="HUMAN_REVIEW_REQUIRED"):
        service.action(migration.id, "resume")
    for name, source in files.items():
        assert (original / name).read_text() == source
        assert (workspace / name).read_text() == source.replace("xrange", "range")
    grant_review(
        settings,
        project,
        workspace,
        inspect_content(workspace),
        "unit-test developer: exact known Fissix variant reviewed",
    )
    service.action(migration.id, "resume")
    process_job(settings, store, store.claim(), MockLLMProvider([]))
    final = store.get(Migration, migration.id)
    assert final.status == "completed"
    assert final.state["final_report"]["global_tests"]["tests_run"] == 30
    assert final.state["final_report"]["verdict"] == "PASSED"
    assert final.state["iteration_count"] == 1
    with zipfile.ZipFile(io.BytesIO(service.export(migration.id))) as bundle:
        assert b"range(n)" in bundle.read("project/business/m29.py")
        assert "report.json" in bundle.namelist()
