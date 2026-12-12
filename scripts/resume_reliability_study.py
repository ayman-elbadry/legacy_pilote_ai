"""Continue only never-executed scheduled trials after quota reset, preserving every old outcome."""

import argparse
import hashlib
import json
import sys
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
from scripts.run_trusted_migration import run
from scripts.analyze_root_causes import classify
from app.core.config import Settings
from app.testing.trust import manifest
from scripts.campaign_state import atomic_json, quota_probe


def main(approve):
    if not approve:
        raise SystemExit("Developer fixture-plan review approval flag required")
    target = Path(
        os.environ.get("LEGACYPILOT_STUDY_PATH", str(ROOT / "experiments/reliability-v2/study.json"))
    )
    study = json.loads(target.read_text(encoding="utf-8"))
    cfg = Settings()
    assert manifest()[1] == study["manifest_sha256"]
    assert all(
        hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest
        for name, digest in study["source_files_sha256"].items()
    ), "Use the frozen engine snapshot; do not mix code versions"
    assert cfg.llm_model == study["model"] and cfg.llm_provider == study["provider"]
    assert all(getattr(cfg, key) == value for key, value in study["settings"].items()), (
        "Protocol settings differ"
    )
    state_path = target.with_name("resume_state.json")
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    state["resume_command"] = (
        r".\.venv\Scripts\python.exe scripts/resume_frozen_campaign.py --approve-reviewed-plans"
        if os.environ.get("LEGACYPILOT_STUDY_PATH")
        else r".\.venv\Scripts\python.exe scripts/resume_reliability_study.py --approve-reviewed-plans"
    )
    if state.get("next_check_not_before") and datetime.fromisoformat(
        state["next_check_not_before"]
    ) > datetime.now(timezone.utc):
        print("Quota wait until", state["next_check_not_before"], "; no API request or new trial made")
        return
    if not study["unexecuted"]:
        atomic_json(state_path, {"status": "complete", "observations": len(study["runs"])})
        return
    probe = quota_probe(cfg)
    study.setdefault("quota_diagnostics", []).append(probe)
    atomic_json(target, study)
    if not probe["available"]:
        state.update(
            status="quota_wait" if probe.get("http_status") == 429 else "provider_wait",
            last_probe=probe,
            next_check_not_before=probe.get("next_check_not_before"),
            pending_count=len(study["unexecuted"]),
            resume_command=state["resume_command"],
        )
        atomic_json(state_path, state)
        print(
            json.dumps(
                {
                    "status": state["status"],
                    "observed": len(study["runs"]),
                    "unexecuted": len(study["unexecuted"]),
                    "probe": probe,
                }
            )
        )
        return
    study.setdefault("continuations", []).append(
        {"started_at": datetime.now(timezone.utc).isoformat(), "old_observations": len(study["runs"])}
    )
    for rep, fixture, configuration in list(study["unexecuted"]):
        pending = state.get("inflight")
        if pending and pending["trial"] != [rep, fixture, configuration]:
            raise SystemExit(
                "Unexpected in-flight trial; inspect persistent state instead of duplicating work"
            )

        def checkpoint_created(migration_id):
            state.update(
                status="running",
                inflight={"trial": [rep, fixture, configuration], "migration_id": migration_id},
            )
            atomic_json(state_path, state)

        report = run(
            fixture,
            configuration,
            approve=True,
            settings=cfg,
            output_dir=target.parent / "runs",
            run_id=pending["migration_id"] if pending else None,
            on_created=checkpoint_created,
        )
        outcome, causes = classify(report)
        study["runs"].append(
            {
                "repetition": rep,
                "fixture": fixture,
                "configuration": configuration,
                "id": report["migration_id"],
                "report": "runs/" + report["migration_id"] + ".json",
                "outcome": outcome,
                "causes": causes,
            }
        )
        study["unexecuted"].remove([rep, fixture, configuration])
        state.pop("inflight", None)
        state.update(
            status="ready", last_completed=report["migration_id"], pending_count=len(study["unexecuted"])
        )
        atomic_json(target, study)
        atomic_json(state_path, state)
        if report["status"] == "blocked" and any(
            "TPD" in e or "RPD" in e for e in report.get("errors", [])[-1:]
        ):
            study.setdefault("additional_quota_stops", []).append(
                {"id": report["migration_id"], "reason": report["errors"][-1]}
            )
            state["status"] = "quota_wait"
            error = next((e["payload"] for e in reversed(report["events"]) if e["kind"] == "error"), {})
            state["last_error"] = error
            from datetime import timedelta

            state["next_check_not_before"] = (
                datetime.now(timezone.utc) + timedelta(seconds=max(1, error.get("retry_after") or 600))
            ).isoformat()
            atomic_json(state_path, state)
            break
        atomic_json(target, study)
    study["finished_at"] = datetime.now(timezone.utc).isoformat()
    atomic_json(target, study)
    if not study["unexecuted"]:
        state["status"] = "complete"
        atomic_json(state_path, state)
    print("Observed:", len(study["runs"]), "unexecuted:", len(study["unexecuted"]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--approve-reviewed-plans", action="store_true")
    a = p.parse_args()
    main(a.approve_reviewed_plans)
