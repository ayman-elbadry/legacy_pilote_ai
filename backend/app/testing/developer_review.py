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


def grant_review(settings, project, root, candidate, reviewer, *, test_copies=None):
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
    if test_copies is not None:
        from app.testing.test_adaptation import prepare_test_copies

        if test_copies != prepare_test_copies(Path(root)):
            raise TrustError("Mechanical test copies changed; review the exact deterministic output")
        record["approved_versions"][candidate["content_sha256"]]["test_copies"] = test_copies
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


def reviewed_execution_files(files, authorization, version):
    """Produce an exact signed execution view after original workspace verification."""
    if version != "3":
        return files, None
    from app.testing.test_adaptation import needs_test_copies

    record = load_record(authorization["registry_dir"], authorization["project_id"])
    inventory = {name: {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
                        "protected": is_test(name) or not name.endswith(".py")} for name, raw in files.items()}
    fingerprint = hashlib.sha256(canonical(inventory)).hexdigest()
    approval = record["approved_versions"].get(fingerprint)
    if approval is None:
        raise TrustError("HUMAN_REVIEW_REQUIRED: execution inventory is not a signed reviewed version")
    copies = approval.get("test_copies")
    if not copies:
        if needs_test_copies(files):
            raise TrustError("HUMAN_REVIEW_REQUIRED: Python 2 tests need separately reviewed mechanical Python 3 copies")
        return files, None
    output = dict(files)
    for name, specification in copies["files"].items():
        if name not in output or not is_test(name) or not name.endswith(".py"):
            raise TrustError("Invalid reviewed test copy inventory")
        raw = specification["source"].encode("utf-8")
        if hashlib.sha256(output[name]).hexdigest() != specification["original_sha256"] or hashlib.sha256(raw).hexdigest() != specification["sha256"]:
            raise TrustError("Reviewed test copy hash mismatch")
        output[name] = raw
    return output, {"adapter": copies["adapter"], "files": {
        name: {key: value for key, value in row.items() if key != "source"} for name, row in copies["files"].items()},
        "status": "human_reviewed_exact_copy"}


def prepare_review(settings, project, root, migration=None):
    """Prepare read-only evidence; this function never grants execution authority."""
    from app.tools.tree_sitter_tools import scan_repository
    from app.tools.git_tools import diff
    from app.testing.test_adaptation import prepare_test_copies

    root = Path(root)
    candidate = inspect_content(root)
    directory = settings.data_dir / "developer-reviews" / project.id / candidate["content_sha256"]
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "candidate.json").write_text(json.dumps(candidate, ensure_ascii=False, indent=2), encoding="utf-8")
    (directory / "static-analysis.json").write_text(json.dumps(scan_repository(root), ensure_ascii=False, indent=2), encoding="utf-8")
    if migration:
        (directory / "changes.diff").write_text(diff(root, migration.state["initial_checkpoint"]), encoding="utf-8")
    copies = prepare_test_copies(root)
    (directory / "test-copies.json").write_text(json.dumps(copies, ensure_ascii=False, indent=2), encoding="utf-8")
    for name, row in copies["files"].items():
        path = directory / "tests-python3" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(row["source"], encoding="utf-8")
    lines = ["# HUMAN REVIEW REQUIRED", "", "Read EVERY file and side effect. Static analysis is not a safety proof. Local execution is not a sandbox. Flagged code requiring isolation remains blocked. Test copies require separate explicit approval.", ""]
    for name, raw in file_set(root).items():
        lines.extend(["## " + name, "", "SHA256: " + candidate["files"][name]["sha256"], ""])
        try:
            lines.extend(["```text", raw.decode("utf-8-sig"), "```", ""])
        except UnicodeError:
            lines.extend(["Binary file: inspect the original independently.", ""])
    (directory / "REVIEW.md").write_text("\n".join(lines), encoding="utf-8")
    return {"directory": str(directory.resolve()), "content_sha256": candidate["content_sha256"],
            "files": len(candidate["files"]), "findings": candidate["findings"],
            "mechanical_test_copies": len(copies["files"]), "execution_started": False,
            "approval": "Interactive human CLI only; no authorization granted"}
