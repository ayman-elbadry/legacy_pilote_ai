"""Read migration observations for publication; never instantiate a runner or provider."""
import ast
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from app.core.security import public_payload, safe_path
from app.database.models import Migration, Project
from app.llm.budget import consumed

ROLES = {
    "legacy_analyst": ("Analyste du code", "Repère les dépendances et les incompatibilités."),
    "migration_planner": ("Planificateur", "Ordonne les tâches et propose les critères de vérification."),
    "code_transformer": ("Transformateur", "Applique les conversions et les corrections dans la copie de travail."),
    "regression_verifier": ("Vérificateur", "Examine les changements et transmet ses observations au transformateur."),
}
STATUS = {
    "candidate_ready": "Candidat disponible", "completed": "Terminée", "blocked": "Bloquée",
    "error": "Erreur", "failed": "Échec", "paused": "En pause", "cancelled": "Annulée",
    "incomplete": "Incomplète", "human_review_required": "Revue humaine requise",
    "awaiting_approval": "En attente d’approbation", "awaiting_code_review": "En attente de revue du code",
    "created": "Créée", "queued": "En file d’attente", "running": "En cours", "analyzing": "En analyse",
    "cancel_requested": "Annulation demandée", "pause_requested": "Pause demandée",
    "static_checked": "Revue statique", "converted": "Convertie", "passed": "Réussie",
    "pending": "En attente", "excluded": "Exclue", "skipped": "Ignorée",
}
VERDICTS = {"PASSED": "Tests réussis", "INCONCLUSIVE": "Preuve insuffisante", "FAILED": "Échec",
            "BLOCKED": "Vérification bloquée", "HUMAN_REVIEW_REQUIRED": "Revue humaine requise"}


def prose(value, limit=300):
    """Only scalar publication text. Keep source code and technical payloads separate."""
    if not isinstance(value, str):
        return ""
    value = public_payload(value).strip()
    if value.startswith(("{", "[{", "[\"")):
        return ""
    value = re.split(r"""(?:LEGACYPILOT_RESULT=|\{\s*["']\w+["']\s*:|diff --git )""", value, maxsplit=1)[0]
    value = " ".join(value.replace("\\n", " ").split())
    if len(value) > limit:
        return (value[:limit].rsplit(" ", 1)[0] or value[:limit]) + "…"
    return value


def test_counts(result):
    """A missing observation or an unexecuted suite has no measured pass count."""
    if not isinstance(result, dict):
        return [None] * 5
    total = result.get("tests_run", result.get("checks"))
    if total is None or total == 0:
        return [total, None, None, None, None]
    failures, errors, skipped = (result.get(k) for k in ("failures", "errors", "skipped"))
    passed = result.get("passed")
    if passed is None and all(isinstance(n, int) for n in (total, failures, errors, skipped)):
        candidate = total - failures - errors - skipped
        passed = candidate if candidate >= 0 else None
    return [total, passed, failures, errors, skipped]


def verified_external(settings, run_id, payload):
    # Resolve only plain JSON reports in the operator's reports directory; ignore imported paths.
    root = settings.data_dir.resolve().parent / "reports"
    name = Path(payload.get("report") or "").name
    if not name.endswith(".json"):
        return {}
    try:
        path = safe_path(root, name)
        if path.stat().st_size > 10_000_000:
            return {}
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != payload.get("evidence_sha256"):
            return {}
        data = json.loads(raw)
        return data if isinstance(data, dict) and data.get("migration_id") == run_id else {}
    except (OSError, ValueError):
        return {}


def diff_sections(patch):
    """Group final unified diff by file and retain actual adjacent changed lines."""
    sections = {}
    name, in_hunk, block = None, False, None
    for line in patch.splitlines():
        if line.startswith("diff --git "):
            _, sep, last = line[11:].rpartition(" b/")
            name = last if sep else line[11:]
            sections.setdefault(name, [])
            in_hunk, block = False, None
        elif name and not in_hunk and line.startswith(("+++ ", "--- ")):
            raw = line[4:].rstrip("\t")
            if raw.startswith('"'):
                try:
                    raw = ast.literal_eval("b" + raw).decode("utf-8", errors="replace")
                except (SyntaxError, ValueError):
                    pass
            if raw.startswith(("a/", "b/")) and raw[2:] != name and not sections[name]:
                sections.pop(name)
                name = raw[2:]
                sections.setdefault(name, [])
        elif name and line.startswith("@@ "):
            in_hunk, block = True, None
        elif name and in_hunk and line[:1] in {"+", "-"}:
            if block is None:
                block = []
                sections[name].append(block)
            block.append(line)
        elif line.startswith(" "):
            block = None
    return sections


