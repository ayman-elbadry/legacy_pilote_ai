import hashlib
import json

import pypdfium2
import pytest

from app.services.report_evidence import diff_sections, test_counts as counts, verified_external
from app.services.report_pdf import generate


def text_of(raw):
    with pypdfium2.PdfDocument(raw) as document:
        return "\n".join(page.get_textpage().get_text_bounded() for page in document)


def test_cancel_creates_pdf_and_rebuild_needs_no_workspace_or_agent(settings, store, service, make_migration):
    migration = make_migration()
    service.action(migration.id, "cancel")
    folder = settings.data_dir / "migrations" / migration.id
    assert (folder / "report/migration.pdf").is_file()
    assert (folder / "report/migration.patch").is_file()
    (folder / "workspace").rename(folder / "archived-workspace")
    events = [row.id for row in store.events(migration.id)]
    result = text_of(generate(settings, store, migration.id))
    assert migration.id in result and "Annulée" in result
    assert "Verdict final en attente" in result
    assert events == [row.id for row in store.events(migration.id)]


@pytest.mark.parametrize("status,verdict", [("completed","PASSED"), ("incomplete","INCONCLUSIVE"),
                                           ("error","FAILED"), ("blocked",None)])
def test_statuses_and_nested_payloads(settings, store, make_migration, status, verdict):
    run = make_migration()
    state = {**run.state, "objectives": '{ "internal_marker": "private structures" }',
             "final_report": {"verdict": verdict, "diff": "", "global_tests": None},
             "test_results": [{"task":"t1","attempt":1,"tests_run":3,"failures":1,"errors":0,
                               "stdout":'LEGACYPILOT_RESULT={"internal_marker": 4}'}]}
    store.save_state(run.id, state, status)
    text = text_of(generate(settings, store, run.id))
    assert "internal_marker" not in text and "LEGACYPILOT_RESULT" not in text
    assert "Limites et verdict" in text and (verdict or "Verdict final en attente") in text


def test_counts_preserve_unknown_skips_and_missing_runs():
    assert counts(None) == [None] * 5
    assert counts({"tests_run":0}) == [0,None,None,None,None]
    assert counts({"tests_run":8, "failures":1, "errors":2, "skipped":1}) == [8,4,1,2,1]
    assert counts({"checks":24,"passed":24}) == [24,24,None,None,None]
    assert counts({"tests_run":8,"errors":1,"failures":0})[1] is None


def test_external_attachment_requires_run_and_hash(settings):
    root = settings.data_dir.parent / "reports"
    root.mkdir()
    file = root / "receipt.json"
    file.write_text(json.dumps({"migration_id":"first", "gui_final":{"checks":7,"passed":7}}))
    event = {"report":str(file),"evidence_sha256":hashlib.sha256(file.read_bytes()).hexdigest()}
    assert verified_external(settings, "first", event)["gui_final"]["passed"] == 7
    assert verified_external(settings, "second", event) == {}
    file.write_text("{}")
    assert verified_external(settings, "first", event) == {}


def test_diff_excerpts_separate_unrelated_changes_and_decode_git_paths():
    path = r'"b/caf\303\251.py"'
    patch = f"diff --git a/x {path}\n--- a/x\n+++ {path}\n@@ -1,3 +1,3 @@\n-a\n+b\n same\n-c\n+d\n"
    assert diff_sections(patch) == {"café.py":[["-a","+b"],["-c","+d"]]}
