"""Package raw original and reproduced semantics evidence without credentials."""

import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def package(report_path, label):
    r = json.loads(report_path.read_text(encoding="utf-8"))
    assert r["final"]["verdict"] == "PASSED"
    assert r["baseline"]["tests_run"] == 3 and r["baseline"]["verdict"] == "PASSED"
    assert any(t.get("failures") == 2 for t in r["tests"])
    output = ROOT / "deliverables/defense" / label
    output.mkdir(parents=True, exist_ok=True)

    def dump(name, data):
        p = output / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            data if isinstance(data, str) else json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    for p in (ROOT / "datasets/fixtures/semantics").glob("*.py"):
        dump("code_before/" + p.name, p.read_text(encoding="utf-8"))
    dump("baseline.json", r["baseline"])
    dump("approved_plan.json", r["plan"])
    dump("approval_events.json", [e for e in r["events"] if e["kind"] in ["plan_review", "approve"]])
    dump("first_patch.json", r["changes"][0])
    dump("first_patch.diff", r["changes"][0]["diff"])
    dump("two_regressions.json", next(t for t in r["tests"] if t.get("failures") == 2))
    dump(
        "verifier_feedback.json",
        [
            e
            for e in r["events"]
            if e["agent"] == "regression_verifier" and e["kind"] in ["decision", "verdict"]
        ],
    )
    dump("groq_correction.json", r["changes"][-1])
    dump("code_after/semantics.py", r["changes"][-1]["new"])
    dump("final_tests.json", r["final"]["global_tests"])
    dump("git.diff", r["final"]["diff"])
    dump("four_agent_traces.json", r["events"])
    dump("full_report.json", r)
    dump(
        "README.md",
        f"# Preuve réelle semantics — {label}\n\nMigration {r['migration_id']}. Baseline Python 2.7.18, deux régressions Python 3, correction Groq et tests finaux. Les fichiers sont des preuves enregistrées ; leur lecture n’exécute pas le projet. Les événements d’approbation indiquent une revue développeur autorisée pour cette fixture. La vidéo du dossier parent montre l’application sur ces données. Le mode local n’est pas une isolation de sécurité.\n",
    )
    hashes = {
        p.relative_to(output).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(output.rglob("*"))
        if p.is_file() and p.name != "checksums.json"
    }
    dump("checksums.json", hashes)
    shutil.make_archive(str(output), "zip", output)
    return {
        "label": label,
        "migration_id": r["migration_id"],
        "path": output.relative_to(ROOT).as_posix(),
        "tokens": r["tokens"],
    }


def main():
    items = [
        package(
            ROOT / "experiments/local-runs/b4d512be-15c9-4478-8578-f8c880063201.json", "semantics_original"
        )
    ]
    study = ROOT / "experiments/reliability-v2/study.json"
    if study.exists():
        s = json.loads(study.read_text(encoding="utf-8"))
        candidate = next(
            (
                r
                for r in s["runs"]
                if r["fixture"] == "semantics" and r["configuration"] == "C" and r["outcome"] == "success"
            ),
            None,
        )
        if candidate:
            items.append(package(study.parent / candidate["report"], "semantics_reproduced"))
    if len(items) == 1:
        pilots = list((ROOT / "experiments/reliability-v2/pilot").glob("*.json"))
        if pilots:
            items.append(package(pilots[0], "semantics_reproduced"))
    (ROOT / "reports/defense-evidence.json").write_text(
        json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(items))


if __name__ == "__main__":
    main()
