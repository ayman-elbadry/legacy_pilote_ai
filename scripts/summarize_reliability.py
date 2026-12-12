"""Describe actual trial denominators; no blocked observation is a success."""

import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def summarize():
    directory = ROOT / "experiments/reliability-v2"
    study = json.loads((directory / "study.json").read_text(encoding="utf-8"))
    rows = []
    for item in study["runs"]:
        r = json.loads((directory / item["report"]).read_text(encoding="utf-8"))
        provider = [e for e in r["events"] if e["agent"] == "provider"]
        checks = [
            e["payload"]["result"]
            for e in r["events"]
            if e["kind"] == "tool"
            and e["payload"].get("name") == "run_unit_tests"
            and e["payload"].get("status") == "ok"
            and e["payload"].get("arguments", {}).get("version") == "3"
        ]
        if not checks:
            checks = r.get("tests", [])
        executed = (r.get("baseline") or {}).get("verdict") == "PASSED" and any(
            t.get("tests_run", 0) > 0 for t in checks
        )
        tokens = sum(e["payload"]["tokens"] for e in r["events"] if e["kind"] == "llm")
        assert tokens == r["tokens"]
        failures = [t for t in checks if t["verdict"] == "FAILED" and t.get("tests_run", 0) > 0]
        rows.append(
            {
                **{key: item[key] for key in ["repetition", "fixture", "configuration", "id", "outcome"]},
                "status": r["status"],
                "success": item["outcome"] == "success",
                "target_executed": executed,
                "fully_evaluable": item["outcome"] in {"success", "functional_failure"},
                "tokens_reported": tokens,
                "wall_seconds": r["elapsed_from_creation_seconds"],
                "corrections_attempted": sum(max(t["attempts"] - 1, 0) for t in r["plan"]),
                "regression_observed": bool(failures),
                "quota_events": sum(
                    e["kind"] == "request" and e["payload"].get("status") == 429 for e in provider
                ),
                "connection_events": sum(
                    e["kind"] == "request" and e["payload"].get("kind") == "connection" for e in provider
                ),
                "format_events": sum(
                    e["kind"] == "validation_error"
                    or e["payload"].get("provider_code") in {"tool_use_failed", "json_validate_failed"}
                    for e in provider
                ),
                "llm_calls": sum(e["kind"] == "llm" for e in r["events"]),
                "provider_requests": sum(e["kind"] == "request" for e in provider),
                "tree_sitter_tool_calls": sum(
                    e["kind"] == "tool" and e["payload"].get("name") == "parse_with_tree_sitter"
                    for e in r["events"]
                ),
            }
        )
        if item["configuration"] == "D":
            assert rows[-1]["tree_sitter_tool_calls"] == 0
        if item["configuration"] == "E":
            assert tokens == 0 and not provider
    grouped = []
    for c in "ABCDE":
        values = [r for r in rows if r["configuration"] == c]
        n = len(values)
        success = sum(r["success"] for r in values)
        executed = sum(r["target_executed"] for r in values)
        evaluable = sum(r["fully_evaluable"] for r in values)
        counts = Counter(r["outcome"] for r in values)
        blocked = sum(counts[k] for k in ["security_block", "technical_block", "provider_error"])
        grouped.append(
            {
                "configuration": c,
                "observations": n,
                "successes": success,
                "outcomes": dict(counts),
                "target_executed": executed,
                "fully_evaluable": evaluable,
                "global_success_rate": success / n if n else None,
                "block_rate": blocked / n if n else None,
                "conditional_success_given_execution": success / executed if executed else None,
                "conditional_success_given_evaluable": success / evaluable if evaluable else None,
                "tokens_reported": sum(r["tokens_reported"] for r in values),
                "wall_seconds": sum(r["wall_seconds"] for r in values),
                "repetitions": {
                    str(rep): {
                        "n": sum(r["repetition"] == rep for r in values),
                        "successes": sum(r["success"] and r["repetition"] == rep for r in values),
                    }
                    for rep in [1, 2, 3]
                },
            }
        )
    summary = {
        "complete": len(rows) == 75 and not study.get("unexecuted"),
        "observations": len(rows),
        "planned": 75,
        "unexecuted": len(study.get("unexecuted", [])),
        "configurations": grouped,
        "rows": rows,
        "quota_stop": study.get("quota_stop"),
        "additional_quota_stops": study.get("additional_quota_stops", []),
        "denominators": {
            "global": "successes / all observed trials; unexecuted plans excluded and reported separately",
            "blocked": "security + technical + provider blocks / all observed trials",
            "conditional_execution": "successes / trials with passing real baseline and at least one real target test process; includes partial trials later blocked",
            "conditional_evaluable": "successes / terminal success or functional failure only; excludes unresolved blocks and can be misleading at very small n",
        },
    }
    (directory / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if rows:
        with (directory / "results.csv").open("w", encoding="utf-8", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print(
        json.dumps(
            {
                "observations": len(rows),
                "unexecuted": summary["unexecuted"],
                "by_configuration": [
                    {k: r[k] for k in ["configuration", "observations", "successes", "outcomes"]}
                    for r in grouped
                ],
            }
        )
    )
    return summary


if __name__ == "__main__":
    summarize()
