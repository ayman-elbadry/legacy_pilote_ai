"""Maintainer-only: record the reviewed five fixtures; never called by API/worker/model."""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.testing.trust import ast_digest, digest
from app.tools.patch_tools import deterministic_migration


def main():
    notes = {
        "calculator": "Pure arithmetic, bounded xrange and print; tests import unittest and calculator only.",
        "products": "Pure dictionary operations; tests import unittest and products only.",
        "files": "Pure string/list/filter operations; tests import unittest and files only.",
        "imports": "Standard-library in-memory config and queue; no network, file or subprocess operations.",
        "semantics": "Pure integer division and unicode/str conversion; original division retained to observe regression.",
    }
    fixtures = {}
    for fixture_id, note in notes.items():
        files, variants = {}, {}
        for path in sorted((ROOT / "datasets/fixtures" / fixture_id).glob("*.py")):
            raw = path.read_bytes()
            test = path.name.startswith("test")
            sources = []
            if not test:
                original = raw.decode("utf-8-sig").replace("\r\n", "\n")
                sources = [original, deterministic_migration(original)]
                if fixture_id == "semantics":
                    sources.append(sources[-1].replace("total / people", "total // people"))
                if fixture_id == "files":
                    sources.append(
                        sources[-1].replace(
                            "return filter(None, [line.strip() for line in text.splitlines()])",
                            "return list(filter(None, [line.strip() for line in text.splitlines()]))",
                        )
                    )
                if fixture_id == "imports":
                    sources.append(sources[-1].replace("config.readfp(", "config.read_file("))
                variants[path.name] = list(dict.fromkeys(sources))
            files[path.name] = {
                "original_sha256": digest(raw),
                "kind": "test" if test else "source",
                "approved_ast_sha256": sorted(
                    {value for source in sources if (value := ast_digest(source.encode()))}
                ),
            }
        fixtures[fixture_id] = {"developer_approved": True, "audit": note, "files": files}
        target = ROOT / "datasets/approved_variants" / (fixture_id + ".json")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(variants, ensure_ascii=False, indent=2), encoding="utf-8")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    data = {
        "schema_version": 1,
        "audit_date": "2026-12-10",
        "reviewed_by": "LegacyPilot development review",
        "reviewed_source_commit": commit,
        "policy": "Developer-owned fixtures and explicit source variants only; not a sandbox",
        "fixtures": fixtures,
    }
    (ROOT / "datasets/trusted_fixtures.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("Recorded developer review of", len(fixtures), "fixtures; no imported project is approved")


if __name__ == "__main__":
    main()
