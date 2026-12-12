"""Resume the historical campaign with its original engine, never the audited product engine."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def prepare():
    study_path = ROOT / "experiments/reliability-v2/study.json"
    study = json.loads(study_path.read_text(encoding="utf-8"))
    sys.path.insert(0, str(ROOT / "backend"))
    from app.core.config import Settings
    from app.testing.interpreters import discover

    actual = discover(Settings())
    expected = {"2.7": set(), "3": set()}
    for trial in study["runs"]:
        report = json.loads((study_path.parent / trial["report"]).read_text(encoding="utf-8"))
        if (report.get("baseline") or {}).get("python_version"):
            expected["2.7"].add(report["baseline"]["python_version"])
        for result in report.get("tests", []):
            if result.get("python_version"):
                expected["3"].add(result["python_version"])
    for version, recorded in expected.items():
        found = ".".join(map(str, actual[version].get("version") or []))
        if recorded and (not actual[version]["available"] or found not in recorded):
            raise SystemExit(
                "Historical interpreter conditions differ: Python "
                + version
                + "; do not mix protocol versions"
            )
    archive_path = study_path.with_name("engine_snapshot.zip")
    assert hashlib.sha256(archive_path.read_bytes()).hexdigest() == study["engine_snapshot_sha256"]
    target = ROOT / "runtime/frozen-campaign-engine"
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive_path) as archive:
        for name, digest in study["source_files_sha256"].items():
            data = archive.read(name)
            assert hashlib.sha256(data).hexdigest() == digest
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    # Trust inputs are byte-identical to this campaign's recorded audited manifest.
    for relative in ["datasets/fixtures", "datasets/approved_variants"]:
        shutil.copytree(ROOT / relative, target / relative, dirs_exist_ok=True)
    manifest = ROOT / "datasets/trusted_fixtures.json"
    assert hashlib.sha256(manifest.read_bytes()).hexdigest() == study["manifest_sha256"]
    shutil.copyfile(manifest, target / "datasets/trusted_fixtures.json")
    for script in [
        "resume_reliability_study.py",
        "run_trusted_migration.py",
        "analyze_root_causes.py",
        "campaign_state.py",
    ]:
        path = target / "scripts" / script
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / "scripts" / script, path)
    return target, study_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approve-reviewed-plans", action="store_true")
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    target, study_path = prepare()
    if args.prepare_only:
        print("Historical engine prepared and fingerprints verified; no provider call:", target)
        return
    if not args.approve_reviewed_plans:
        raise SystemExit("Explicit reviewed-fixture plan approval flag required")
    launcher = ROOT / "runtime/launcher.json"
    if launcher.exists() and json.loads(launcher.read_text(encoding="utf-8-sig")).get("status") == "running":
        raise SystemExit("Stop Start-LegacyPilot.ps1 services before the sequential historical campaign")
    environment = dict(os.environ)
    environment["LEGACYPILOT_STUDY_PATH"] = str(study_path)
    environment["PYTHONPATH"] = str(target / "backend")
    result = subprocess.run(
        [sys.executable, str(target / "scripts/resume_reliability_study.py"), "--approve-reviewed-plans"],
        cwd=ROOT,
        env=environment,
        shell=False,
    )
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
