"""Parse-only evidence. No project imports, execution, discovery or dependency loading."""

import ast
import re
from pathlib import Path

from app.testing.developer_review import inspect_content
from app.tools.patch_tools import is_test
from app.tools.tree_sitter_tools import parse_source, read_source, scan_repository


def inspect_static(root, files=None):
    root = Path(root)
    selected = files if files is not None else [p.relative_to(root).as_posix() for p in sorted(root.rglob("*.py"))
                                               if ".git" not in p.parts and not is_test(p.relative_to(root).as_posix())]
    errors, concerns = [], []
    for name in selected:
        source = read_source(root, name)
        try:
            ast.parse(source, filename=name)
        except (SyntaxError, ValueError) as error:
            errors.append({"file": name, "error": str(error)[:600]})
        for issue in parse_source(source)["issues"]:
            concerns.append({"file": name, **issue})
    return {"kind": "static_only", "files_checked": selected, "syntax_errors": errors,
            "semantic_review_candidates": concerns, "tests_executed": 0,
            "project_imported": False, "functional_validation": "not_performed"}


def bounded_sources(agent, state, files, maximum=10000):
    feedback = "\n".join(state.get("static_feedback", [])[-8:] + state.get("previous_errors", [])[-3:])
    risky = {row["file"] for row in state.get("analysis_report", {}).get("issues", []) if row["risk"] == "high"}
    division = {row["file"] for row in state.get("analysis_report", {}).get("issues", []) if row["kind"] == "division_semantics"}
    external = "\n".join(row.get("traceback", "") for observation in state.get("external_validation_observations", [])[-1:]
                         for row in observation.get("error_preview", [])).replace("\\", "/")
    focus = [name for observation in state.get("external_validation_observations", [])[-1:] for name in observation.get("focus_files", []) if name in files]
    # The innermost real failure takes precedence over generic high-risk warnings.
    # Otherwise a repeated division finding can exhaust context before the broken module.
    ordered = sorted(files, key=lambda name: (focus.index(name) if name in focus else len(files), -(external.rfind(name)+1), name not in feedback and Path(name).name not in feedback,
                                              name not in division, name not in risky, files.index(name)))
    implicated = [name for name in files if name in external]
    per_file = maximum//min(3,len(implicated)) if len(implicated)>1 else maximum
    sources, used = {}, 0
    for name in ordered:
        value = agent.tool("read_source_file", file=name)
        remaining = min(maximum - used,per_file)
        if len(value) > remaining and remaining >= 1200:
            parsed = parse_source(value)
            lines = value.splitlines()
            risk_lines = {row["line"] for row in parsed["issues"]}
            risk_lines.update(int(line) for filename,line in re.findall(r'File "([^"]+)", line (\d+)',external)
                              if filename.endswith('/'+name) or filename==name)
            symbols = [row for row in parsed["symbols"] if row["kind"] in {"function_definition", "FunctionDef"}]
            symbols.sort(key=lambda row: (not any(row["line"] <= line <= row.get("end_line", row["line"]) for line in risk_lines), row["line"]))
            fragments = ["# READ-ONLY PARTIAL EXCERPTS, not a complete module. Class containers and intervening code may be omitted. Repeated method names in separate scopes are NOT duplicate definitions.",
                         "# File header, original lines 1-8", "\n".join(lines[:8])]
            capacity = min(remaining, 3300)
            for symbol in symbols:
                fragment = f"# Separate source span, original lines {symbol['line']}-{symbol.get('end_line', symbol['line'] + 12)}; containing scope may be omitted\n" + "\n".join(lines[symbol["line"] - 1:symbol.get("end_line", symbol["line"] + 12)])
                if len("\n\n".join(fragments)) + len(fragment) + 2 <= capacity:
                    fragments.append(fragment)
            value = "\n\n".join(fragments)
        if used + len(value) <= maximum and remaining >= 500:
            sources[name] = value
            used += len(value)
        if len(sources) >= 4:
            break
    return sources


