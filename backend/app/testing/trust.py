"""Fail-closed provenance and exact audited-code policy for local fixture execution."""

import ast
import hashlib
import json
from pathlib import Path

from app.core.security import safe_path

ROOT = Path(__file__).resolve().parents[3]
MANIFEST = ROOT / "datasets" / "trusted_fixtures.json"


class TrustError(ValueError):
    pass


def normalized_source(data: bytes) -> bytes:
    text = data.decode("utf-8-sig").replace("\r\n", "\n")
    # The reviewed fixtures use UTF-8/ASCII only. Alternate source codecs are not an approval bypass.
    for line in text.splitlines()[:2]:
        if "coding" in line:
            import re

            encoding = re.search(r"coding[:=]\s*([-\w.]+)", line)
            if encoding and encoding.group(1).lower().replace("_", "-") not in {"utf-8", "utf8", "ascii"}:
                raise TrustError("Unapproved source encoding")
    return text.encode("utf-8")


def digest(data: bytes) -> str:
    return hashlib.sha256(normalized_source(data)).hexdigest()


def ast_digest(data: bytes) -> str | None:
    try:
        tree = ast.parse(normalized_source(data).decode("utf-8"))
    except SyntaxError, UnicodeError:
        return None
    return hashlib.sha256(ast.dump(tree, include_attributes=False).encode()).hexdigest()


def manifest():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return data, hashlib.sha256(MANIFEST.read_bytes()).hexdigest()


def file_set(root: Path) -> dict[str, bytes]:
    if root.is_symlink() or root.is_junction() or not root.is_dir():
        raise TrustError("Invalid fixture workspace")
    files = {}
    for path in root.rglob("*"):
        relative = path.relative_to(root)
        if relative.parts[0].casefold() == ".git":
            continue
        if path.is_symlink() or path.is_junction():
            raise TrustError("Links are not approved")
        if path.is_file():
            if path.stat().st_size > 512 * 1024:
                raise TrustError("Fixture file too large")
            safe_path(root, relative.as_posix())
            files[relative.as_posix()] = path.read_bytes()
    return files


def verify_fixture(root: Path, fixture_id: str, *, original: bool = False):
    catalog, fingerprint = manifest()
    entry = catalog["fixtures"].get(fixture_id)
    if not entry or not entry.get("developer_approved"):
        raise TrustError("Fixture is not developer approved")
    files = file_set(root)
    if set(files) != set(entry["files"]):
        raise TrustError("Fixture file inventory differs from the audited manifest")
    for name, data in files.items():
        specification = entry["files"][name]
        exact = digest(data) == specification["original_sha256"]
        if exact:
            continue
        if original or specification["kind"] == "test":
            raise TrustError(f"Original fixture or protected test changed: {name}")
        signature = ast_digest(data)
        if not signature or signature not in specification["approved_ast_sha256"]:
            raise TrustError(f"Source variant not audited for local execution: {name}")
    return {
        "fixture_id": fixture_id,
        "manifest_sha256": fingerprint,
        "status": "developer_approved",
        "files": sorted(files),
    }


def source_fixture(fixture_id: str) -> Path:
    root = ROOT / "datasets" / "fixtures" / fixture_id
    verify_fixture(root, fixture_id, original=True)
    return root


def authorize_project(project, workspace: Path, settings=None):
    prefix = "trusted-fixture:"
    if not project.source.startswith(prefix):
        if settings is None:
            return None
        from app.testing.developer_review import authorize_reviewed

        return authorize_reviewed(project, workspace, settings)
    fixture_id = project.source[len(prefix) :]
    verification = verify_fixture(Path(project.path), fixture_id, original=True)
    return {
        **verification,
        "origin_path": str(Path(project.path).resolve()),
        "workspace_path": str(workspace.resolve()),
        "source": project.source,
    }


def verify_authorization(root: Path, authorization: dict | None):
    if authorization and authorization.get("kind") == "reviewed_project":
        if str(root.resolve()) != authorization.get("workspace_path"):
            raise TrustError("Workspace does not match reviewed provenance")
        from app.testing.developer_review import verify_reviewed_content

        return verify_reviewed_content(root, authorization)
    if not authorization or authorization.get("source") != "trusted-fixture:" + authorization.get(
        "fixture_id", ""
    ):
        raise TrustError("External ZIP/GitHub project is not authorized for local execution")
    if str(root.resolve()) != authorization.get("workspace_path"):
        raise TrustError("Workspace does not match the approved project provenance")
    _, fingerprint = manifest()
    if fingerprint != authorization.get("manifest_sha256"):
        raise TrustError("Audit manifest changed; create a new approved fixture project")
    verify_fixture(Path(authorization["origin_path"]), authorization["fixture_id"], original=True)
    return verify_fixture(root, authorization["fixture_id"])
