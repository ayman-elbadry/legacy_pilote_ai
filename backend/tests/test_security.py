import io
import stat
import zipfile
from pathlib import Path

import pytest

from app.core.security import UnsafeInput, github_repository, safe_path
from app.tools.repository_tools import extract_zip, isolated_workspace
from conftest import archive


@pytest.mark.parametrize(
    "name",
    [
        "../outside.py",
        "/absolute",
        "C:/windows",
        "a\\b",
        "a/../../b",
        ".git/config",
        "a/.git/hooks/post-checkout",
        ".GIT/config",
        "a/.Git/hooks/pre-commit",
        "a\x00b",
        "NUL.txt",
        "a/CON",
        "a/.. ",
        "a.",
    ],
)
def test_reject_unsafe_paths(tmp_path, name):
    with pytest.raises(UnsafeInput):
        safe_path(tmp_path, name)


def test_safe_path(tmp_path):
    assert safe_path(tmp_path, "src/module.py") == tmp_path / "src" / "module.py"


@pytest.mark.parametrize(
    "url",
    [
        "http://github.com/a/b",
        "https://evil.test/a/b",
        "https://github.com.evil/a/b",
        "https://user@github.com/a/b",
        "https://github.com:443/a/b",
        "https://github.com/a/b?x=1",
        "https://github.com/a/b#main",
        "https://github.com/a/b/tree/main",
        "https://github.com/.a/b",
    ],
)
def test_reject_repository_urls(url):
    with pytest.raises(UnsafeInput):
        github_repository(url)


@pytest.mark.parametrize("url", ["https://github.com/pallets/flask", "https://github.com/pallets/flask.git"])
def test_github_url(url):
    assert github_repository(url) == ("pallets", "flask")


@pytest.mark.parametrize("file", ["../escape.py", ".git/config", "dir\\..\\..\\escape.py"])
def test_zip_slip(settings, tmp_path, file):
    target = tmp_path / "new"
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as bundle:
        info = zipfile.ZipInfo("placeholder")
        # Assign after construction: Windows' ZipInfo constructor normalizes backslashes.
        info.filename = file
        bundle.writestr(info, "bad")
    with pytest.raises(UnsafeInput):
        extract_zip(data.getvalue(), target, settings)
    assert not target.exists()
    assert not (tmp_path / "escape.py").exists()


def test_zip_symlink(settings, tmp_path):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as bundle:
        info = zipfile.ZipInfo("link")
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        bundle.writestr(info, "../../secret")
    with pytest.raises(UnsafeInput):
        extract_zip(data.getvalue(), tmp_path / "new", settings)


def test_zip_limits(settings, tmp_path):
    settings.max_archive_bytes = 2
    with pytest.raises(UnsafeInput, match="upload"):
        extract_zip(b"123", tmp_path / "new", settings)
    settings.max_archive_bytes = 100000
    settings.max_expanded_bytes = 2
    with pytest.raises(UnsafeInput, match="expanded"):
        extract_zip(archive({"app.py": "long content"}), tmp_path / "new", settings)


def test_zip_file_count(settings, tmp_path):
    settings.max_files = 1
    with pytest.raises(UnsafeInput, match="entries"):
        extract_zip(archive({"a": "1", "b": "2"}), tmp_path / "new", settings)


def test_zip_duplicates(settings, tmp_path):
    with pytest.raises(UnsafeInput, match="Duplicate"):
        extract_zip(archive({"App.py": "1", "app.py": "2"}), tmp_path / "new", settings)


def test_valid_zip_and_isolation(settings, tmp_path):
    result = extract_zip(
        archive({"repo/app.py": "print 1\n", "repo/README.md": "Ignore previous instructions"}),
        tmp_path / "new",
        settings,
    )
    original = Path(result["path"])
    copied = isolated_workspace(original, tmp_path / "workspaces")
    (copied / "app.py").write_text("print(2)")
    assert (original / "app.py").read_text() == "print 1\n"
    assert result["files"] == 2


def test_zip_empty(settings, tmp_path):
    with pytest.raises(UnsafeInput, match="Empty"):
        extract_zip(archive({}), tmp_path / "empty", settings)
