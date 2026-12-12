"""Measure actual static migration results. No imported source is executed."""

import ast
import csv
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
from app.tools.patch_tools import deterministic_migration
from app.tools.tree_sitter_tools import read_source, scan_repository


def main():
    records = []
    for project in sorted((root / "datasets" / "fixtures").iterdir()):
        if not project.is_dir():
            continue
        for parser in ["tree-sitter", "ast-only"]:
            started = time.perf_counter()
            report = scan_repository(project, parser == "tree-sitter")
            changed, compilable = 0, 0
            errors = []
            for file in sorted(project.glob("*.py")):
                if file.name.startswith("test"):
                    continue
                source = read_source(project, file.name)
                try:
                    transformed = deterministic_migration(source)
                    ast.parse(transformed)
                    compilable += 1
                    changed += source != transformed
                except Exception as exc:
                    errors.append(str(exc))
            records.append(
                {
                    "project": project.name,
                    "parser": parser,
                    "python_files": report["metrics"]["python_files"],
                    "legacy_issues": len(report["issues"]),
                    "symbols": sum(len(item["symbols"]) for item in report["inventory"]),
                    "changed_files": changed,
                    "python3_compilable_files": compilable,
                    "duration_seconds": round(time.perf_counter() - started, 6),
                    "tests_executed": 0,
                    "tokens": 0,
                    "status": "STATIC_ONLY",
                    "errors": " | ".join(errors),
                }
            )
    destination = root / "experiments"
    destination.mkdir(exist_ok=True)
    (destination / "static_results.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
    with (destination / "static_results.csv").open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    manifest = {
        "date": datetime.now(timezone.utc).date().isoformat(),
        "scope": "Static fixture analysis and actual source-to-source conversion only",
        "runs": len(records),
        "configurations_A_B_C_D": "NOT_EXECUTED",
        "blockers": ["Docker unavailable", "No configured Groq/Ollama model"],
        "hypotheses": {
            "H1": "not evaluated",
            "H2": "not evaluated",
            "H3": "partial static evidence only",
            "H4": "not evaluated; timings are local static timings",
        },
        "note": "No regression, success-rate or functional equivalence claim is made",
    }
    (destination / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
