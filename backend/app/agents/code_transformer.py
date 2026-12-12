from app.agents.base_agent import BaseAgent
from app.schemas.domain import PatchProposal, SourceEdit


class CodeTransformer(BaseAgent):
    name = "code_transformer"
    role = """Produce minimal exact-context Python source edits, only for the task's allowed files.
Use verifier feedback to fix regressions. Preserve features; never change tests or assertions.
Use remembered failed patches to select a different repair. Do not add dependencies implicitly."""
    role += "\nRepair only the failing expression or API call. Preserve algorithm, names, imports and IO structure. Prefer a one-line edit; do not replace a function with a comprehension or switch input APIs when a direct compatibility method exists."
    allowed = frozenset(
        {"read_source_file", "parse_with_tree_sitter", "deterministic_migration", "apply_patch"}
    )

    def run(self, state):
        task = state["migration_plan"][state["current_task"]]
        if task["attempts"] > 1 and state.get("configuration") in {"C", "D"}:
            base_edits = []
            for file in task["files"]:
                source = self.tool("read_source_file", file=file)
                converted = self.tool("deterministic_migration", source=source)
                if converted != source:
                    base_edits.append(SourceEdit(file=file, old=source, new=converted))
            if base_edits:
                self.tool(
                    "apply_patch",
                    proposal=PatchProposal(
                        summary="Reapply deterministic base before repair", edits=base_edits
                    ).model_dump(),
                    allowed_files=task["files"],
                )
            self._read_cache.clear()
        sources = {file: self.tool("read_source_file", file=file) for file in task["files"]}
        for file in sources:
            if state.get("configuration") not in {"A", "D", "E"}:
                self.tool("parse_with_tree_sitter", file=file)
        needs_llm = task["attempts"] > 1 or state.get("configuration") == "A"
        if not needs_llm:
            try:
                edits = []
                for file, source in sources.items():
                    transformed = self.tool("deterministic_migration", source=source)
                    if source != transformed:
                        edits.append(SourceEdit(file=file, old=source, new=transformed))
                proposal = PatchProposal(summary="Targeted Fissix Python migration", edits=edits)
            except Exception as exc:
                if state.get("configuration") == "E":
                    raise ValueError("Fissix-only conversion failed: " + type(exc).__name__) from None
                state.setdefault("previous_errors", []).append(str(exc)[:1000])
                needs_llm = True
        if needs_llm:
            proposal = self.ask(
                state,
                {
                    "task": task,
                    "sources": sources,
                    "feedback": state.get("previous_errors", [])[-4:],
                    "failed_patches": self.context.store.recall(state["migration_id"], self.name)[-3:],
                },
                PatchProposal,
            )
        changes = self.tool("apply_patch", proposal=proposal.model_dump(), allowed_files=task["files"])
        state["current_diff"] = changes
        state.setdefault("code_changes", []).extend(
            {"task": task["id"], "attempt": task["attempts"], "agent": self.name, **change}
            for change in changes
        )
        self.context.event(self.name, "decision", {"summary": proposal.summary, "files": list(sources)})
        return state
