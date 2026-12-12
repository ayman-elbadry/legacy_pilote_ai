"""Quota handling must preserve scheduled experiments without calling the runner."""

import importlib.util
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace


def load_resume(monkeypatch, tmp_path):
    root = Path(__file__).resolve().parents[2]
    monkeypatch.syspath_prepend(str(root))
    spec = importlib.util.spec_from_file_location(
        "resume_study_test", root / "scripts/resume_reliability_study.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    directory = tmp_path / "experiments/reliability-v2"
    directory.mkdir(parents=True)
    study = {
        "manifest_sha256": "fixture-test-manifest",
        "source_files_sha256": {},
        "model": "test-model",
        "provider": "test-provider",
        "settings": {},
        "runs": [{"id": "prior-result", "outcome": "functional_failure"}],
        "unexecuted": [[2, "semantics", "C"]],
    }
    (directory / "study.json").write_text(json.dumps(study), encoding="utf-8")
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(
        module, "Settings", lambda: SimpleNamespace(llm_model="test-model", llm_provider="test-provider")
    )
    monkeypatch.setattr(module, "manifest", lambda: ({}, "fixture-test-manifest"))

    def forbidden(*args, **kwargs):
        raise AssertionError("No migration may start while quota is unavailable")

    monkeypatch.setattr(module, "run", forbidden)
    return module, directory, study


def test_quota_probe_preserves_trials_and_retry_deadline(monkeypatch, tmp_path):
    module, directory, original = load_resume(monkeypatch, tmp_path)
    deadline = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    monkeypatch.setattr(
        module,
        "quota_probe",
        lambda cfg: {
            "available": False,
            "http_status": 429,
            "quota_category": "TPD",
            "next_check_not_before": deadline,
        },
    )
    module.main(True)
    saved = json.loads((directory / "study.json").read_text())
    state = json.loads((directory / "resume_state.json").read_text())
    assert saved["runs"] == original["runs"]
    assert saved["unexecuted"] == original["unexecuted"]
    assert len(saved["quota_diagnostics"]) == 1
    assert state["status"] == "quota_wait" and state["pending_count"] == 1
    assert state["next_check_not_before"] == deadline


def test_persistent_deadline_avoids_provider_request(monkeypatch, tmp_path):
    module, directory, original = load_resume(monkeypatch, tmp_path)
    (directory / "resume_state.json").write_text(
        json.dumps(
            {
                "status": "quota_wait",
                "next_check_not_before": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
            }
        )
    )

    def forbidden_probe(cfg):
        raise AssertionError("Must honor the stored provider delay")

    monkeypatch.setattr(module, "quota_probe", forbidden_probe)
    module.main(True)
    assert json.loads((directory / "study.json").read_text()) == original
