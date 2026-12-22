"""Per-migration local accounting, independent from provider quotas."""
import hashlib
import json

PRESETS = (30000, 100000, 200000, 500000)


class BudgetExceeded(RuntimeError):
    def __init__(self, message, *, kind="local_budget", details=None, tokens=0):
        super().__init__(message)
        self.kind, self.details, self.tokens = kind, details or {}, tokens


def effective_budget(state, default):
    return state.get("approved_token_budget") or state.get("token_budget") or default


def consumed(state):
    return max(state.get("token_usage", 0), state.get("token_budget_used", 0))


def request_bound(messages):
    # UTF-8 bytes are an intentionally conservative upper bound, not a tokenizer estimate.
    return len(json.dumps(messages, ensure_ascii=False, separators=(",", ":")).encode()) + 256


def check_request(state, limit, messages, output_tokens, agent, spent=0, context_window=None):
    bound = request_bound(messages)
    used = consumed(state) + spent
    details = {"status": "pending", "agent": agent, "limit": limit, "consumed": used, "remaining": max(0, limit-used),
               "input_token_upper_bound": bound, "minimum_output_tokens": 256,
               "preferred_output_tokens": output_tokens, "required_for_next_call": bound+256,
               "minimum_total_budget": used+bound+256, "recommended_total_budget": used+bound+output_tokens,
               "estimation_method": "conservative_utf8_byte_upper_bound",
               "request_sha256": hashlib.sha256(json.dumps(messages, ensure_ascii=False, sort_keys=True).encode()).hexdigest()}
    state["budget_diagnostics"] = details
    if context_window and bound+256 > context_window:
        raise BudgetExceeded("Structured request exceeds the configured model context window", kind="context", details=details, tokens=spent)
    if limit-used < bound+256:
        raise BudgetExceeded("Token budget insufficient for next structured call", details=details, tokens=spent)
    return min(output_tokens, limit-used-bound, context_window-bound if context_window else output_tokens)


def overview(state, default):
    limit = effective_budget(state, default)
    diagnostic = state.get("budget_diagnostics")
    next_call = diagnostic if (diagnostic or {}).get("status") != "completed" and state.get("status") not in {"completed", "candidate_ready", "cancelled"} else None
    return {"initial": state.get("initial_token_budget", state.get("token_budget") or default),
            "limit": limit, "reported_consumed": state.get("token_usage", 0), "accounted_consumed": consumed(state),
            "remaining": max(0, limit-consumed(state)), "next_call": next_call,
            "provider_quotas_unchanged": True}
