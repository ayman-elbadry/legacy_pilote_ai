import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from uuid import uuid4

from app.schemas.domain import TestResult, Verdict


class DockerSandbox:
    def __init__(self, settings):
        self.settings = settings

    def available(self):
        if not shutil.which("docker"):
            return False
        try:
            result = subprocess.run(
                ["docker", "info", "--format", "{{.ServerVersion}}"], capture_output=True, timeout=5
            )
            return result.returncode == 0
        except OSError, subprocess.TimeoutExpired:
            return False

    def run(self, root: Path, version="3"):
        if not self.available():
            return TestResult(verdict=Verdict.BLOCKED, reason="Docker sandbox unavailable; no host execution")
        image = (
            self.settings.sandbox_python2_image if version == "2.7" else self.settings.sandbox_python3_image
        )
        inspected = subprocess.run(["docker", "image", "inspect", image], capture_output=True, timeout=10)
        if inspected.returncode:
            return TestResult(verdict=Verdict.BLOCKED, reason=f"Build sandbox image first: {image}")
        name = "legacypilot-" + uuid4().hex
        runner = Path(__file__).resolve().parents[3] / "sandbox" / "runner.py"
        workspace_mount = str(root.resolve())
        runner_mount = str(runner)
        if self.settings.sandbox_host_data_dir:
            # Trusted worker container uses host Docker. Translate only descendants of DATA_DIR.
            relative = root.resolve().relative_to(self.settings.data_dir.resolve()).as_posix()
            trusted = self.settings.data_dir / "_trusted" / "runner.py"
            trusted.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(runner, trusted)
            host_base = self.settings.sandbox_host_data_dir.rstrip("/\\")
            workspace_mount = host_base + "/" + relative
            runner_mount = host_base + "/_trusted/runner.py"
        command = [
            "docker",
            "run",
            "--rm",
            "--pull=never",
            "--name",
            name,
            "--network=none",
            "--read-only",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--user=65534:65534",
            "--cpus=1",
            "--memory=256m",
            "--memory-swap=256m",
            "--pids-limit=64",
            "--ulimit",
            "nofile=128:128",
            "--log-driver=none",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=32m",
            "-e",
            "PYTHONDONTWRITEBYTECODE=1",
            "--mount",
            f"type=bind,source={workspace_mount},target=/workspace,readonly",
            "--mount",
            f"type=bind,source={runner_mount},target=/runner.py,readonly",
            image,
            "python",
            "-B",
            "/runner.py",
        ]
        started = time.monotonic()
        try:
            with tempfile.TemporaryFile() as output:
                process = subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT)
                reason = None
                while process.poll() is None:
                    if time.monotonic() - started > 45:
                        reason = "Sandbox timeout"
                    if output.tell() > 2 * 1024 * 1024:
                        reason = "Sandbox output limit exceeded"
                    if reason:
                        process.kill()
                        process.wait(timeout=5)
                        break
                    time.sleep(0.05)
                output.seek(0)
                text = output.read(100000).decode("utf-8", errors="replace")
                if reason:
                    return TestResult(
                        verdict=Verdict.BLOCKED,
                        reason=reason,
                        stdout=text,
                        duration=time.monotonic() - started,
                    )
            marker = next(
                (line for line in text.splitlines() if line.startswith("LEGACYPILOT_RESULT=")), None
            )
            if not marker:
                return TestResult(
                    verdict=Verdict.INCONCLUSIVE,
                    reason="No trusted harness result",
                    stdout=text,
                    exit_code=process.returncode,
                )
            data = json.loads(marker.split("=", 1)[1])
            verdict = Verdict.PASSED if process.returncode == 0 and data["tests_run"] else Verdict.FAILED
            if not data["tests_run"]:
                verdict = Verdict.INCONCLUSIVE
            return TestResult(
                verdict=verdict,
                reason="unittest discovery in isolated container",
                exit_code=process.returncode,
                stdout=text,
                duration=time.monotonic() - started,
                **data,
            )
        finally:
            subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=10)


def compare_baseline(baseline: dict, result: dict):
    if result["verdict"] == Verdict.FAILED:
        return Verdict.FAILED, "Tests fail after transformation"
    if result["verdict"] in {Verdict.BLOCKED, Verdict.INCONCLUSIVE}:
        return result["verdict"], result["reason"]
    if baseline["verdict"] != Verdict.PASSED:
        return Verdict.INCONCLUSIVE, "No executable passing baseline"
    if (
        baseline.get("test_ids") != result.get("test_ids")
        or baseline.get("tests_run") != result.get("tests_run")
        or result.get("skipped", 0) > baseline.get("skipped", 0)
    ):
        return Verdict.INCONCLUSIVE, "Test inventory changed or additional tests skipped"
    return Verdict.PASSED, "Same existing tests pass; equivalence beyond this coverage remains unproven"
