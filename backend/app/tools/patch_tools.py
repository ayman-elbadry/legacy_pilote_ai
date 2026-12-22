import ast
import difflib
import hashlib
import tokenize
from io import BytesIO
from pathlib import Path

from fissix import refactor

from app.core.security import safe_path
from app.schemas.domain import PatchProposal
from app.tools.tree_sitter_tools import read_source


FIXERS = [
    "print",
    "xrange",
    "except",
    "raise",
    "imports",
    "imports2",
    "import",
    "dict",
    "has_key",
    "long",
    "numliterals",
    "ne",
    "repr",
    "tuple_params",
    "unicode",
    "raw_input",
    "standarderror",
    "basestring",
    "map",
    "filter",
    "zip",
]


def deterministic_migration(source, filename="source.py"):
    if not source.strip():
        return source
    engine = refactor.RefactoringTool(["fissix.fixes.fix_" + name for name in FIXERS])
    return str(engine.refactor_string(source.rstrip("\n") + "\n", filename))


def is_test(file):
    path = Path(file)
    return (
        path.name.casefold().startswith("test")
        or path.name.casefold().endswith("_test.py")
        or any(part.casefold() in {"test", "tests", "testing"} for part in path.parts[:-1])
    )


def apply_proposal(root: Path, proposal: PatchProposal, allowed_files: list[str]):
    grouped = {}
    for edit in proposal.edits:
        if edit.file not in allowed_files or not edit.file.endswith(".py") or is_test(edit.file):
            raise ValueError("Patch may only edit approved non-test Python files")
        safe_path(root, edit.file)
        original = grouped.get(edit.file, {}).get("new", read_source(root, edit.file))
        if original.count(edit.old) != 1:
            raise ValueError("Patch context must match exactly once")
        changed = original.replace(edit.old, edit.new, 1)
        grouped[edit.file] = {"old": grouped.get(edit.file, {}).get("old", original), "new": changed}
    # Validate the entire proposal before the first write.
    for file, value in grouped.items():
        ast.parse(value["new"], filename=file)
    # Encode every file before writing any: encoding failures must be atomic too.
    encoded = {}
    for file, value in grouped.items():
        target = safe_path(root, file)
        encoding, _ = tokenize.detect_encoding(BytesIO(target.read_bytes()).readline)
        encoded[file] = value["new"].encode(encoding)
    changes = []
    for file, value in grouped.items():
        target = safe_path(root, file)
        target.write_bytes(encoded[file])
        patch = "".join(
            difflib.unified_diff(
                value["old"].splitlines(True),
                value["new"].splitlines(True),
                fromfile="a/" + file,
                tofile="b/" + file,
            )
        )
        changes.append(
            {
                "file": file,
                **value,
                "diff": patch,
                "sha256": hashlib.sha256(value["new"].encode()).hexdigest(),
            }
        )
    return changes
