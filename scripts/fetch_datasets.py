"""Fetch pinned public datasets through the same bounded ZIP importer as the application."""

import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))

from app.core.config import Settings
from app.tools.repository_tools import import_github

settings = Settings(_env_file=None)
for source in json.loads((root / "datasets" / "sources.json").read_text(encoding="utf-8")):
    target = root / "datasets" / "benchmarks" / (source["name"] + "-" + source["commit"][:8])
    if target.exists():
        print("Already present:", target)
        continue
    result = import_github(source["url"], source["commit"], target, settings)
    print(source["name"], result["commit"], result["files"], "files (not executed)")
