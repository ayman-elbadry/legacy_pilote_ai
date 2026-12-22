import pytest

from app.services import desktop_demo
from app.services.project_storage import detect_runtime
from conftest import archive


def test_static_detection_without_import(tmp_path):
    (tmp_path / "main.py").write_text("from Tkinter import Tk\nif __name__ == '__main__':\n    print 'x'\n")
    (tmp_path / "requirements.txt").write_text("# Python 2.7.18\nexample==1.2\n")
    result = detect_runtime(tmp_path, ["main.py", "requirements.txt"])
    assert result["source_version"] == "2.7.18"
    assert result["entry_points"] == ["main.py"]
    assert result["declared_dependencies"] == ["example"]
    assert result["import_roots"] == ["Tkinter"]


def test_zip_name_does_not_grant_desktop_launch(service, settings):
    project = service.import_zip("LegacyStock-Python2.zip", archive({"main.py": "print 'example'\n"}))
    result = desktop_demo.describe(settings, project)
    assert result["recorded_id"] is None
    assert not result["sides"]["original"]["available"]
    with pytest.raises(ValueError, match="Aucun profil"):
        desktop_demo.start(settings, project, None, "original", "app")
    assert not (settings.data_dir / "desktop-demo").exists()


def test_http_launch_requires_explicit_consent_and_fixed_arguments(client):
    url = "/api/v1/projects/00000000-0000-0000-0000-000000000001/desktop-demo"
    body = {"side": "original", "action": "app", "confirmed": False}
    assert client.post(url, json=body).status_code == 403
    assert client.post(url, json={**body, "command": "main.py"}).status_code == 422
    assert client.post(url, json={**body, "confirmed": "yes"}).status_code == 422


def test_review_or_python_binary_change_fails_closed(tmp_path):
    path = tmp_path / "review.json"
    path.write_text("{}")
    with pytest.raises(ValueError, match="Empreinte"):
        desktop_demo.checked_bytes(path, "0" * 64)


def test_candidate_must_match_original_test_files_too(monkeypatch, tmp_path):
    from types import SimpleNamespace

    project = SimpleNamespace(id="p")
    run = SimpleNamespace(project_id="p", status="candidate_ready", state={"repository_path": str(tmp_path)})
    monkeypatch.setattr(desktop_demo, "load_record", lambda *_: {"archive_sha256": desktop_demo.ORIGINAL_ZIP,
                                                               "files": {"tests/test_a.py": {"sha256": "original"}}})
    monkeypatch.setattr(desktop_demo, "verify_original", lambda *_: {"status": "verified"})
    monkeypatch.setattr(desktop_demo, "review", lambda side: {"tests/test_a.py": side})
    with pytest.raises(ValueError, match="diffère"):
        desktop_demo.check_binding(None, project, run, "migrated")
