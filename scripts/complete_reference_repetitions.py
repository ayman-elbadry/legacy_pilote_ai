"""Finish only zero-LLM E runs after an observed daily provider quota stop."""

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_trusted_migration import run


def main():
    target = ROOT / "experiments/reliability-v2/study.json"
    study = json.loads(target.read_text(encoding="utf-8"))
    assert study.get("quota_stop"), "No quota stop recorded"
    assert all(
        hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest
        for name, digest in study["source_files_sha256"].items()
    ), "Engine changed; do not silently mix protocols"
    study["llm_stopped_at"] = study["finished_at"]
    pending = list(study["unexecuted"])
    for rep, fixture, configuration in pending:
        if configuration != "E":
            continue
        report = run(fixture, "E", approve=True, output_dir=target.parent / "runs")
        assert report["tokens"] == 0 and not any(
            e["kind"] == "llm" or e["agent"] == "provider" for e in report["events"]
        )
        outcome = "success" if report["final"]["verdict"] == "PASSED" else "functional_failure"
        study["runs"].append(
            {
                "repetition": rep,
                "fixture": fixture,
                "configuration": "E",
                "id": report["migration_id"],
                "report": "runs/" + report["migration_id"] + ".json",
                "outcome": outcome,
                "causes": [] if outcome == "success" else ["functional_regression_observed"],
            }
        )
        study["unexecuted"].remove([rep, fixture, configuration])
        study["supplement_note"] = (
            "After the daily Groq stop, only the remaining zero-LLM E controls were completed. Model conditions remain unexecuted; no quota bypass."
        )
        target.write_text(json.dumps(study, ensure_ascii=False, indent=2), encoding="utf-8")
    study["finished_at"] = datetime.now(timezone.utc).isoformat()
    target.write_text(json.dumps(study, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Actual observations:", len(study["runs"]), "Unexecuted:", len(study["unexecuted"]))


if __name__ == "__main__":
    main()
