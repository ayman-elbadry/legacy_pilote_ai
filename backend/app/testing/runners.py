"""Execution policy abstraction. No subprocess/venv security equivalence is claimed."""

import ast
import json
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Protocol

from app.schemas.domain import TestResult, Verdict
from app.testing.interpreters import clean_environment, discover
from app.testing.trust import TrustError, file_set, normalized_source, verify_authorization, verify_fixture
from app.tools.sandbox_tools import DockerSandbox

LOCAL_LIMITATIONS = [
    "Local subprocess execution is NOT a security sandbox and is NOT equivalent to Docker.",
    "Only developer-approved fixture provenance, unchanged tests and audited source variants are executable.",
    "Timeout and a minimal environment reduce exposure but do not isolate the OS, filesystem, network, CPU or RAM.",
]


class TestRunner(Protocol):
    name: str

    def available(self) -> bool: ...
    def run(self, root: Path, version: str = "3", test_files: list[str] | None = None) -> TestResult: ...
    def describe(self) -> dict: ...


class DockerRunner(DockerSandbox):
    name = "docker"

    def run(self, root, version="3", test_files=None):
        if test_files:
            return TestResult(verdict=Verdict.BLOCKED, runner=self.name,
                              reason="Targeted Docker discovery is not implemented; select global validation")
        result = super().run(root, version)
        return result.model_copy(
            update={
                "runner": self.name,
                "trust_status": "container_policy",
                "security_limitations": ["Docker runtime must be validated on the execution host."],
            }
        )

    def describe(self):
        return {
            "name": self.name,
            "available": self.available(),
            "isolated": True,
            "security_limitations": ["Restricted container policy; requires a working Docker engine."],
        }


