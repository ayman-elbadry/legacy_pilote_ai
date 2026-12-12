"""Actual 5x5 trusted-fixture study. No mocks, fabricated patches or uploads.

Explicit --approve-reviewed-plans authorizes only known fixture file scopes.
Retries are bounded; quota-blocked observations stay in the published local data.
"""

import argparse
import hashlib
import json
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_trusted_migration import run


def main(approve, resume):
    if not approve:
        raise SystemExit("Review the fixture audit and supply --approve-reviewed-plans")
    target = ROOT / "experiments/local_matrix.json"
    if resume:
        study = json.loads(target.read_text(encoding="utf-8"))
    else:
        pairs = [
            (fixture, config)
            for fixture in ["calculator", "products", "files", "imports", "semantics"]
            for config in "ABCDE"
        ]
        random.Random(26).shuffle(pairs)
        sources = b"".join(p.read_bytes() for p in sorted((ROOT / "backend/app").rglob("*.py")))
        study = {
            "started_at": datetime.now(timezone.utc).isoformat(),
            "seed": 26,
            "repetitions": 1,
            "backend_source_sha256": hashlib.sha256(sources).hexdigest(),
            "order": pairs,
            "runs": {},
            "limitations": [
                "Small audited corpus with preapproved code variants",
                "One repetition per condition",
                "Wall times include rate-limit and transport waits",
                "No inference about external projects or statistical superiority",
            ],
        }

    def save():
        target.write_text(json.dumps(study, ensure_ascii=False, indent=2), encoding="utf-8")

    for fixture, config in study["order"]:
        key = fixture + ":" + config
        entry = study["runs"].get(key)
        if entry and entry["status"] not in {"blocked", "error", "awaiting_approval"}:
            continue
        report = run(fixture, config, approve=True, run_id=entry["id"] if entry else None)
        # Finish a transiently blocked graph at most once; retain all failed calls in its events.
        if report["status"] == "blocked" and any(
            "quota/rate" in value or "ConnectError" in value for value in report["errors"][-1:]
        ):
            print("Transient provider block; one study retry after 60 seconds", flush=True)
            time.sleep(60)
            report = run(fixture, config, approve=True, run_id=report["migration_id"])
        study["runs"][key] = {
            "id": report["migration_id"],
            "status": report["status"],
            "report": "local-runs/" + report["migration_id"] + ".json",
        }
        save()
    study["finished_at"] = datetime.now(timezone.utc).isoformat()
    save()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--approve-reviewed-plans", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    main(args.approve_reviewed_plans, args.resume)
