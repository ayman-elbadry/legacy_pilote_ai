"""Atomic sidecar state and a real quota probe, excluded from the experiment."""

import json
import ssl
from datetime import datetime, timedelta, timezone
from pathlib import Path
import httpx


def atomic_json(path, data):
    path = Path(path)
    temporary = path.with_name(path.name + ".pending")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def quota_probe(settings):
    now = datetime.now(timezone.utc)
    result = {
        "checked_at": now.isoformat(),
        "scope": "Quota diagnostic, not an experimental observation",
        "available": False,
    }
    body = {
        "model": settings.llm_model,
        "messages": [{"role": "user", "content": "Return the JSON object {}."}],
        "max_tokens": 32,
        "temperature": settings.llm_temperature,
        "response_format": {"type": "json_object"},
    }
    if settings.llm_model.startswith("qwen/"):
        body["reasoning_effort"] = settings.groq_reasoning_effort
    try:
        response = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": "Bearer " + settings.groq_api_key},
            json=body,
            verify=ssl.create_default_context(),
            timeout=30,
        )
        result["http_status"] = response.status_code
        data = response.json()
        result["tokens_reported"] = data.get("usage", {}).get("total_tokens")
        if response.status_code == 200:
            result["available"] = True
        elif response.status_code == 429:
            msg = (data.get("error") or {}).get("message", "")
            result["quota_category"] = next(
                (k for k in ["TPD", "RPD", "TPM", "RPM"] if k in msg), "unspecified"
            )
            try:
                delay = float(response.headers.get("retry-after", "600"))
            except ValueError:
                delay = 600
            result["retry_after_seconds"] = max(1, delay)
            result["next_check_not_before"] = (now + timedelta(seconds=max(1, delay))).isoformat()
        else:
            result["error"] = "Provider HTTP error; body not retained"
    except httpx.HTTPError, ValueError:
        result["error"] = "Connection or provider JSON error; no raw response retained"
    return result
