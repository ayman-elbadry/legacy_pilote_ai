import ast
import hashlib
import tokenize
from io import BytesIO
from io import StringIO
from pathlib import Path

import tree_sitter_python
from radon.complexity import cc_visit
from radon.metrics import mi_visit
from tree_sitter import Language, Parser

from app.core.security import safe_path, sensitive_file, has_secret, UnsafeInput


def read_source(root: Path, file: str, max_bytes=512 * 1024):
    if sensitive_file(file):
        raise UnsafeInput("Private configuration is not readable by source tools")
    target = safe_path(root, file)
    if not target.is_file() or target.stat().st_size > max_bytes:
        raise ValueError("Missing source or file too large")
    data = target.read_bytes()
    if has_secret(data):
        raise UnsafeInput("Credential-like source content cannot be sent to an agent")
    encoding, _ = tokenize.detect_encoding(BytesIO(data).readline)
    return data.decode(encoding)


def walk(node):
    stack = [node]
    while stack:
        current = stack.pop()
        yield current
        stack.extend(reversed(current.children))


def shared_legacy_risks(source):
    """Same non-executing tokenizer detector for both experimental parser conditions.

    Tokens exclude comments/string contents and accept Python 2 print/except syntax.
    Tree-sitter still supplies structural trees and spans in the full condition.
    """
    tokens = []
    try:
        for token in tokenize.generate_tokens(StringIO(source).readline):
            if token.type not in {
                tokenize.COMMENT,
                tokenize.STRING,
                tokenize.NL,
                tokenize.NEWLINE,
                tokenize.INDENT,
                tokenize.DEDENT,
                tokenize.ENDMARKER,
            }:
                tokens.append(token)
    except tokenize.TokenError, IndentationError:
        pass
    issues = []
    lines = source.splitlines()
    for i, token in enumerate(tokens):
        text = token.string
        kind = None
        previous = tokens[i - 1].string if i else ""
        following = tokens[i + 1].string if i + 1 < len(tokens) else ""
        if token.type == tokenize.NAME and text in {"xrange", "raw_input", "unicode", "basestring", "long"}:
            kind = text
        elif text == "print" and token.type == tokenize.NAME and previous != "." and following != "(":
            kind = "print"
        elif (
            token.type == tokenize.NAME
            and previous == "."
            and text in {"iteritems", "iterkeys", "itervalues", "has_key"}
        ):
            kind = "dictionary_api"
        elif token.type == tokenize.OP and text == "/":
            kind = "division_semantics"
        elif text in {"import", "from"} and token.type == tokenize.NAME:
            same_line = [t.string for t in tokens[i + 1 :] if t.start[0] == token.start[0]]
            if any(name in same_line for name in {"urllib2", "ConfigParser", "Queue", "cPickle", "StringIO", "Tkinter", "tkMessageBox", "ttk", "tkFileDialog", "tkSimpleDialog"}):
                kind = "renamed_import"
        elif text == "except" and token.type == tokenize.NAME:
            same_line = [t.string for t in tokens[i + 1 :] if t.start[0] == token.start[0]]
            if ":" in same_line and "," in same_line[: same_line.index(":")]:
                kind = "except_syntax"
        if kind:
            high = kind in {"division_semantics", "unicode", "raw_input", "dictionary_api"}
            candidate = {
                "line": token.start[0],
                "kind": kind,
                "evidence": lines[token.start[0] - 1].strip()[:300],
                "risk": "high" if high else "medium",
                "message": "Semantic review required" if high else "Python 3 migration candidate",
            }
            if candidate not in issues:
                issues.append(candidate)
    return issues


