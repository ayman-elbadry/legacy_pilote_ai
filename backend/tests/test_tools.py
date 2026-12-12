import ast

import pytest

from app.schemas.domain import PatchProposal
from app.tools.git_tools import checkpoint, diff, initialize_git, rollback
from app.tools.patch_tools import apply_proposal, deterministic_migration
from app.tools.sandbox_tools import DockerSandbox, compare_baseline
from app.tools.tree_sitter_tools import parse_source, read_source, scan_repository


def test_tree_sitter_python2_symbols_imports_and_risks():
    source = "import urllib2\nclass Shop:\n    def sell(self, n):\n        print n\n        return n / 2\n"
    result = parse_source(source)
    assert [item["name"] for item in result["symbols"]] == ["Shop", "sell"]
    assert result["imports"][0]["text"] == "import urllib2"
    assert {issue["kind"] for issue in result["issues"]} == {"renamed_import", "print", "division_semantics"}
    assert result["issues"][-1]["line"] == 5
    assert not result["python3_syntax"]


@pytest.mark.parametrize(
    "code,kind",
    [
        ("xrange(2)", "xrange"),
        ("raw_input()", "raw_input"),
        ("d.iteritems()", "dictionary_api"),
        ("unicode(1)", "unicode"),
        ("try:\n pass\nexcept ValueError, e:\n pass", "except_syntax"),
    ],
)
def test_legacy_patterns(code, kind):
    assert kind in {issue["kind"] for issue in parse_source(code)["issues"]}


def test_strings_and_comments_do_not_trigger_patterns():
    result = parse_source('# print xrange\ntext = "raw_input() a / b"\n')
    assert result["issues"] == []


def test_ast_metrics_and_ablation():
    result = parse_source("def f(n):\n    if n:\n        return 1\n    return 0\n", False)
    assert result["python3_syntax"]
    assert result["complexity"][0]["complexity"] == 2
    assert result["maintainability"] is not None
    assert result["tree_sitter_errors"] is None
    assert result["symbols"][0]["name"] == "f"


def test_scan_repository_and_limits(tmp_path):
    (tmp_path / "app.py").write_text("print 1\n")
    (tmp_path / "test_app.py").write_text("# tests")
    (tmp_path / "requirements.txt").write_text("flask==0.10\n")
    result = scan_repository(tmp_path)
    assert result["metrics"]["python_files"] == 2
    assert result["tests"] == ["test_app.py"]
    assert "flask" in result["dependencies"]["requirements.txt"]
    with pytest.raises(ValueError):
        read_source(tmp_path, "app.py", max_bytes=2)


@pytest.mark.parametrize(
    "source",
    [
        "print 'hello'\n",
        "for n in xrange(3):\n    print n\n",
        "import ConfigParser\n",
        "d.iteritems()\n",
        "try:\n    pass\nexcept ValueError, e:\n    print e\n",
    ],
)
def test_deterministic_migration_syntax(source):
    result = deterministic_migration(source)
    ast.parse(result)
    assert result != source


def test_patch_atomic_and_protect_tests(tmp_path):
    (tmp_path / "app.py").write_text("value = 1\n")
    proposal = PatchProposal(
        summary="repair",
        edits=[{"file": "app.py", "old": "1", "new": "2"}, {"file": "other.py", "old": "x", "new": "y"}],
    )
    with pytest.raises(ValueError):
        apply_proposal(tmp_path, proposal, ["app.py"])
    assert (tmp_path / "app.py").read_text() == "value = 1\n"
    test_patch = PatchProposal(summary="forbidden", edits=[{"file": "test_app.py", "old": "1", "new": "2"}])
    with pytest.raises(ValueError, match="non-test"):
        apply_proposal(tmp_path, test_patch, ["test_app.py"])


@pytest.mark.parametrize("old,new", [("missing", "2"), ("1", "("), ("", "2")])
def test_reject_invalid_patches(tmp_path, old, new):
    (tmp_path / "app.py").write_text("value = 1\n")
    with pytest.raises((ValueError, SyntaxError)):
        apply_proposal(
            tmp_path,
            PatchProposal(summary="bad", edits=[{"file": "app.py", "old": old, "new": new}]),
            ["app.py"],
        )
    assert (tmp_path / "app.py").read_text() == "value = 1\n"


def test_patch_preserves_encoding(tmp_path):
    (tmp_path / "app.py").write_bytes("# coding: latin-1\nname = 'café'\n".encode("latin-1"))
    proposal = PatchProposal(summary="rename", edits=[{"file": "app.py", "old": "name =", "new": "label ="}])
    changes = apply_proposal(tmp_path, proposal, ["app.py"])
    assert "café" in read_source(tmp_path, "app.py")
    assert changes[0]["diff"]


def test_git_checkpoint_and_rollback(tmp_path):
    (tmp_path / "app.py").write_text("value = 1\n")
    original = initialize_git(tmp_path)
    (tmp_path / "app.py").write_text("value = 2\n")
    assert "+value = 2" in diff(tmp_path)
    checkpoint(tmp_path, "changed")
    rollback(tmp_path, original)
    assert (tmp_path / "app.py").read_text() == "value = 1\n"
    with pytest.raises(ValueError):
        rollback(tmp_path, "--unsafe")


def test_sandbox_fails_closed(settings, tmp_path, monkeypatch):
    monkeypatch.setattr("app.tools.sandbox_tools.shutil.which", lambda _: None)
    monkeypatch.setattr(
        "app.tools.sandbox_tools.subprocess.Popen", lambda *a, **k: pytest.fail("Must not execute")
    )
    result = DockerSandbox(settings).run(tmp_path, "2.7")
    assert result.verdict == "BLOCKED"


@pytest.mark.parametrize(
    "before,after,verdict",
    [
        ("PASSED", "PASSED", "PASSED"),
        ("PASSED", "FAILED", "FAILED"),
        ("BLOCKED", "PASSED", "INCONCLUSIVE"),
        ("PASSED", "BLOCKED", "BLOCKED"),
        ("PASSED", "INCONCLUSIVE", "INCONCLUSIVE"),
    ],
)
def test_compare_baseline(before, after, verdict):
    assert (
        compare_baseline(
            {"verdict": before, "tests_run": 1, "test_ids": ["one"]},
            {"verdict": after, "reason": "evidence", "tests_run": 1, "test_ids": ["one"]},
        )[0]
        == verdict
    )


def test_changed_test_inventory_is_inconclusive():
    baseline = {"verdict": "PASSED", "tests_run": 2, "test_ids": ["a", "b"]}
    result = {"verdict": "PASSED", "tests_run": 1, "test_ids": ["a"]}
    assert compare_baseline(baseline, result)[0] == "INCONCLUSIVE"