def test_contract_preview(root, sources, maximum=2800):
    """Read-only assertion/method spans selected by referenced public symbol names."""
    names = set()
    for source in sources.values():
        names.update(row["name"] for row in parse_source(source)["symbols"] if not row["name"].startswith("_"))
    matches = []
    for path in sorted(Path(root).rglob("*.py")):
        name = path.relative_to(root).as_posix()
        if ".git" in path.parts or not is_test(name):
            continue
        source = read_source(root, name)
        lines = source.splitlines()
        for row in parse_source(source)["symbols"]:
            if row["name"].startswith("test_"):
                snippet = "\n".join(lines[row["line"] - 1:row.get("end_line", row["line"] + 12)])
                weight = sum(bool(re.search(r"\b" + re.escape(symbol) + r"\b", snippet)) for symbol in names)
                if weight:
                    matches.append((weight, name, row["name"], snippet))
    output, used = [], 0
    for weight, name, method, snippet in sorted(matches, key=lambda item: -item[0]):
        if used + len(snippet) <= maximum:
            output.append({"file": name, "method": method, "source": snippet})
            used += len(snippet)
    return {"read_only_contracts": output, "executed": False, "notice": "Test source is design evidence, never a passing baseline."}


def original_contract_preview(ctx,state,maximum=3500):
    """Show immutable Python 2 contracts around an external failure, without import."""
    observations=state.get("external_validation_observations", [])[-1:]
    traces="\n".join(error.get("traceback", "") for row in observations for error in row.get("error_preview", [])).replace("\\", "/")
    focus=[name for row in observations for name in row.get("focus_files", [])]
    output,used=[],0
    for name in focus:
        source=read_source(Path(ctx.project.path),name)
        lines=source.splitlines()
        locations=[int(line) for filename,line in re.findall(r'File "([^"]+)", line (\d+)',traces) if filename.endswith('/'+name)]
        for symbol in parse_source(source)["symbols"]:
            if symbol["kind"] not in {"function_definition","FunctionDef"}:
                continue
            if any(symbol['line']<=line<=symbol.get('end_line',symbol['line']) for line in locations):
                span="\n".join(lines[symbol['line']-1:symbol.get('end_line',symbol['line'])])
                if used+len(span)<=maximum:
                    output.append({'file':name,'original_python2_source':span,'symbol':symbol['name']})
                    used+=len(span)
    return {'origin':'immutable imported Python 2 original; source evidence, not executable baseline','contracts':output,
            'notice':'Python 2 basestring accepts bytes str and unicode. User-defined methods named values/items are not necessarily dict methods. Preserve original accepted types and return types; compare original source before declaring caller misuse.'}


def external_observation_context(ctx,state):
    """Do not present an old executable failure as a result on changed source."""
    import hashlib
    from app.core.security import safe_path
    output=[]
    for row in state.get('external_validation_observations', [])[-1:]:
        hashes={name:digest for name,digest in row.get('source_sha256', {}).items()
                if not is_test(name) and name.endswith(('.py','.sql','.json'))}
        changed=[name for name,digest in hashes.items() if hashlib.sha256(safe_path(ctx.root,name).read_bytes()).hexdigest()!=digest]
        entry={key:row.get(key) for key in ('origin','sha256','python','tests_run','passed','errors')}
        entry['hash_binding']='different_prior_variant' if changed else 'matches_current_sources' if hashes else 'unavailable'
        entry['changed_since_external_test']=changed
        if changed:
            entry={('historical_'+key if key in ('tests_run','passed','errors') else key):value for key,value in entry.items()}
            entry['error_preview']=[]
            entry['notice']='These external results are BEFORE the current patch. They do not establish a failure on the changed code. Review CURRENT source and original contracts; no runtime result for this new variant is available. Never require fixing an old traceback again if the implicated expression has changed; list uncertainty instead. This does NOT establish runtime success.'
        else:
            entry['error_preview']=[{**error,'traceback':error.get('traceback','')[-1200:]} for error in row.get('error_preview', [])[:3]]
        output.append(entry)
    return output


