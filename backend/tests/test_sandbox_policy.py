import json
import subprocess

from app.tools.sandbox_tools import DockerSandbox


def test_docker_policy_never_mounts_secrets_or_socket(settings, tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(DockerSandbox, "available", lambda self: True)
    monkeypatch.setattr(
        "app.tools.sandbox_tools.subprocess.run",
        lambda command, **kwargs: subprocess.CompletedProcess(command, 0),
    )

    class FinishedProcess:
        returncode = 0

        def __init__(self, command, stdout, **kwargs):
            calls.append(command)
            result = {"tests_run": 1, "failures": 0, "errors": 0, "skipped": 0, "test_ids": ["test_contract"]}
            stdout.write(("LEGACYPILOT_RESULT=" + json.dumps(result) + "\n").encode())

        def poll(self):
            return 0

    monkeypatch.setattr("app.tools.sandbox_tools.subprocess.Popen", FinishedProcess)
    result = DockerSandbox(settings).run(tmp_path)
    assert result.verdict == "PASSED"  # Test-double result only.
    command = calls[0]
    for restriction in [
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--user=65534:65534",
        "--cpus=1",
        "--memory=256m",
        "--pids-limit=64",
    ]:
        assert restriction in command
    assert not any("GROQ" in item or "docker.sock" in item for item in command)
    mounts = [command[index + 1] for index, item in enumerate(command) if item == "--mount"]
    assert len(mounts) == 2 and all(item.endswith(",readonly") for item in mounts)


def test_timeout_kills_process_and_removes_container(settings, tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(DockerSandbox, "available", lambda self: True)
    monkeypatch.setattr(
        "app.tools.sandbox_tools.subprocess.run",
        lambda command, **kwargs: calls.append(command) or subprocess.CompletedProcess(command, 0),
    )
    timestamps = iter([0, 100, 101])
    monkeypatch.setattr("app.tools.sandbox_tools.time.monotonic", lambda: next(timestamps))
    killed = []

    class HangingProcess:
        returncode = 1

        def __init__(self, *args, **kwargs):
            pass

        def poll(self):
            return None

        def kill(self):
            killed.append(True)

        def wait(self, timeout):
            return 1

    monkeypatch.setattr("app.tools.sandbox_tools.subprocess.Popen", HangingProcess)
    result = DockerSandbox(settings).run(tmp_path)
    assert result.verdict == "BLOCKED" and "timeout" in result.reason
    assert killed and calls[-1][:3] == ["docker", "rm", "-f"]