def parse_source(source: str, use_tree_sitter=True):
    raw = source.encode("utf-8")
    symbols, issues, imports = [], [], []
    root = Parser(Language(tree_sitter_python.language())).parse(raw).root_node if use_tree_sitter else None
    if root:
        for node in walk(root):
            evidence = raw[node.start_byte : node.end_byte].decode("utf-8")
            line = node.start_point.row + 1
            if node.type in {"function_definition", "class_definition"}:
                name = node.child_by_field_name("name")
                symbols.append(
                    {
                        "name": name.text.decode(),
                        "kind": node.type,
                        "line": line,
                        "end_line": node.end_point.row + 1,
                    }
                )
            if node.type in {"import_statement", "import_from_statement"}:
                imports.append({"line": line, "text": evidence})
            kind = None
            if node.type == "print_statement":
                kind = "print"
            elif node.type == "identifier" and evidence in {
                "xrange",
                "raw_input",
                "unicode",
                "basestring",
                "long",
            }:
                kind = evidence
            elif node.type == "attribute" and evidence.endswith(
                (".iteritems", ".iterkeys", ".itervalues", ".has_key")
            ):
                kind = "dictionary_api"
            elif node.type == "binary_operator" and any(c.type == "/" for c in node.children):
                kind = "division_semantics"
            elif node.type == "except_clause" and "," in evidence.split(":")[0]:
                kind = "except_syntax"
            if node.type in {"import_statement", "import_from_statement"} and any(
                value in evidence.split()
                for value in ["urllib2", "ConfigParser", "Queue", "cPickle", "StringIO"]
            ):
                kind = "renamed_import"
            if kind:
                high = kind in {"division_semantics", "unicode", "raw_input", "dictionary_api"}
                issues.append(
                    {
                        "line": line,
                        "kind": kind,
                        "evidence": evidence[:300],
                        "risk": "high" if high else "medium",
                        "message": "Semantic review required" if high else "Python 3 migration candidate",
                    }
                )
    try:
        tree = ast.parse(source)
        complexity = [
            {"name": b.name, "complexity": b.complexity, "line": b.lineno} for b in cc_visit(source)
        ]
        maintainability = mi_visit(source, multi=True)
        syntax = True
        if not use_tree_sitter:
            symbols = [
                {"name": n.name, "kind": type(n).__name__, "line": n.lineno}
                for n in ast.walk(tree)
                if isinstance(n, (ast.FunctionDef, ast.ClassDef))
            ]
            imports = [
                {"line": n.lineno, "text": ast.get_source_segment(source, n)}
                for n in ast.walk(tree)
                if isinstance(n, (ast.Import, ast.ImportFrom))
            ]
    except SyntaxError, ValueError:
        complexity, maintainability, syntax = [], None, False
    return {
        "symbols": symbols,
        "imports": imports,
        "issues": shared_legacy_risks(source),
        "tree_sitter_errors": root.has_error if root else None,
        "python3_syntax": syntax,
        "complexity": complexity,
        "maintainability": maintainability,
        "lines": len(source.splitlines()),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def scan_repository(root: Path, use_tree_sitter=True):
    inventory, issues, graph, skipped = [], [], [], []
    dependencies = {}
    all_files = sorted(
        p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() and ".git" not in p.parts
    )
    for file in all_files:
        if file.endswith(".py"):
            try:
                result = parse_source(read_source(root, file), use_tree_sitter)
                issues.extend({**issue, "file": file} for issue in result.pop("issues"))
                graph.extend({"source": file, "import": item["text"]} for item in result["imports"])
                inventory.append({"file": file, **result})
            except (ValueError, UnicodeError, SyntaxError) as exc:
                skipped.append({"file": file, "reason": str(exc)})
        elif Path(file).name in {"requirements.txt", "setup.cfg", "pyproject.toml", "Pipfile"}:
            dependencies[file] = read_source(root, file)[:20000]
    tests = [file for file in all_files if Path(file).name.startswith("test") and file.endswith(".py")]
    modules = {}
    for item in inventory:
        name = item["file"][:-3].replace("/", ".")
        modules[name.removesuffix(".__init__")] = item["file"]
    for edge in graph:
        edge["resolved_files"] = []
        try:
            node = ast.parse(edge["import"]).body[0]
            package = edge["source"].split("/")[:-1]
            if isinstance(node, ast.Import):
                candidates = [a.name for a in node.names]
            else:
                prefix = package[: len(package) - node.level + 1] if node.level else []
                base = ".".join(prefix + ([node.module] if node.module else []))
                candidates = [base] + [".".join(filter(None, [base, a.name])) for a in node.names]
            for candidate in candidates:
                for name in [candidate, ".".join(package + [candidate])]:
                    if name in modules and modules[name] not in edge["resolved_files"]:
                        edge["resolved_files"].append(modules[name])
        except SyntaxError, AttributeError:
            pass
    return {
        "files": all_files,
        "inventory": inventory,
        "issues": issues,
        "dependency_graph": graph,
        "dependencies": dependencies,
        "tests": tests,
        "skipped": skipped,
        "risk": "high" if any(i["risk"] == "high" for i in issues) else "medium",
        "metrics": {
            "python_files": len(inventory),
            "lines": sum(i["lines"] for i in inventory),
            "legacy_issues": len(issues),
            "test_files": len(tests),
        },
        "missing_information": [
            "Dependency compatibility needs human review",
            "Runtime equivalence is not static proof",
        ],
        "parser": "tree-sitter-python + ast" if use_tree_sitter else "ast only",
        "risk_detector": "shared-tokenizer-v2 (same rules with and without Tree-sitter)",
    }
