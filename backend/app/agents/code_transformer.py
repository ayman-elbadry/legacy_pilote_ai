from app.agents.base_agent import BaseAgent, BudgetExceeded
from app.schemas.domain import PatchProposal, SourceEdit


class CodeTransformer(BaseAgent):
    name = "code_transformer"
    role = """Produce minimal exact-context Python source edits, only for the task's allowed files.
Use verifier feedback to fix regressions. Preserve features; never change tests or assertions.
Use remembered failed patches to select a different repair. Do not add dependencies implicitly."""
    role += "\nRepair only the failing expression or API call. Preserve algorithm, names, imports and IO structure. Prefer a one-line edit; do not replace a function with a comprehension or switch input APIs when a direct compatibility method exists."
    role += "\nBehavioral compatibility is authoritative over Python 3 style. DO NOT narrow an original basestring API to str-only: basestring accepted UTF-8 byte str and unicode under Python 2, and the migrated boundary must preserve those accepted values. Calling the original accepted byte input is not caller misuse. DO NOT assume every values/items/keys method is a dict method: Fissix can incorrectly insert list() around a user-defined method that already returns a business dictionary. If the original callback received a dictionary and the candidate passes a list, that is a production regression, not a bad caller. Use the supplied original contracts and observed failures to repair these mismatches; never redefine the contract to excuse a reproduced failure."
    allowed = frozenset(
        {"read_source_file", "parse_with_tree_sitter", "deterministic_migration", "apply_patch"}
    )

    def run(self, state):
        task = state["migration_plan"][state["current_task"]]
        if task["attempts"] > 1 and state.get("configuration") in {"C", "D"}:
            base_edits = []
            for file in task["files"]:
                source = self.tool("read_source_file", file=file)
                converted = self.tool("deterministic_migration", source=source, file=file)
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
        static = getattr(self.context, "validation_mode", "dynamic") == "static"
        needs_llm = task["attempts"] > 1 or state.get("configuration") == "A" or (static and task.get("phase") != "syntax")
        if not needs_llm:
            try:
                edits = []
                for file, source in sources.items():
                    transformed = self.tool("deterministic_migration", source=source, file=file)
                    if source != transformed:
                        edits.append(SourceEdit(file=file, old=source, new=transformed))
                proposal = PatchProposal(summary="Targeted Fissix Python migration", edits=edits)
            except Exception as exc:
                if state.get("configuration") == "E":
                    raise ValueError("Fissix-only conversion failed: " + type(exc).__name__) from None
                state.setdefault("previous_errors", []).append(str(exc)[:1000])
                needs_llm = True
        if needs_llm:
            # Prefer traceback files, then task order, and never send the entire
            # application or repeated full failed patches to a repair call.
            feedback = "\n".join(state.get("previous_errors", [])[-4:])
            ordered = sorted(sources, key=lambda name: (name not in feedback and name.replace("/", "\\") not in feedback, task["files"].index(name)))
            bounded, used = {}, 0
            for name in ordered:
                if used + len(sources[name]) <= 14000:
                    bounded[name] = sources[name]
                    used += len(sources[name])
                if len(bounded) >= 4 and state.get("configuration") != "A":
                    break
            if not bounded:
                raise BudgetExceeded("Current module exceeds bounded repair context; subdivide the reviewed task")
            if state.get("configuration") == "A" and len(bounded) != len(sources):
                raise BudgetExceeded("Single-call LLM reference exceeds its bounded source context; no partial file subset was submitted")
            memories = self.context.store.recall(state["migration_id"], self.name)[-2:]
            if static:
                from app.tools.static_migration import bounded_sources

                remaining = self.context.settings.max_tokens_per_run - max(state.get("token_usage", 0), state.get("token_budget_used", 0))
                bounded = bounded_sources(self, state, list(sources), maximum=min(6000, max(1200, remaining - 6500)))
                memories = memories[-1:]
                feedback = feedback[-1800:]
            proposal = self.ask(
                state,
                {
                    "task": task,
                    "sources": bounded,
                    "context_limits": {"selected": list(bounded), "other_task_files": [name for name in sources if name not in bounded]},
                    "feedback": feedback[-6000:],
                    "failed_patches": [{"error": row.get("error"), "changes": [{"file": c["file"], "diff": c.get("diff", "")[-1200:]} for c in row.get("changes", [])[:4]]} for row in memories],
                    **({"mode": "static", "static_feedback": [row[-1200:] for row in state.get("static_feedback", [])[-3:]],
                        "external_observation": __import__("app.tools.static_migration", fromlist=["external_observation_context"]).external_observation_context(self.context,state),
                        "original_contracts": __import__("app.tools.static_migration", fromlist=["original_contract_preview"]).original_contract_preview(self.context,state),
                        "read_only_test_contracts": __import__("app.tools.static_migration", fromlist=["test_contract_preview"]).test_contract_preview(self.context.root, bounded, 2200),
                        "division_sites_before_conversion": [{key: row[key] for key in ("file", "line", "evidence")} for row in state.get("analysis_report", {}).get("issues", []) if row["kind"] == "division_semantics" and row["file"] in bounded],
                        "instructions": "Some sources are function excerpts, not complete modules. Use unique exact-context edits, never rewrite an entire file from excerpts. Correct concrete Python 2-to-3 compatibility defects preserving contracts. IMPORTANT: in Python 3 '/' on two ints produces a float; it NEVER preserves Python 2 integer floor division. Inspect operand types, contracts, monetary cents and row/index calculations; where integers and floor behavior are established preserve with '//', including negatives. Preserve true division when floats, Decimal or a future division import require it. Earlier agent statements are fallible, not proof; correct them when inconsistent with language semantics. The static runner executes no tests; any attached external observation comes from separately authorized validation. Repair confirmed external failures while preserving all original contracts; [] edits is valid only if no supported correction. State uncertainties; no speculative refactors."} if static else {}),
                },
                PatchProposal,
            )
            if any(edit.file not in bounded for edit in proposal.edits):
                raise ValueError("Repair patch targets a file outside its supplied bounded context")
        changes = self.tool("apply_patch", proposal=proposal.model_dump(), allowed_files=task["files"])
        state["current_diff"] = changes
        state.setdefault("code_changes", []).extend(
            {"task": task["id"], "attempt": task["attempts"], "agent": self.name, "explanation": proposal.summary, **change}
            for change in changes
        )
        self.context.event(self.name, "decision", {"summary": proposal.summary, "files": list(sources)})
        state.setdefault("agent_decisions", []).append({"agent": self.name, "summary": proposal.summary,
                                                       "files": list(sources), "task": task["id"]})
        return state
