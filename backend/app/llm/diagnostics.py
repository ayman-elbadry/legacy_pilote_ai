from datetime import datetime, timedelta, timezone


def failure_info(exc):
    kind = getattr(exc, "kind", None) or type(exc).__name__
    category = getattr(exc, "quota_category", None)
    data = {"kind": kind, "message": str(exc)[:2000], "retry_after": getattr(exc, "retry_after", None),
            "http_status": getattr(exc, "http_status", None), "quota_category": category,
            "details": getattr(exc, "details", {})}
    if kind == "quota" and data["retry_after"] is not None:
        data["retry_available_at"] = (datetime.now(timezone.utc)+timedelta(seconds=data["retry_after"])).isoformat()
    return data
