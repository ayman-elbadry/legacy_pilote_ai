import json
import ssl
import time
import re
from copy import deepcopy
from typing import Protocol

import httpx
from pydantic import BaseModel
from app.llm.reliable_chat import ReliableChatProvider


class ProviderError(RuntimeError):
    def __init__(self, message, retry_after=None, http_status=None, kind=None, tokens=0, quota_category=None):
        super().__init__(message)
        self.retry_after = retry_after
        self.http_status = http_status
        self.kind = kind
        self.tokens = tokens
        self.quota_category = quota_category


class LLMProvider(Protocol):
    def complete(
        self, system: str, payload: dict, schema: type[BaseModel], max_tokens: int
    ) -> tuple[BaseModel, int]: ...


class LegacyChatProvider:
    def __init__(self, settings):
        self.settings = settings

    def complete(self, system, payload, schema, max_tokens):
        cfg = self.settings
        if not cfg.llm_model:
            raise ProviderError("LLM_MODEL must be configured; no default model is assumed")
        messages = [
            {
                "role": "system",
                "content": system
                + (
                    "\nReturn JSON matching this schema: "
                    + json.dumps(schema.model_json_schema(), separators=(",", ":"))
                    if cfg.llm_provider != "groq"
                    else ""
                ),
            },
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False, separators=(",", ":"))},
        ]
        try:
            with httpx.Client(timeout=60, verify=ssl.create_default_context()) as client:
                if cfg.llm_provider == "groq":
                    if not cfg.groq_api_key:
                        raise ProviderError("GROQ_API_KEY is not configured")
                    request = dict(
                        url="https://api.groq.com/openai/v1/chat/completions",
                        headers={"Authorization": "Bearer " + cfg.groq_api_key},
                        json={
                            "model": cfg.llm_model,
                            "messages": messages,
                            "temperature": cfg.llm_temperature,
                            "max_tokens": max_tokens,
                            "tools": [
                                {
                                    "type": "function",
                                    "function": {
                                        "name": "submit_structured_result",
                                        "description": "Submit the requested response data. Project actions are data in the tools array, not native calls.",
                                        "parameters": schema.model_json_schema(),
                                    },
                                }
                            ],
                            "tool_choice": {
                                "type": "function",
                                "function": {"name": "submit_structured_result"},
                            },
                        },
                    )
                    for retry in range(cfg.llm_rate_limit_retries + 1):
                        response = client.post(**request)
                        if response.status_code != 429 or retry == cfg.llm_rate_limit_retries:
                            break
                        try:
                            delay = float(response.headers.get("retry-after", "60"))
                        except ValueError:
                            delay = 60
                        # Never spin on a request larger than the per-request allowance.
                        if delay > 60 or delay < 0:
                            break
                        time.sleep(max(1, delay))
                elif cfg.llm_provider == "ollama":
                    response = client.post(
                        cfg.ollama_base_url.rstrip("/") + "/api/chat",
                        json={
                            "model": cfg.llm_model,
                            "messages": messages,
                            "stream": False,
                            "format": schema.model_json_schema(),
                            "options": {"temperature": cfg.llm_temperature, "num_predict": max_tokens},
                        },
                    )
                else:
                    raise ProviderError("Unsupported LLM_PROVIDER; mock is test-only")
            if response.status_code == 429:
                try:
                    retry_after = float(response.headers.get("retry-after", "60"))
                except ValueError:
                    retry_after = 60
                try:
                    message = response.json().get("error", {}).get("message", "")
                    metrics = ", ".join(re.findall(r"(?:Limit|Used|Requested):\s*[0-9.]+", message))
                    category = next(
                        (name for name in ("TPM", "TPD", "RPM", "RPD") if name in message), "unspecified"
                    )
                except ValueError:
                    metrics, category = "", "unspecified"
                raise ProviderError(
                    f"LLM quota/rate limit reached ({category}; {metrics}); resume later",
                    retry_after=retry_after,
                    http_status=429,
                )
            if response.status_code >= 400:
                raise ProviderError(f"LLM request failed (HTTP {response.status_code})")
            data = response.json()
            if cfg.llm_provider == "groq":
                message = data["choices"][0]["message"]
                calls = message.get("tool_calls", [])
                if calls:
                    if len(calls) != 1 or calls[0]["function"]["name"] not in {
                        "submit_structured_result",
                        "functions.submit_structured_result",
                    }:
                        raise ProviderError("Unexpected structured response function")
                    raw = calls[0]["function"]["arguments"]
                else:
                    raw = message["content"]
                usage = data.get("usage", {}).get("total_tokens", 0)
            else:
                raw = data["message"]["content"]
                usage = data.get("prompt_eval_count", 0) + data.get("eval_count", 0)
            return schema.model_validate_json(raw), usage
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            raise ProviderError(f"LLM transport or structured output error: {type(exc).__name__}") from None


class MockLLMProvider:
    """Explicit dependency injection for automated tests, never selected by environment."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def complete(self, system, payload, schema, max_tokens):
        self.calls.append({"system": system, "payload": deepcopy(payload)})
        if not self.responses:
            raise ProviderError("Mock response queue exhausted")
        result = self.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return schema.model_validate(result), 100


ChatProvider = ReliableChatProvider
