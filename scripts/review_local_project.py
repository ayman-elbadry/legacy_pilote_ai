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
from app.testing.developer_review import inspect_content, grant_review
from app.tools.tree_sitter_tools import scan_repository
from app.tools.git_tools import diff


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "approve"])
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--project-id")
    selection.add_argument("--migration-id")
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
        directory.mkdir(parents=True, exist_ok=True)
        manifest.write_text(json.dumps(candidate, ensure_ascii=False, indent=2), encoding="utf-8")
        (directory / "static-analysis.json").write_text(
            json.dumps(scan_repository(root), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        if migration:
            (directory / "changes.diff").write_text(
                diff(root, migration.state["initial_checkpoint"]), encoding="utf-8"
            )
        from app.testing.trust import file_set

        files = file_set(root)
        text = "# HUMAN REVIEW REQUIRED\n\nRead EVERY file, imports, dependencies, tests and side effects. Static analysis is NOT a safety proof. Local subprocess/venv are NOT sandboxes. Reject code requiring isolation. The developer, never an agent, must decide whether the exact version is appropriate for local execution.\n\n"
        for name, data in files.items():
            text += "## " + name + "\n\nSHA256: " + candidate["files"][name]["sha256"] + "\n\n"
            try:
                text += "```text\n" + data.decode("utf-8-sig") + "\n```\n\n"
            except UnicodeError:
                text += "Binary file: inspect independently; do not approve without reviewing it.\n\n"
        (directory / "REVIEW.md").write_text(text, encoding="utf-8")
        print("Prepared without execution:", directory.resolve())
        print("Candidate:", candidate["content_sha256"], "Findings:", len(candidate["findings"]))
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
    grant_review(cfg, project, root, candidate, reviewer)
    print("Signed approval recorded for this exact version. Plan approval remains separate.")


if __name__ == "__main__":
    main()
