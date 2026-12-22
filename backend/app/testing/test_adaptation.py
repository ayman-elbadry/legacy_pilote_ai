"""Mechanical test copies. Assertions are never editable by the LLM.

Only the exact output of versioned Fissix fixers can be proposed here. A human
must separately approve these bytes before local Python 3 execution. This does
not certify that every legacy test's IO plumbing is Python 3 compatible.
"""

import ast
import hashlib

from app.tools.patch_tools import deterministic_migration, is_test
from app.tools.tree_sitter_tools import read_source

ADAPTER_VERSION = "fissix-test-copy-v1"


def prepare_test_copies(root):
    copies = {}
    for path in sorted(root.rglob("*.py")):
        name = path.relative_to(root).as_posix()
        if ".git" in path.relative_to(root).parts or not is_test(name):
            continue
        original = path.read_bytes()
        source = read_source(root, name)
        changed = deterministic_migration(source, filename=str(path))
        if source == changed:
            continue
        ast.parse(changed, filename=name)
        copies[name] = {"original_sha256": hashlib.sha256(original).hexdigest(),
                        "sha256": hashlib.sha256(changed.encode("utf-8")).hexdigest(), "source": changed}
    return {"adapter": ADAPTER_VERSION, "files": copies,
            "policy": "Exact deterministic Fissix output only; no LLM edits; human approval required",
            "status": "awaiting_human_review" if copies else "no_changes"}


def needs_test_copies(files):
    for name, raw in files.items():
        if name.endswith(".py") and is_test(name):
            try:
                ast.parse(raw, filename=name)
            except SyntaxError:
                return True
    return False
