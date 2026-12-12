"""Human-only review authority. Never exposed as an agent tool or HTTP grant endpoint.

Signed approvals bind original provenance and exact bytes. This is authorization,
not a sandbox or a proof that static analysis detects every dangerous program.
"""

import hashlib
import hmac
import json
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path

from app.core.security import has_secret, sensitive_file
from app.testing.trust import TrustError, file_set, normalized_source
from app.tools.patch_tools import is_test


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def inspect_content(root):
    files = file_set(Path(root))
    inventory, findings = {}, []
    for name, data in files.items():
        inventory[name] = {
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
            "protected": is_test(name) or not name.endswith(".py"),
        }
        if sensitive_file(name) or has_secret(data):
            findings.append(
                {
                    "file": name,
                    "line": 0,
                    "requires_isolation": True,
                    "operation": "private configuration/credential-like content",
                }
            )
        if name.endswith(".py"):
            normalized_source(data)  # Reject unreviewed alternate encoding declarations.
            try:
                text = data.decode("utf-8-sig")
            except UnicodeError:
                raise TrustError("Developer review supports UTF-8/ASCII source only") from None
            for number, line in enumerate(text.splitlines(), 1):
                # Conservative flags; aliases, dynamic behavior and indirect imports still need real review.
                if re.search(
                    r"\b(subprocess|socket|requests|urllib2?|ctypes|multiprocessing|pickle|marshal)\b|\b(exec|eval|__import__|compile)\s*\(|os\.(system|popen|exec\w*|spawn\w*|remove|unlink|rmdir)\s*\(",
                    line,
                ):
                    findings.append(
                        {
                            "file": name,
                            "line": number,
                            "requires_isolation": True,
                            "operation": "process/network/dynamic execution/destructive operation candidate",
                        }
                    )
                elif re.search(r"\b(open|file)\s*\(|\bos\.|\b(importlib|shutil)\b", line):
                    findings.append(
                        {
                            "file": name,
                            "line": number,
                            "requires_isolation": False,
                            "operation": "filesystem/import operation: inspect scope and side effects manually",
                        }
                    )
    if not inventory:
        raise TrustError("Empty review candidate")
    body = {"files": inventory, "findings": findings}
    return {
        **body,
        "content_sha256": hashlib.sha256(canonical(inventory)).hexdigest(),
        "static_analysis_is_safety_proof": False,
    }


def authority(settings):
    return settings.data_dir.resolve() / "_review_authority"


def load_record(directory, project_id):
    try:
        envelope = json.loads((Path(directory) / (project_id + ".json")).read_text(encoding="utf-8"))
        key = (Path(directory) / "authority.key").read_bytes()
        signature = hmac.new(key, canonical(envelope["record"]), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, envelope["signature"]):
            raise TrustError("Developer review registry signature invalid")
        return envelope["record"]
    except FileNotFoundError:
        raise TrustError("HUMAN_REVIEW_REQUIRED: no signed developer approval for this project") from None
    except TrustError:
        raise
    except ValueError, KeyError, TypeError:
        raise TrustError("Developer review registry invalid") from None


def grant_review(settings, project, root, candidate, reviewer):
    """Called only by interactive developer CLI or explicit unit-test setup."""
    current = inspect_content(root)
    if current != candidate:
        raise TrustError("Review candidate changed; inspect the new version")
    if any(f["requires_isolation"] for f in candidate["findings"]):
        raise TrustError("BLOCKED: flagged operations require isolated review/execution, unavailable locally")
    if not reviewer.strip():
        raise TrustError("Reviewer identity required")
    directory = authority(settings)
    directory.mkdir(parents=True, exist_ok=True)
    key_path = directory / "authority.key"
    if not key_path.exists():
        with key_path.open("xb") as output:
            output.write(secrets.token_bytes(32))
        key_path.chmod(0o600)
    record_path = directory / (project.id + ".json")
    origin = inspect_content(Path(project.path))
    if record_path.exists():
        record = load_record(directory, project.id)
        if origin["content_sha256"] != record["origin_sha256"]:
            raise TrustError("Original project changed since review")
        if set(candidate["files"]) != set(record["original_files"]):
            raise TrustError("Variant inventory changed")
        for name, original in record["original_files"].items():
            if original["protected"] and candidate["files"][name] != original:
                raise TrustError("Protected tests or data changed")
    else:
        if Path(root).resolve() != Path(project.path).resolve():
            raise TrustError("Approve the original project before any transformed variant")
        record = {
            "project_id": project.id,
            "origin_path": str(Path(project.path).resolve()),
            "origin_sha256": origin["content_sha256"],
            "original_files": origin["files"],
            "approved_versions": {},
        }
    record["approved_versions"][candidate["content_sha256"]] = {
        "reviewer": reviewer,
        "reviewed_at": datetime.now(timezone.utc).isoformat(),
        "files": candidate["files"],
    }
    key = key_path.read_bytes()
    envelope = {"record": record, "signature": hmac.new(key, canonical(record), hashlib.sha256).hexdigest()}
    temporary = record_path.with_suffix(".pending")
    temporary.write_bytes(canonical(envelope))
    temporary.replace(record_path)
    return record


def authorize_reviewed(project, workspace, settings):
    directory = authority(settings)
    if not (directory / (project.id + ".json")).exists():
        return None
    record = load_record(directory, project.id)
    if inspect_content(project.path)["content_sha256"] != record["origin_sha256"]:
        raise TrustError("Original approved project content changed")
    return {
        "kind": "reviewed_project",
        "project_id": project.id,
        "status": "developer_reviewed",
        "source": project.source,
        "origin_path": str(Path(project.path).resolve()),
        "workspace_path": str(workspace.resolve()),
        "registry_dir": str(directory),
    }


def verify_reviewed_content(root, authorization):
    record = load_record(authorization["registry_dir"], authorization["project_id"])
    if record["origin_path"] != authorization["origin_path"]:
        raise TrustError("Reviewed project provenance mismatch")
    if inspect_content(authorization["origin_path"])["content_sha256"] != record["origin_sha256"]:
        raise TrustError("Original reviewed project changed")
    candidate = inspect_content(root)
    if candidate["content_sha256"] not in record["approved_versions"]:
        raise TrustError("HUMAN_REVIEW_REQUIRED: exact source variant has not been reviewed by a developer")
    return {
        "status": "developer_reviewed",
        "project_id": authorization["project_id"],
        "content_sha256": candidate["content_sha256"],
        "files": sorted(candidate["files"]),
    }