def collect(settings, store, run_id):
    item = store.get(Migration, run_id)
    project = store.get(Project, item.project_id)
    state = item.state
    final = state.get("final_report") or {}
    agents = {role: {"calls": 0, "known": 0, "tokens": 0, "tools": Counter(), "tool_time": None, "stage_time": None,
                     "decision": "", "logged": False} for role in ROLES}
    external_event = {}
    rollbacks = []
    stage_roles = {"analyze": "legacy_analyst", "plan": "migration_planner", "transform": "code_transformer",
                   "baseline": "regression_verifier", "verify": "regression_verifier"}
    starts = {}
    cursor = 0
    while batch := store.events(run_id, cursor):
        for event in batch:
            payload = event.payload or {}
            if event.agent in stage_roles:
                if event.kind == "started":
                    starts[event.agent] = event.created_at
                elif event.kind == "completed" and event.agent in starts:
                    elapsed = (event.created_at - starts.pop(event.agent)).total_seconds()
                    if elapsed >= 0:
                        stage = agents[stage_roles[event.agent]]
                        stage["stage_time"] = (stage["stage_time"] or 0) + elapsed
            agent = agents.get(event.agent)
            if agent is not None:
                agent["logged"] = True
                if event.kind == "llm":
                    agent["calls"] += 1
                    if payload.get("tokens_known", True) and isinstance(payload.get("tokens"), int):
                        agent["tokens"] += payload["tokens"]
                        agent["known"] += 1
                elif event.kind == "tool":
                    agent["tools"][payload.get("name") or "outil non nommé"] += 1
                    if isinstance(payload.get("duration"), (int, float)):
                        agent["tool_time"] = (agent["tool_time"] or 0) + payload["duration"]
                elif event.kind == "decision":
                    agent["decision"] = prose(payload.get("summary"))
            if event.agent == "external_validator" and event.kind == "validation_completed":
                external_event = {**payload, "date": event.created_at.date().isoformat()}
            if event.kind == "rollback":
                rollbacks.append(payload)
        cursor = batch[-1].id
    for decision in state.get("agent_decisions") or []:
        agent = agents.get(decision.get("agent"))
        if agent and prose(decision.get("summary")):
            agent["decision"] = prose(decision["summary"])

    patch = final.get("diff")
    if patch is None and state.get("initial_checkpoint") and item.status not in {
        "queued", "running", "analyzing", "pause_requested", "cancel_requested"
    }:
        from app.tools.git_tools import diff
        try:
            patch = diff(Path(state["repository_path"]), state["initial_checkpoint"])
        except (OSError, RuntimeError, KeyError):
            pass  # Older reports can outlive their workspace.
    changes = [row for row in state.get("code_changes", []) if not row.get("rolled_back")]
    files = diff_sections(patch or "")
    if patch is None:
        for row in changes:
            name = row.get("file")
            if name:
                files[name] = diff_sections("diff --git a/x b/x\n" + row.get("diff", "")).get("x", [])
    budget = state.get("approved_token_budget") or state.get("token_budget") or state.get("initial_token_budget")
    return {"id": item.id, "name": state.get("project_name") or project.name, "status": item.status,
            "date": item.created_at, "updated": item.updated_at, "state": state, "final": final, "agents": agents,
            "external_event": external_event, "external": verified_external(settings, run_id, external_event),
            "rollbacks": rollbacks, "files": files, "net_diff": patch is not None, "changes": changes,
            "patch": patch, "budget": budget,
            "remaining": max(0, budget - consumed(state)) if budget is not None else None}
