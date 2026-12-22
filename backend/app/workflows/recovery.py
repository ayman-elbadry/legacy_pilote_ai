"""Recover already-recorded agent output, never regenerate or authorize code."""
import hashlib

from app.core.security import safe_path
from app.schemas.domain import PatchProposal, SourceEdit
from app.tools.patch_tools import apply_proposal
from app.tools.tree_sitter_tools import read_source


class RecoveryConflict(ValueError):
    kind = "workspace_conflict"


def restore_recorded_patch(ctx, state):
    try:
        _restore_recorded_patch(ctx, state)
    except (ValueError, OSError, SyntaxError) as exc:
        raise RecoveryConflict(str(exc)) from None


def _restore_recorded_patch(ctx, state):
    if not state.get("human_approval") or not state.get("migration_plan"):
        return
    task = state["migration_plan"][state["current_task"]]
    changes = [row for row in state.get("code_changes", []) if row["task"] == task["id"] and
               row["attempt"] == task["attempts"] and not row.get("rolled_back")]
    edits, virtual = [], {}
    for row in changes:
        name = row["file"]
        safe_path(ctx.root, name)
        if hashlib.sha256(row["new"].encode()).hexdigest() != row["sha256"]:
            raise ValueError("Saved agent patch hash differs; independent inspection required")
        current = virtual.get(name, read_source(ctx.root, name))
        if current == row["new"]:
            continue
        if current != row["old"]:
            raise ValueError("Workspace differs from recorded agent patch; no files overwritten")
        edits.append(SourceEdit(file=name, old=row["old"], new=row["new"]))
        virtual[name] = row["new"]
    if edits:
        apply_proposal(ctx.root, PatchProposal(summary="Restore exact persisted agent output after an old resource-block rollback", edits=edits), task["files"])
        ctx.event("workflow", "saved_patch_restored", {"files": sorted(virtual), "checkpoint": state.get("task_checkpoint"),
                                                        "source": "recorded_agent_output", "new_llm_calls": 0})
