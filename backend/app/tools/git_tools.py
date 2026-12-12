import os
import subprocess
from pathlib import Path


def git(root: Path, *arguments):
    # Arguments are constructed by the application; no shell, hooks or source config are accepted.
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(
        [
            "git",
            "-c",
            "safe.directory=" + str(root.resolve()),
            "-c",
            "core.hooksPath=" + os.devnull,
            "-c",
            "user.name=LegacyPilot",
            "-c",
            "user.email=local@legacypilot.invalid",
            "-c",
            "commit.gpgsign=false",
            *arguments,
        ],
        cwd=root,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    if result.returncode:
        raise RuntimeError(result.stderr[:1000])
    return result.stdout.strip()


def initialize_git(root):
    git(root, "init")
    git(root, "config", "core.autocrlf", "false")
    return checkpoint(root, "Imported baseline")


def checkpoint(root, message):
    git(root, "add", "--all", "--force", "--", ".")
    git(root, "commit", "--allow-empty", "-m", message)
    return git(root, "rev-parse", "HEAD")


def rollback(root, commit):
    if len(commit) != 40 or any(c not in "0123456789abcdef" for c in commit):
        raise ValueError("Invalid checkpoint")
    git(root, "reset", "--hard", commit)
    git(root, "clean", "-fd")


def diff(root, base=None):
    return git(root, "diff", "--no-ext-diff", "--no-textconv", base or "HEAD", "--", ".")
