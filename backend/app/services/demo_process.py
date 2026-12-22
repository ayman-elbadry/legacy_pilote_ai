"""Supervise one explicitly requested external desktop action across API restarts."""
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


def write_status(folder, status):
    temporary = folder / "status.tmp"
    temporary.write_text(json.dumps(status, ensure_ascii=False), encoding="utf-8")
    temporary.replace(folder / "status.json")


def supervise(folder):
    request = json.loads((folder / "request.json").read_text(encoding="utf-8"))
    start = time.monotonic()
    status = {"status": "starting", "started_at": datetime.now(timezone.utc).isoformat()}
    try:
        with (folder / "stdout.log").open("wb") as out, (folder / "stderr.log").open("wb") as err:
            process = subprocess.Popen(request["arguments"], cwd=folder / "app", env=dict(os.environ),
                                       stdin=subprocess.DEVNULL, stdout=out, stderr=err, shell=False)
            try:
                status.update(status="running", pid=process.pid)
                write_status(folder, status)
                status["returncode"] = process.wait(timeout=request["timeout"])
                status["status"] = "finished" if process.returncode == 0 else "failed"
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
        if request["action"] in {"business", "gui"}:
            business = request["action"] == "business"
            path = "business.json" if business else "gui/GUI_RESULTS.json"
            if not (folder / path).is_file():
                raise ValueError("Rapport incomplet. Consulter la sortie et les erreurs de cette exécution.")
            report = json.loads((folder / path).read_text(encoding="utf-8"))
            cases = report["observations" if business else "checks"]
            ids = [case["test" if business else "check"] for case in cases]
            passed = sum(case["status"] == "passed" for case in cases)
            identical = sorted(ids) == sorted(request["expected_ids"])
            status.update(passed=passed, total=len(cases), identical_cases=identical)
            if not identical or passed != len(cases):
                status["status"] = "failed"
            if not business:
                status["captures"] = [name for name in request["capture_names"] if (folder / "gui" / name).is_file()]
    except subprocess.TimeoutExpired:
        status.update(status="timeout", error="Délai maximal atteint.")
    except Exception as exc:
        status.update(status="failed", error=str(exc))
    status["seconds"] = round(time.monotonic() - start, 2)
    write_status(folder, status)


if __name__ == "__main__":
    supervise(Path(sys.argv[1]).resolve(strict=True))
