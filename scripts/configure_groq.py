"""Configure a local Groq secret through hidden input and verify the real provider."""

import getpass
import json
import re
import ssl
import subprocess
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import Settings
from app.llm.providers import ChatProvider
from app.schemas.domain import AgentDecision


def update_environment(path, values):
    text = (
        path.read_text(encoding="utf-8-sig")
        if path.exists()
        else (ROOT / ".env.example").read_text(encoding="utf-8-sig")
    )
    for name, value in values.items():
        line = name + "=" + value
        if re.search(r"^" + name + "=", text, flags=re.MULTILINE):
            text = re.sub(r"^" + name + r"=.*$", lambda _: line, text, flags=re.MULTILINE)
        else:
            text = text.rstrip() + "\n" + line + "\n"
    path.write_text(text, encoding="utf-8")


def main():
    ignored = subprocess.run(["git", "check-ignore", "-q", ".env"], cwd=ROOT)
    if ignored.returncode != 0:
        raise RuntimeError("Refusing to store a secret: .env must be ignored by Git")
    warnings.simplefilter("error", getpass.GetPassWarning)
    existing = Settings(_env_file=ROOT / ".env").groq_api_key if (ROOT / ".env").exists() else ""
    key = existing or getpass.getpass("Groq API key (hidden): ").strip()
    if not re.fullmatch(r"gsk_[A-Za-z0-9]+", key):
        raise ValueError("Unexpected API key format")
    update_environment(ROOT / ".env", {"LLM_PROVIDER": "groq", "GROQ_API_KEY": key})
    report = {"date": datetime.now(timezone.utc).isoformat(), "provider": "groq"}
    try:
        with httpx.Client(timeout=30, verify=ssl.create_default_context()) as client:
            response = client.get(
                "https://api.groq.com/openai/v1/models", headers={"Authorization": "Bearer " + key}
            )
        report["models_http_status"] = response.status_code
        if response.status_code != 200:
            raise RuntimeError("Groq models request failed: HTTP " + str(response.status_code))
        models = {item["id"] for item in response.json()["data"] if item.get("active", True)}
        previous = Settings(_env_file=ROOT / ".env").llm_model
        candidates = [
            previous,
            "qwen/qwen3.8-27b",
            "openai/gpt-oss-20b",
            "openai/gpt-oss-120b",
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
        ]
        selected = next((name for name in candidates if name and name in models), None)
        if not selected:
            raise RuntimeError("No compatible configured model found in the account catalog")
        update_environment(ROOT / ".env", {"LLM_MODEL": selected})
        config = Settings(_env_file=ROOT / ".env")
        result, usage = ChatProvider(config).complete(
            "Connection check. Return JSON only, with summary equal to 'Connection verified' and no tool requests.",
            {"purpose": "LegacyPilot AI connection check", "repository_data": "none"},
            AgentDecision,
            1024,
        )
        report.update(status="PASSED", model=selected, tokens=usage, structured_output_valid=True)
    except Exception as exc:
        report.update(status="FAILED", error_type=type(exc).__name__)
        # Deliberately omit exception strings, response bodies and all request headers.
    destination = ROOT / "reports" / "groq-connection.json"
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report), flush=True)
    return 0 if report["status"] == "PASSED" else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, RuntimeError, getpass.GetPassWarning) as exc:
        print("Configuration stopped: " + type(exc).__name__, flush=True)
        raise SystemExit(1) from None
