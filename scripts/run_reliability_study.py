"""Three randomized complete blocks of actual trusted-fixture A/B/C/D/E runs.

Never overwrite original results; stop only for observed daily quota constraints.
"""

import argparse
import hashlib
import json
import random
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_trusted_migration import run
from scripts.analyze_root_causes import classify

sys.path.insert(0, str(ROOT / "backend"))
from app.core.config import Settings
from app.testing.trust import manifest


def main(approve):
    if not approve:
        raise SystemExit("Explicit developer review approval flag required")
    cfg = Settings().prepare()
    directory = ROOT / "experiments/reliability-v2"
    directory.mkdir(exist_ok=True)
    target = directory / "study.json"
    if target.exists():
        raise SystemExit("Study already exists; never overwrite observations")
    protocol = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "repetitions_planned": 3,
        "seed": 2611,
        "source_head": subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip(),
        "source_files_sha256": {
            p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted((ROOT / "backend/app").rglob("*.py"))
        },
        "manifest_sha256": manifest()[1],
        "model": cfg.llm_model,
        "provider": cfg.llm_provider,
        "settings": {
            k: getattr(cfg, k)
            for k in [
                "llm_temperature",
                "max_tokens_per_run",
                "max_run_seconds",
                "max_agent_iterations",
                "llm_max_output_tokens",
                "llm_rate_limit_retries",
                "llm_structured_retries",
                "llm_transport_retries",
                "groq_response_mode",
                "groq_reasoning_effort",
                "test_runner",
            ]
        },
        "old_study_sha256": hashlib.sha256((ROOT / "experiments/local_matrix.json").read_bytes()).hexdigest(),
        "runs": [],
        "unexecuted": [],
        "limitations": [
            "Small developer-owned corpus and fixed audit allowlist",
            "Three repetitions target; provider quota may stop the study",
            "Bundled prompt/provider/context improvements cannot isolate individual causal contributions",
            "Identical tokenizer risk rules in C and D; structural parser and available tools differ",
        ],
    }
    schedule = []
    for rep in range(1, 4):
        pairs = [(f, c) for f in ["calculator", "products", "files", "imports", "semantics"] for c in "ABCDE"]
        random.Random(2611 + rep).shuffle(pairs)
        schedule.extend((rep, f, c) for f, c in pairs)
    protocol["schedule"] = schedule

    def save():
        target.write_text(json.dumps(protocol, ensure_ascii=False, indent=2), encoding="utf-8")

    save()
    snapshot = directory / "engine_snapshot.zip"
    subprocess.run(
        [
            "git",
            "archive",
            "--format=zip",
            "--output=" + str(snapshot),
            "HEAD",
            "backend",
            "scripts",
            "datasets",
            "pyproject.toml",
            ".env.example",
        ],
        check=True,
    )
    protocol["engine_snapshot_sha256"] = hashlib.sha256(snapshot.read_bytes()).hexdigest()
    save()
    for index, (rep, fixture, configuration) in enumerate(schedule):
        print("REPETITION", rep, "case", index + 1, "of", len(schedule), flush=True)
        report = run(fixture, configuration, approve=True, settings=cfg, output_dir=directory / "runs")
        outcome, causes = classify(report)
        protocol["runs"].append(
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
        save()
        latest = report.get("errors", [])[-1:]
        if report["status"] == "blocked" and any("TPD" in e or "RPD" in e for e in latest):
            protocol["quota_stop"] = {"observed_on": report["migration_id"], "reason": latest[0]}
            protocol["unexecuted"] = schedule[index + 1 :]
            break
    protocol["finished_at"] = datetime.now(timezone.utc).isoformat()
    save()
    print("ACTUAL OBSERVATIONS", len(protocol["runs"]), "UNEXECUTED", len(protocol["unexecuted"]), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--approve-reviewed-plans", action="store_true")
    a = p.parse_args()
    main(a.approve_reviewed_plans)
