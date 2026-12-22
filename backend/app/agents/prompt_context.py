"""Bound prompt evidence; full observations remain in the event store."""

import json
import hashlib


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


def static_project_context(analysis):
    seen, issues = set(), []
    for row in analysis.get("issues", []):
        key = (row["file"], row["kind"])
        if key not in seen:
            seen.add(key)
            issues.append({key: row[key] for key in ("file", "kind", "risk")})
    return {"files": analysis.get("files", []), "metrics": analysis.get("metrics", {}),
            "parser": analysis.get("parser"), "modules": [{"file": row["file"], "sha256": row.get("sha256"),
                "syntax": row.get("python3_syntax"), "symbols": [symbol["name"] for symbol in row.get("symbols", [])[:5]]}
                for row in analysis.get("inventory", [])], "issues": issues[:28],
            "dependencies": [{"source": row["source"], "local": row.get("resolved_files", [])}
                             for row in analysis.get("dependency_graph", []) if row.get("resolved_files")][:24],
            "limits": "Deduplicated issue and symbol preview; complete evidence remains in analysis_report. No execution."}


def bounded_observation(name, value, maximum=1400):
    if name == "scan_repository" and isinstance(value, dict):
        return static_project_context(value)
    raw = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    if len(raw) <= maximum:
        return value
    return {"preview": raw[:maximum], "truncated": True, "original_characters": len(raw),
            "sha256": hashlib.sha256(raw.encode()).hexdigest(),
            "notice": "Bounded read-only preview; full result recorded in the event log. State uncertainties."}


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
