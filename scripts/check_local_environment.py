"""Read-only interpreter/runner diagnostics. Never print settings or credentials."""

import json
import platform
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.core.config import Settings
from app.testing.interpreters import discover, probe
from app.testing.runners import create_runner
from app.testing.trust import manifest, source_fixture

cfg = Settings()
catalog, fingerprint = manifest()
for fixture in catalog["fixtures"]:
    source_fixture(fixture)
report = {
    "date": datetime.now(timezone.utc).isoformat(),
    "platform": platform.platform(),
    "runner": create_runner(cfg).describe(),
    "interpreters": discover(cfg),
    "default_python": probe(shutil.which("python") or sys.executable),
    "docker_command_found": bool(shutil.which("docker")),
    "fixture_ids": sorted(catalog["fixtures"]),
    "manifest_sha256": fingerprint,
    "trusted_fixtures_only": cfg.trusted_fixtures_only,
    "test_timeout_seconds": cfg.test_timeout_seconds,
    "installation_authorization": "Explicit user approval 2026-12-10; Python 2.7.18 per-user dedicated directory, no PATH/association change",
}
(ROOT / "reports/local-environment.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
)
print(json.dumps(report, ensure_ascii=False))
