import json
import os
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path


def clean_environment(executable: str):
    result = {
        name: os.environ[name]
        for name in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG")
        if name in os.environ
    }
    result.update(PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    result["PATH"] = (
        str(Path(executable).parent)
        + os.pathsep
        + os.path.join(os.environ.get("SYSTEMROOT", "/usr"), "System32")
    )
    return result


@lru_cache(maxsize=16)
def probe(path: str):
    executable = Path(path).expanduser()
    if not executable.is_file() or executable.suffix.lower() not in {".exe", ""}:
        return None
    try:
        result = subprocess.run(
            [
                str(executable.resolve()),
                "-E",
                "-s",
                "-S",
                "-B",
                "-c",
                "import json,sys; print(json.dumps({'version':list(sys.version_info[:3]),'path':sys.executable}))",
            ],
            shell=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8,
            env=clean_environment(str(executable)),
        )
        if result.returncode:
            return None
        return json.loads(result.stdout.strip())
    except OSError, subprocess.TimeoutExpired, ValueError:
        return None


def discover(settings):
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    candidates = {
        "2.7": [
            settings.python2_path,
            str(local / "LegacyPilot Python27" / "python.exe"),
            "C:/Python27/python.exe",
            shutil.which("python2.7"),
            shutil.which("python2"),
        ],
        "3": [settings.python3_path, sys.executable, shutil.which("python3"), shutil.which("python")],
    }
    selected = {}
    for target, paths in candidates.items():
        for path in dict.fromkeys(value for value in paths if value):
            info = probe(path)
            if info and (
                (target == "2.7" and info["version"][:2] == [2, 7])
                or (target == "3" and info["version"][0] == 3)
            ):
                selected[target] = {**info, "available": True}
                break
        selected.setdefault(target, {"available": False, "path": None, "version": None})
    return selected
