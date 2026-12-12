"""Summarize recorded evidence only. Missing, blocked and failed runs stay visible."""

import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def summarize():
    matrix = json.loads((ROOT / "experiments/local_matrix.json").read_text(encoding="utf-8"))
    rows = []
    for fixture, config in matrix["order"]:
        item = matrix["runs"].get(fixture + ":" + config)
        if not item:
            continue
        report = json.loads((ROOT / "experiments" / item["report"]).read_text(encoding="utf-8"))
        baseline = report.get("baseline") or {}
        final = report.get("final") or {}
        tests = report.get("tests", [])
        events = report["events"]
        tool_tests = [
            e["payload"]["result"]
            for e in events
            if e["kind"] == "tool"
            and e["payload"].get("name") == "run_unit_tests"
            and e["payload"].get("status") == "ok"
            and e["payload"].get("arguments", {}).get("version") == "3"
        ]
        # Include additional real test executions requested by a verifier's tool loop.
        checks = tool_tests if tool_tests else tests
        event_tokens = sum(e["payload"]["tokens"] for e in events if e["kind"] == "llm")
        assert event_tokens == report["tokens"], "Spent provider tokens must not be lost on resume"
        attempts = sum(task["attempts"] for task in report["plan"])
        failed_checks = [test for test in checks if test["verdict"] == "FAILED" and test.get("tests_run", 0)]
        row = {
            "fixture": fixture,
            "configuration": config,
            "migration_id": report["migration_id"],
            "status": report["status"],
            "final_verdict": final.get("verdict", "UNFINISHED"),
            "baseline_verdict": baseline.get("verdict", "NOT_RUN"),
            "baseline_tests": baseline.get("tests_run", 0),
            "target_test_executions": sum(test.get("tests_run", 0) for test in checks)
            + (final.get("global_tests") or {}).get("tests_run", 0),
            "target_process_invocations": sum(bool(test.get("tests_run")) for test in checks)
            + bool((final.get("global_tests") or {}).get("tests_run")),
            "success": final.get("verdict") == "PASSED",
            "regression_observed": baseline.get("verdict") == "PASSED" and bool(failed_checks),
            "first_failed_assertions": failed_checks[0].get("failures", 0) if failed_checks else 0,
            "first_runtime_errors": failed_checks[0].get("errors", 0) if failed_checks else 0,
            "correction_attempts": sum(max(task["attempts"] - 1, 0) for task in report["plan"]),
            "attempts": attempts,
            "tokens": event_tokens,
            "execution_seconds": round(report["elapsed_from_creation_seconds"], 4),
            "original_engine_recorded_seconds": round(report["execution_time"], 4),
            "last_invocation_wall_seconds": round(report["wall_seconds"], 4),
            "llm_calls": sum(e["kind"] == "llm" for e in events),
            "tree_sitter_tool_calls": sum(
                e["kind"] == "tool" and e["payload"].get("name") == "parse_with_tree_sitter" for e in events
            ),
            "blocked_reason": (final.get("reason") or (report["errors"][-1] if report["errors"] else ""))
            if report["status"] == "blocked"
            else "",
        }
        if config == "E":
            assert row["tokens"] == 0 and row["llm_calls"] == 0
        if config == "D":
            assert row["tree_sitter_tool_calls"] == 0
        rows.append(row)
    grouped = []
    for config in "ABCDE":
        values = [row for row in rows if row["configuration"] == config]
        grouped.append(
            {
                "configuration": config,
                "observations": len(values),
                "successes": sum(row["success"] for row in values),
                "regressions_observed": sum(row["regression_observed"] for row in values),
                "blocked": sum(row["status"] == "blocked" for row in values),
                "correction_attempts": sum(row["correction_attempts"] for row in values),
                "tokens": sum(row["tokens"] for row in values),
                "execution_seconds": round(sum(row["execution_seconds"] for row in values), 3),
            }
        )
    summary = {
        "matrix_finished": bool(matrix.get("finished_at")),
        "planned": 25,
        "observations": len(rows),
        "status_counts": dict(Counter(row["status"] for row in rows)),
        "configurations": grouped,
        "rows": rows,
        "limitations": matrix["limitations"]
        + [
            "Audit allowlist can block a behaviorally correct but structurally different LLM patch before execution",
            "D combines absence of Tree-sitter with a less capable AST-only legacy detector; not a pure parser-quality test",
            "Skipped/blocked observations are not counted as migration successes",
            "Regression observed means a failing covered check after a passing baseline, not an estimate of all behavior changes",
            "Correction attempts are retries, not necessarily successful repairs; times include provider waits",
            "No monetary cost inferred from tokens; no project-test coverage measured",
            "Tokens sum provider-reported successful structured responses; failed HTTP/invalid responses without usable usage have unknown token consumption",
            "Test execution counts include additional verifier-requested processes recorded in tool events, not only task-level test summaries",
            "Study durations use actual migration-creation and report-measurement wall timestamps. The original engine elapsed counter lost pre-approval time; it is retained separately and was fixed after the study.",
        ],
    }
    (ROOT / "experiments/local_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if rows:
        with (ROOT / "experiments/local_results.csv").open("w", encoding="utf-8", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print(json.dumps({"observations": len(rows), "configurations": grouped}, ensure_ascii=False))
    return summary


if __name__ == "__main__":
    summarize()
