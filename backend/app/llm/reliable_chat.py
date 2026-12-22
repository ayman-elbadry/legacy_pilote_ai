"""JSON responses with bounded retries and secret-free request telemetry.

Project actions remain validated data; the provider never executes native tools.
"""

import json
import ssl
import time
import math

import httpx


def compact(value):
    if isinstance(value, dict):
        return {k: compact(v) for k, v in value.items() if k not in {"title", "default"}}
    if isinstance(value, list):
        return [compact(v) for v in value]
    return value


def build_messages(system, payload, schema):
    return [{"role": "system", "content": system + "\nJSON schema: " + json.dumps(compact(schema.model_json_schema()), separators=(",", ":"))},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False, separators=(",", ":"))}]


class ReliableChatProvider:
    def __init__(self, settings):
        self.settings = settings
        self.observe = lambda kind, payload: None
        self.before_request = lambda: None
        self.reserve_request = lambda messages, output_tokens, spent: output_tokens
        self.last_budget_charge = 0

    def complete(self, system, payload, schema, max_tokens):
        from app.llm.providers import LegacyChatProvider, ProviderError

        self.last_budget_charge = 0
        cfg = self.settings
        if cfg.llm_provider != "groq" or cfg.groq_response_mode == "tools":
            return LegacyChatProvider(cfg).complete(system, payload, schema, max_tokens)
        if not cfg.llm_model or not cfg.groq_api_key:
            raise ProviderError("LLM_MODEL and GROQ_API_KEY must be configured", kind="configuration")
        messages = build_messages(system, payload, schema)
        total_tokens = 0
        budget_spent = 0
        rate_retries = format_retries = transport_retries = 0
        with httpx.Client(timeout=60, verify=ssl.create_default_context()) as client:
            while True:
                from app.llm.budget import BudgetExceeded
                try:
                    self.before_request()
                    allowed_output = self.reserve_request(messages, max_tokens, budget_spent)
                except BudgetExceeded as exc:
                    exc.tokens = total_tokens
                    exc.budget_charge = budget_spent
                    raise
                body = {
                    "model": cfg.llm_model,
                    "messages": messages,
                    "temperature": cfg.llm_temperature,
                    "max_tokens": allowed_output,
                    "response_format": {"type": "json_object"},
                }
                if cfg.llm_model.startswith("qwen/"):
                    body["reasoning_effort"] = cfg.groq_reasoning_effort
                started = time.monotonic()
                try:
                    response = client.post(
                        "https://api.groq.com/openai/v1/chat/completions",
                        headers={"Authorization": "Bearer " + cfg.groq_api_key},
                        json=body,
                    )
                except httpx.TransportError as exc:
                    from app.llm.budget import request_bound
                    # A timed-out request may have been processed; reserve conservatively,
                    # without inventing reported provider usage.
                    budget_spent += request_bound(messages) + allowed_output
                    self.last_budget_charge = budget_spent
                    self.observe(
                        "request",
                        {
                            "status": None,
                            "kind": "connection",
                            "error_type": type(exc).__name__,
                            "duration": time.monotonic() - started,
                            "tokens_known": False,
                        },
                    )
                    if transport_retries < cfg.llm_transport_retries:
                        transport_retries += 1
                        self.observe("retry", {"kind": "connection", "delay_seconds": 1})
                        time.sleep(1)
                        continue
                    raise ProviderError(
                        "LLM transport or structured output error: " + type(exc).__name__,
                        kind="connection",
                        tokens=total_tokens,
                    ) from None
                try:
                    data = response.json()
                except ValueError:
                    data = {}
                reported = data.get("usage") if isinstance(data, dict) else None
                usage = reported.get("total_tokens", 0) if isinstance(reported, dict) else 0
                usage = usage if isinstance(usage, int) and not isinstance(usage, bool) and usage >= 0 else 0
                total_tokens += usage
                if usage:
                    budget_spent += usage
                elif response.status_code == 200:
                    from app.llm.budget import request_bound
                    budget_spent += request_bound(messages) + allowed_output
                self.last_budget_charge = budget_spent
                code = (data.get("error") or {}).get("code", "") if isinstance(data, dict) else ""
                safe_code = (
                    code
                    if code
                    in {
                        "tool_use_failed",
                        "json_validate_failed",
                        "rate_limit_exceeded",
                        "invalid_api_key",
                        "model_not_found",
                        "context_length_exceeded",
                    }
                    else None
                )
                self.observe(
                    "request",
                    {
                        "status": response.status_code,
                        "provider_code": safe_code,
                        "tokens": usage,
                        "tokens_known": bool(usage),
                        "duration": time.monotonic() - started,
                        "mode": "json",
                    },
                )
                if response.status_code == 429:
                    try:
                        delay = float(response.headers.get("retry-after", "60"))
                    except ValueError:
                        delay = 60
                    if not math.isfinite(delay) or delay < 0:
                        delay = 60
                    msg = (data.get("error") or {}).get("message", "") if isinstance(data, dict) else ""
                    category = next(
                        (name for name in ["TPD", "RPD", "TPM", "RPM"] if name in msg), "unspecified"
                    )
                    if (
                        rate_retries < cfg.llm_rate_limit_retries
                        and 0 <= delay <= 60
                        and category not in {"TPD", "RPD"}
                    ):
                        rate_retries += 1
                        self.observe(
                            "retry",
                            {"kind": "quota", "quota_category": category, "delay_seconds": max(1, delay)},
                        )
                        time.sleep(max(1, delay))
                        continue
                    raise ProviderError(
                        "LLM quota/rate limit reached (" + category + "); resume later",
                        retry_after=delay,
                        http_status=429,
                        kind="quota",
                        quota_category=category,
                        tokens=total_tokens,
                    )
                if response.status_code >= 400:
                    kind = (
                        "format"
                        if safe_code in {"tool_use_failed", "json_validate_failed"}
                        else "context" if safe_code == "context_length_exceeded" or response.status_code == 413 else "provider_http"
                    )
                    if kind == "format" and format_retries < cfg.llm_structured_retries:
                        format_retries += 1
                        messages.append(
                            {
                                "role": "user",
                                "content": "Previous generation violated the JSON contract. Return only the required JSON object; project actions belong in tools as data.",
                            }
                        )
                        self.observe("retry", {"kind": "format", "delay_seconds": 0})
                        continue
                    raise ProviderError(
                        f"LLM request failed (HTTP {response.status_code}; {safe_code or 'detail unavailable'})",
                        http_status=response.status_code,
                        kind=kind,
                        tokens=total_tokens,
                    )
                try:
                    raw = data["choices"][0]["message"]["content"]
                    result = schema.model_validate_json(raw)
                except ValueError, KeyError, TypeError, IndexError:
                    self.observe("validation_error", {"kind": "format", "tokens": usage})
                    if format_retries < cfg.llm_structured_retries:
                        format_retries += 1
                        messages.append(
                            {
                                "role": "user",
                                "content": "Invalid structured response. Use exactly the given schema, no extra fields. Return JSON only.",
                            }
                        )
                        continue
                    raise ProviderError(
                        "LLM transport or structured output error: invalid JSON/schema",
                        kind="format",
                        tokens=total_tokens,
                    ) from None
                return result, total_tokens
