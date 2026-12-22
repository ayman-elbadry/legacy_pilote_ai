"""Interactive human code review, separate from plan approval and agent tools.

No --yes/automatic grant and no HTTP approval endpoint are provided.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.core.config import Settings
from app.database.models import Project, Migration
from app.database.session import database, initialize
from app.repositories.store import Store
from app.testing.developer_review import inspect_content, grant_review, prepare_review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "approve"])
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--project-id")
    selection.add_argument("--migration-id")
    parser.add_argument("--include-mechanical-tests", action="store_true",
                        help="Also approve the exact Fissix test copies after independent review")
    args = parser.parse_args()
    cfg = Settings().prepare()
    engine, sessions = database(cfg)
    initialize(engine)
    store = Store(sessions)
    migration = store.get(Migration, args.migration_id) if args.migration_id else None
    project = store.get(Project, migration.project_id if migration else args.project_id)
    root = Path(migration.state["repository_path"] if migration else project.path)
    if migration and migration.status not in {"awaiting_code_review", "blocked", "paused", "created"}:
        raise SystemExit("Stop the worker/migration before preparing a consistent review")
    candidate = inspect_content(root)
    directory = cfg.data_dir / "developer-reviews" / project.id / candidate["content_sha256"]
    manifest = directory / "candidate.json"
    if args.action == "prepare":
        result = prepare_review(cfg, project, root, migration)
        print("Prepared without execution:", result["directory"])
        print("Candidate:", result["content_sha256"], "Findings:", len(result["findings"]))
        print("Mechanical test copies requiring separate review:", result["mechanical_test_copies"])
        return
    if not manifest.exists() or json.loads(manifest.read_text(encoding="utf-8")) != candidate:
        raise SystemExit("Prepare and inspect the exact current candidate first")
    if not sys.stdin.isatty():
        raise SystemExit(
            "Approval requires an interactive human terminal; redirected/automated approval refused"
        )
    print("Confirm only AFTER inspecting every file and side effect. No OS isolation is provided.")
    reviewer = input("Developer reviewer identity: ").strip()
    challenge = "APPROVE LOCAL " + candidate["content_sha256"]
    if input("Type exactly: " + challenge + "\n") != challenge:
        raise SystemExit("No approval saved")
    test_copies = None
    if args.include_mechanical_tests:
        from app.testing.test_adaptation import prepare_test_copies

        test_copies = prepare_test_copies(root)
        saved = directory / "test-copies.json"
        if not saved.exists() or json.loads(saved.read_text(encoding="utf-8")) != test_copies:
            raise SystemExit("Prepare and inspect the exact mechanical test copies first")
        if input("Type REVIEWED MECHANICAL TEST COPIES to approve these separate bytes: ") != "REVIEWED MECHANICAL TEST COPIES":
            raise SystemExit("No approval saved")
    grant_review(cfg, project, root, candidate, reviewer, test_copies=test_copies)
    print("Signed approval recorded for this exact version. Plan approval remains separate.")


if __name__ == "__main__":
    main()