def classify_tests(root):
    """Execution requirements, NOT an authorization or an automatic skip list."""
    root = Path(root)
    review = inspect_content(root)
    inventory = scan_repository(root)
    test_files, methods = [], []
    for item in inventory["inventory"]:
        name = item["file"]
        if not is_test(name):
            continue
        source = read_source(root, name)
        flags = [flag for flag in review["findings"] if flag["file"] == name and flag["requires_isolation"]]
        gui = bool(re.search(r"\b(Tkinter|tkinter|tkMessageBox|tkFileDialog)\b", source))
        spans = [symbol for symbol in item["symbols"] if symbol["name"].startswith("test_")]
        for method in spans:
            sensitive = [flag for flag in flags if method["line"] <= flag["line"] <= method.get("end_line", method["line"])]
            methods.append({"file": name, "name": method["name"], "line": method["line"],
                            "category": "integration_requires_isolation" if sensitive else "business_candidate_requires_review",
                            "execution_authorized": False, "sensitive_findings": sensitive})
        test_files.append({"file": name, "category": "gui_windows_session_and_isolation" if gui else
                           "mixed_business_integration_requires_review" if flags else "test_support_requires_review",
                           "unittest_methods": len(spans), "requires_isolation": bool(flags),
                           "requires_interactive_session": gui, "findings": flags, "executed": False})
    return {"files": test_files, "methods": methods, "unittest_methods": len(methods),
            "findings_requiring_isolation": [flag for flag in review["findings"] if flag["requires_isolation"]],
            "manual_checks": "Not executed; native dialogs and application behavior require independent validation",
            "authorization_granted": False, "automatic_exclusion": False,
            "notice": "Classifications do not authorize any subset. All tests and assertions remain preserved."}


def finalize_static(ctx, state):
    from app.services.project_storage import assert_original
    from app.testing.test_adaptation import prepare_test_copies
    from app.tools.git_tools import diff
    import json

    evidence = inspect_static(ctx.root)
    copies = prepare_test_copies(ctx.root)
    directory = Path(state["run_directory"]) / "test_copies"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "manifest.json").write_text(json.dumps(copies, ensure_ascii=False, indent=2), encoding="utf-8")
    for name, row in copies["files"].items():
        path = directory / "python3" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(row["source"], encoding="utf-8")
    state["test_adaptations"] = {"adapter": copies["adapter"], "status": "awaiting_independent_review",
                                 "files": {name: {key: value for key, value in row.items() if key != "source"}
                                           for name, row in copies["files"].items()}}
    ready = not evidence["syntax_errors"] and all(task["status"] in {"static_checked", "converted"} for task in state["migration_plan"])
    state["status"] = "candidate_ready" if ready else "incomplete"
    state["original_integrity"] = assert_original(ctx.settings, ctx.project)
    state["final_report"] = {"verdict": "INCONCLUSIVE", "reason": "Python 3 candidate statically checked; functional validation NOT performed" if ready else
                             "Static conversion incomplete; inspect syntax errors or unfinished tasks",
                             "candidate_ready": ready, "functional_validation": "not_performed", "partial": True,
                             "static_analysis": evidence, "test_adaptations": state["test_adaptations"],
                               "unresolved_semantic_review_candidates": evidence["semantic_review_candidates"],
                             "global_tests": None, "diff": diff(ctx.root, state["initial_checkpoint"]),
                             "limitations": ["No project module was imported or executed. No Python 2 baseline or Python 3 runtime tests.",
                                             "Static review cannot prove behavioral equivalence, integer-division correctness, CSV IO or GUI functionality.",
                                             "Original tests are preserved; separate mechanical copies require independent review before execution."]}
    ctx.event("regression_verifier", "static_final", state["final_report"])
    return state
