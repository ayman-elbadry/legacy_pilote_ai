"""Non-executing project inventory and immutable-reference storage.

Read-only attributes and scoped tools reduce accidental writes. They are not a
sandbox against a process running as the same OS user.
"""

import hashlib
import io
import json
import os
import re
import stat
import zipfile
from pathlib import Path

from app.core.security import UnsafeInput, safe_path, sensitive_file, has_secret


def fingerprints(root):
    root = Path(root)
    if root.is_symlink() or root.is_junction() or not root.is_dir():
        raise UnsafeInput("Invalid project root")
    inventory = {}
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        if relative.split("/")[0] == ".git":
            continue
        if path.is_symlink() or path.is_junction():
            raise UnsafeInput("Links are forbidden in a project")
        if path.is_file():
            safe_path(root, relative)
            if path.stat().st_nlink != 1:
                raise UnsafeInput("Hard links are forbidden in a project")
            raw = path.read_bytes()
            inventory[relative] = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
    return inventory


def inventory_hash(files):
    return hashlib.sha256(json.dumps(files, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def record_path(settings, project_id):
    return settings.data_dir.resolve() / "projects" / project_id / "project.json"


def load_record(settings, project):
    path = record_path(settings, project.id)
    if not path.exists():
        return None  # Existing database rows remain usable; no invented historical hash.
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["project_id"] != project.id or Path(data["original_path"]).resolve() != Path(project.path).resolve():
        raise UnsafeInput("Original project provenance changed")
    return data


def seal_project(settings, project, archive=None, archive_name=None):
    root = Path(project.path).resolve()
    directory = record_path(settings, project.id).parent
    directory.mkdir(parents=True, exist_ok=True)
    files = fingerprints(root)
    record = {"project_id": project.id, "original_path": str(root), "files": files,
              "content_sha256": inventory_hash(files), "archive_name": archive_name,
              "archive_sha256": None, "archive_bytes": None,
              "protection": "Separate copies, application path checks and read-only original files; not an OS sandbox"}
    if archive is None:
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as bundle:
            for name in files:
                bundle.writestr(project.name + "/" + name, safe_path(root, name).read_bytes())
        archive = output.getvalue()
        record["archive_kind"] = "source_snapshot_created_at_import"
    else:
        record["archive_kind"] = "retained_import_archive"
    if archive is not None:
        archive_path = directory / "source.zip"
        archive_path.write_bytes(archive)
        archive_path.chmod(stat.S_IREAD)
        record.update(archive_sha256=hashlib.sha256(archive).hexdigest(), archive_bytes=len(archive))
    # Store the reference outside the original and outside every agent workspace.
    path = record_path(settings, project.id)
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    path.chmod(stat.S_IREAD)
    for file in root.rglob("*"):
        if file.is_file():
            file.chmod(file.stat().st_mode & ~0o222)
    return record


def verify_original(settings, project):
    record = load_record(settings, project)
    if record is None:
        return {"status": "not_recorded", "reason": "Imported before integrity manifests; historical original hash unavailable"}
    actual = fingerprints(Path(project.path))
    changed = [name for name in sorted(set(record["files"]) | set(actual)) if record["files"].get(name) != actual.get(name)]
    archive_path = record_path(settings, project.id).with_name("source.zip")
    archive_valid = (not record["archive_sha256"] or (archive_path.is_file() and
                     hashlib.sha256(archive_path.read_bytes()).hexdigest() == record["archive_sha256"]))
    return {"status": "verified" if not changed and archive_valid else "failed",
            "content_sha256": record["content_sha256"], "changed_files": changed,
            "archive_verified": bool(archive_valid and record["archive_sha256"])}


def assert_original(settings, project):
    evidence = verify_original(settings, project)
    if evidence["status"] == "failed":
        raise UnsafeInput("Original integrity check failed; stop and inspect the imported reference")
    return evidence


def copy_project(source, destination):
    """Create files by writing independent bytes, never links or copy-on-write aliases."""
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if source == destination or destination.is_relative_to(source) or source.is_relative_to(destination):
        raise UnsafeInput("Original and workspace must be separate directories")
    if destination.exists():
        raise UnsafeInput("Workspace already exists")
    files = fingerprints(source)
    destination.mkdir(parents=True)
    for name, expected in files.items():
        original, target = safe_path(source, name), safe_path(destination, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = original.read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected["sha256"]:
            raise UnsafeInput("Original changed while copying")
        target.write_bytes(raw)
        if os.path.samefile(original, target) or target.stat().st_nlink != 1:
            raise UnsafeInput("Workspace must not share file identity with the original")
    return destination


def detect_runtime(root, files):
    """Bounded text inspection only. Report evidence, including uncertainty."""
    entries, declarations, imports, versions = [], set(), set(), set()
    remaining = 4 * 1024 * 1024
    inspected = 0
    for name in sorted(files, key=lambda n: (Path(n).name not in {"requirements.txt", "main.py"}, n)):
        is_requirement = Path(name).name.lower() == "requirements.txt"
        if not (is_requirement or name.endswith(".py")) or remaining <= 0:
            continue
        with safe_path(Path(root), name).open("rb") as stream:
            raw = stream.read(min(remaining, 65536))
        remaining -= len(raw)
        inspected += 1
        source = raw.decode("utf-8-sig", errors="replace")
        if is_requirement:
            declarations.update(re.findall(r"(?m)^\s*([A-Za-z0-9][A-Za-z0-9._-]*)(?=[ \t]*(?:[=<>~!#;\[]|$))", source))
            versions.update(re.findall(r"(?i)\bPython\s+([23]\.\d+(?:\.\d+)?)\b", source))
            continue
        if Path(name).name == "__main__.py" or re.search(r"""(?m)^if\s+__name__\s*==\s*['"]__main__['"]\s*:""", source):
            entries.append(name)
        imports.update(re.findall(r"(?m)^\s*(?:from|import)\s+([a-zA-Z_]\w*)", source))
        if re.search(r"(?m)^#![^\n]*\bpython2(?:\.7)?\b|^\s*print\s+['\"]", source):
            versions.add("2.x")
        if re.search(r"(?m)^#![^\n]*\bpython3\b", source):
            versions.add("3.x")
    specific = sorted(v for v in versions if not v.endswith(".x"))
    hints = specific or sorted(versions)
    if specific:
        hints += sorted(v for v in versions if v.endswith(".x") and not any(n[0] == v[0] for n in specific))
    return {"source_version": ", ".join(hints) if hints else "not_inferred", "entry_points": entries,
            "declared_dependencies": sorted(declarations), "import_roots": sorted(imports), "files_inspected": inspected}


def project_metadata(settings, project):
    record = load_record(settings, project)
    files = record["files"] if record else fingerprints(project.path)
    from app.testing.trust import authorize_project

    authorization = authorize_project(project, Path(project.path), settings)
    return {"id": project.id, "name": project.name, "source": project.source,
            "files": [{"path": name, **value} for name, value in files.items()],
            "file_count": len(files), "python_files": sum(name.endswith(".py") for name in files),
            "language": "python" if any(name.endswith(".py") for name in files) else "unknown",
            "expanded_bytes": sum(value["bytes"] for value in files.values()),
            "archive_bytes": record.get("archive_bytes") if record else None,
            "archive_sha256": record.get("archive_sha256") if record else None,
            "original_integrity": verify_original(settings, project),
            "trust_status": "authorized" if authorization else "awaiting_code_review",
            "original_preserved": True, **detect_runtime(project.path, files), "target_versions": ["3"]}


def original_archive(settings, project):
    assert_original(settings, project)
    record = load_record(settings, project)
    if record and record.get("archive_sha256"):
        return record_path(settings, project.id).with_name("source.zip").read_bytes()
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in fingerprints(project.path):
            raw = safe_path(Path(project.path), name).read_bytes()
            if sensitive_file(name) or has_secret(raw):
                raise UnsafeInput("Private content cannot be exported")
            archive.writestr(project.name + "/" + name, raw)
    return output.getvalue()