class LocalPythonRunner:
    name = "local"

    def __init__(self, settings, authorization=None):
        self.settings, self.authorization = settings, authorization

    def available(self):
        return all(info["available"] for info in discover(self.settings).values())

    def describe(self):
        return {
            "name": self.name,
            "available": self.available(),
            "isolated": False,
            "trusted_fixtures_only": True,
            "interpreters": discover(self.settings),
            "project_authorized": bool(self.authorization),
            "security_limitations": LOCAL_LIMITATIONS,
        }

    def blocked(self, reason):
        return TestResult(
            verdict=Verdict.BLOCKED,
            reason=reason + " Use a reviewed isolated remote runner for external code.",
            runner=self.name,
            trust_status="blocked",
            security_limitations=LOCAL_LIMITATIONS,
        )

    def run(self, root, version="3", test_files=None):
        started = time.monotonic()
        # Setting false must never turn this runner into an arbitrary host-code executor.
        if not self.settings.trusted_fixtures_only:
            return self.blocked("Local execution requires TRUSTED_FIXTURES_ONLY=true")
        try:
            verification = verify_authorization(root, self.authorization)
            files = file_set(root)
            if test_files:
                from app.tools.patch_tools import is_test

                if any(name not in files or not name.endswith(".py") or not is_test(name) for name in test_files):
                    raise TrustError("Targeted test selection must reference reviewed test files")
                verification["test_scope"] = {"kind": "targeted", "files": test_files}
        except (TrustError, ValueError, OSError) as exc:
            return self.blocked(str(exc))
        interpreter = discover(self.settings).get(version, {"available": False})
        if not interpreter["available"]:
            return self.blocked(
                f"Python {version} interpreter unavailable; configure PYTHON2_PATH/PYTHON3_PATH"
            )
        executable = interpreter["path"]
        harness = Path(__file__).with_name("local_harness.py").resolve()
        try:
            with tempfile.TemporaryDirectory(prefix="legacypilot-reviewed-") as directory:
                snapshot = Path(directory)
                for name, data in files.items():
                    target = snapshot / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(
                        data
                        if self.authorization.get("kind") == "reviewed_project"
                        else normalized_source(data)
                    )
                # Check the exact snapshot about to execute, closing the read/check/copy race.
                if self.authorization.get("kind") == "reviewed_project":
                    from app.testing.developer_review import verify_reviewed_content, reviewed_execution_files

                    verify_reviewed_content(snapshot, self.authorization)
                    execution_files, test_copies = reviewed_execution_files(files, self.authorization, version)
                    for name, raw in execution_files.items():
                        target = snapshot / name
                        if target.read_bytes() != raw:
                            target.write_bytes(raw)
                    if file_set(snapshot) != execution_files:
                        raise TrustError("Execution snapshot differs from the signed source/test view")
                    if test_copies:
                        verification["test_adaptations"] = test_copies
                else:
                    verify_fixture(snapshot, verification["fixture_id"])
                flags = ["-E", "-s", "-S", "-B"] if version == "2.7" else ["-I", "-S", "-B"]
                result = subprocess.run(
                    [executable, *flags, str(harness), str(snapshot), *([json.dumps(test_files)] if test_files else [])],
                    cwd=snapshot,
                    env=clean_environment(executable),
                    shell=False,
                    timeout=self.settings.test_timeout_seconds,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
            lines = [line for line in result.stdout.splitlines() if line.startswith("LEGACYPILOT_RESULT=")]
            if not lines:
                return TestResult(
                    verdict=Verdict.INCONCLUSIVE,
                    reason="Test harness did not return a result",
                    runner=self.name,
                    stdout=result.stdout[-50000:],
                    stderr=result.stderr[-50000:],
                    exit_code=result.returncode,
                    security_limitations=LOCAL_LIMITATIONS,
                )
            data = json.loads(lines[-1].split("=", 1)[1])
            verdict = Verdict.PASSED if result.returncode == 0 and data["tests_run"] else Verdict.FAILED
            if not data["tests_run"]:
                verdict = Verdict.INCONCLUSIVE
            if data.get("tests_run", 0) == data.get("skipped", 0):
                verdict = Verdict.INCONCLUSIVE
            return TestResult(
                verdict=verdict,
                reason="Actual unittest execution of an audited trusted fixture",
                runner=self.name,
                python_version=".".join(map(str, interpreter["version"])),
                trust_status="developer_approved",
                stdout=result.stdout[-50000:],
                stderr=result.stderr[-50000:],
                exit_code=result.returncode,
                duration=time.monotonic() - started,
                security_limitations=LOCAL_LIMITATIONS,
                evidence=verification,
                **data,
            )
        except subprocess.TimeoutExpired:
            return self.blocked(f"Test timeout after {self.settings.test_timeout_seconds} seconds")
        except TrustError as exc:
            return self.blocked(str(exc))
        except (OSError, ValueError) as exc:
            return self.blocked("Test process error: " + type(exc).__name__)


class StaticAnalysisRunner:
    name = "static"

    def available(self):
        return True

    def describe(self):
        return {
            "name": self.name,
            "available": True,
            "isolated": False,
            "security_limitations": ["Source is parsed, never executed; no functional-equivalence evidence."],
        }

    def run(self, root, version="3", test_files=None):
        errors = []
        for name, data in file_set(root).items():
            if name.endswith(".py"):
                try:
                    ast.parse(normalized_source(data).decode(), filename=name)
                except (SyntaxError, ValueError) as exc:
                    errors.append({"file": name, "error": str(exc)[:500]})
        return TestResult(
            verdict=Verdict.INCONCLUSIVE,
            runner=self.name,
            reason="Static analysis only; no code executed and no passing functional baseline",
            evidence={"python3_syntax_errors": errors},
            security_limitations=self.describe()["security_limitations"],
        )


class RemoteRunner:
    name = "remote"

    def available(self):
        return False

    def describe(self):
        return {
            "name": self.name,
            "available": False,
            "isolated": False,
            "operational": False,
            "security_limitations": [
                "Remote execution is prepared only, not connected or tested. No automatic upload."
            ],
        }

    def run(self, root, version="3", test_files=None):
        return TestResult(
            verdict=Verdict.BLOCKED,
            runner=self.name,
            reason="Remote runner not operational. Review the GitHub Actions execution proposal and authorize publishing separately. Nothing uploaded.",
            security_limitations=self.describe()["security_limitations"],
        )


def create_runner(settings, authorization=None) -> TestRunner:
    return {
        "docker": lambda: DockerRunner(settings),
        "local": lambda: LocalPythonRunner(settings, authorization),
        "static": StaticAnalysisRunner,
        "remote": RemoteRunner,
    }[settings.test_runner]()
