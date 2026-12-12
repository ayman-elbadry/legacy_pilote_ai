import json
import subprocess
import sys


def run_static_analysis(root):
    reports = {}
    for tool, arguments in {
        "ruff": ["check", "--output-format", "json", "--no-cache", "--isolated", str(root)],
        "bandit": ["-r", str(root), "-f", "json", "--ignore-nosec"],
    }.items():
        try:
            result = subprocess.run(
                [sys.executable, "-m", tool, *arguments],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            # Static tools parse source; they never import or execute project code/configuration.
            reports[tool] = {
                "exit_code": result.returncode,
                "report": json.loads(result.stdout) if result.stdout else {},
                "stderr": result.stderr[:2000],
            }
        except (subprocess.TimeoutExpired, ValueError) as exc:
            reports[tool] = {"error": type(exc).__name__}
    return reports
