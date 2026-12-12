"""Add actual database creation timestamps to the recorded matrix reports.

The study engine predates the approval elapsed-counter fix. End-to-end wall
time is reconstructed from measured host timestamps, never estimated from tokens.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.core.config import Settings
from app.database.models import Migration
from app.database.session import database
from app.repositories.store import Store

matrix = json.loads((ROOT / "experiments/local_matrix.json").read_text(encoding="utf-8"))
engine, sessions = database(Settings())
store = Store(sessions)
for item in matrix["runs"].values():
    target = ROOT / "experiments" / item["report"]
    report = json.loads(target.read_text(encoding="utf-8"))
    migration = store.get(Migration, item["id"])
    created = migration.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    end = datetime.fromisoformat(report["measured_at"])
    elapsed = (end - created).total_seconds()
    assert elapsed >= 0
    report["created_at"] = created.isoformat()
    report["elapsed_from_creation_seconds"] = elapsed
    report["timing_note"] = (
        "Actual host wall timestamps: migration row creation to report measurement; includes provider waits, approvals, retry delays and control overhead. Original execution_time undercounts pre-approval phases in the study engine and is retained for transparency."
    )
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
engine.dispose()
print("Creation and final measurement timestamps preserved for", len(matrix["runs"]), "real runs")
