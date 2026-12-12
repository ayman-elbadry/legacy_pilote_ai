"""Bound prompt evidence; full observations remain in the event store."""

import json


def project_context(analysis):
    """Keep complete file names and an explicitly bounded structural preview."""
    data = {key: analysis.get(key) for key in ("files", "metrics", "risk", "missing_information", "parser")}
    data["inventory_preview"] = []
    for item in analysis.get("inventory", []):
        entry = {k: item.get(k) for k in ("file", "python3_syntax", "tree_sitter_errors")}
        entry["symbols"] = item.get("symbols", [])[:4]
        if len(json.dumps(data)) + len(json.dumps(entry)) > 6500:
            break
        data["inventory_preview"].append(entry)
    data["issues"] = [
        {k: i[k] for k in ("file", "line", "kind", "risk")} for i in analysis.get("issues", [])[:60]
    ]
    data["dependencies_preview"] = analysis.get("dependency_graph", [])[:30]
    data["preview_limits"] = {
        "inventory_total": len(analysis.get("inventory", [])),
        "issues_total": len(analysis.get("issues", [])),
        "notice": "Preview may be incomplete; all deterministic evidence remains in analysis_report. Read/parse individual files when needed.",
    }
    return data


def compact_schema(value):
    if isinstance(value, dict):
        return {k: compact_schema(v) for k, v in value.items() if k not in {"title", "default"}}
    if isinstance(value, list):
        return [compact_schema(v) for v in value]
    return value


def test_evidence(result):
    if not result:
        return None
    keys = {"verdict", "reason", "tests_run", "failures", "errors", "skipped", "test_ids", "python_version"}
    data = {key: value for key, value in result.items() if key in keys}
    if result.get("stderr"):
        data["stderr"] = result["stderr"][-3500:]
        data["stderr_truncated"] = len(result["stderr"]) > 3500
    return data


def small_sources(agent, files, maximum=12000):
    sources = {}
    for file in files:
        if not file.endswith(".py"):
            continue
        value = agent.tool("read_source_file", file=file)
        if sum(len(s) for s in sources.values()) + len(value) > maximum:
            break
        sources[file] = value
    return sources
