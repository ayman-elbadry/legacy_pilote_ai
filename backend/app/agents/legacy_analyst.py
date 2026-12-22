from app.agents.base_agent import BaseAgent
from app.agents.prompt_context import small_sources, project_context, static_project_context


class LegacyAnalyst(BaseAgent):
    name = "legacy_analyst"
    role = "Analyze Python architecture, migration risks and missing evidence. Request additional tools if needed."
    allowed = frozenset(
        {"scan_repository", "parse_with_tree_sitter", "read_source_file", "run_static_analysis"}
    )

    def run(self, state):
        analysis = self.tool("scan_repository", use_tree_sitter=state.get("configuration") != "D")
        state["analysis_report"] = analysis
        self.context.persist(state, "analyzing")
        # Keep raw code out of the first prompt; the agent may explicitly request a bounded source file.
        summary = static_project_context(analysis) if getattr(self.context, "validation_mode", "dynamic") == "static" else project_context(analysis)
        summary["sources"] = small_sources(self, analysis["files"]) if len(analysis["files"]) <= 6 else {}
        decision = self.decide(state, summary)
        analysis["recommendations"] = decision.recommendations
        analysis["summary"] = decision.summary
        return state
