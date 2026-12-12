"""Create importable fixture ZIPs without executing their code."""

import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
destination = root / "deliverables" / "fixtures"
destination.mkdir(parents=True, exist_ok=True)
for project in sorted((root / "datasets" / "fixtures").iterdir()):
    if not project.is_dir():
        continue
    with zipfile.ZipFile(destination / (project.name + ".zip"), "w", zipfile.ZIP_DEFLATED) as archive:
        for file in sorted(project.glob("*.py")):
            archive.write(file, project.name + "/" + file.name)
print("Fixture archives:", destination)
