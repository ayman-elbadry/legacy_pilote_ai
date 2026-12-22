"""External LegacyStock bench. No project-supplied command or runner trust grant."""
import ctypes
import hashlib
import io
import json
import os
import subprocess
import sys
import threading
import time
import uuid
import zipfile
from pathlib import Path

from app.core.security import safe_path
from app.services.project_storage import copy_project, fingerprints, load_record, verify_original

ROOT = Path(__file__).resolve().parents[3]
BENCH = Path("D:/LegacyStockFunctionalValidation-20261221")
RECORDED_RUN = "a365e4dc-cf83-4287-bb10-aba200052337"
ORIGINAL_ZIP = "b7ab5f181c1bef87425c998b0c1fd10fee40cf5bd437121e20b06ba6706610c0"
BUNDLE = ROOT / "deliverables/LegacyStock-Python3-EXTERNALLY-VALIDATED.zip"
BUNDLE_SHA = "8160c38b90f24bc51066ceb5306a4300d99cc55684691719acee42ae82e23ee6"
PDF = ROOT / "deliverables/RAPPORT_VALIDATION_FONCTIONNELLE_LEGACYSTOCK.pdf"
PDF_SHA = "f6d3d0e20a7ade3223c90e1d071d444d17a3ddf466c452cb444087f787dc0ac7"
CONSENT_SHA = "5d4c3f8eb8bdf481976e9e42e4c4bef1c6d4f54f8044eb6341dc1c909387d388"
BUSINESS_RUNNER = ROOT / "scripts/legacystock_validation/business_runner.py"
RUNNER_SHA = "979f2c2cdb4d9089c8afd78db579192f6af70b70814e6f6a6ba7e4af77b496e2"
PROFILES = {
    "original": ("python2-baseline", "1a1d5a407c5b5dae16b746a2fea77a1e82c5801a4b30aee7482a4c29ddbf84f5",
                 Path("D:/LegacyStockValidation/python27-portable/python.exe"),
                 "9856aeb5a4cfcd3e768ae183cbb330bfdcf1a2fe4c9634bb1a59ba53047f43a4"),
    "migrated": ("python3-agent-attempt09-final", "7603a664a5edda89800f475fd48edfb85eaed53513a6c3c602d203f9906b92fd",
                 Path("C:/Python314/python.exe"), "467014615a5255aca450ae88100dd2caf887da87657f00e3c2171ec44a685aec"),
}
EVIDENCE = {
    "original": ("py2-business-final-recording", "py2-gui-baseline"),
    "migrated": ("py3-business-final", "py3-gui-final"),
}
launch_lock = threading.Lock()


def checked_bytes(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Empreinte différente de la revue : {path.name}")
    return data


def review(side):
    name, expected, _, _ = PROFILES[side]
    return json.loads(checked_bytes(BENCH / (name + "-review.json"), expected))["source_sha256"]


def check_binding(settings, project, migration, side):
    record = load_record(settings, project)
    if not record or record["archive_sha256"] != ORIGINAL_ZIP:
        raise ValueError("Aucun profil de lancement externe audité pour cette archive. Mode statique disponible.")
    if verify_original(settings, project)["status"] != "verified":
        raise ValueError("L’intégrité de l’original ne correspond plus à l’import.")
    source = review("original")
    if {k: v["sha256"] for k, v in record["files"].items()} != source:
        raise ValueError("Les fichiers importés diffèrent de la copie Python 2 examinée.")
    if side == "migrated":
        if not migration or migration.project_id != project.id or migration.status not in {"candidate_ready", "completed"}:
            raise ValueError("Le candidat doit avoir terminé sa migration et correspondre à une revue externe.")
        expected = dict(review("migrated"))
        expected.update({k: v for k, v in source.items() if k.startswith("tests/")})
        actual = fingerprints(Path(migration.state["repository_path"]))
        if {k: v["sha256"] for k, v in actual.items()} != expected:
            raise ValueError("Ce candidat diffère du code audité. Une nouvelle revue externe est nécessaire.")


def check_host(side):
    if os.name != "nt" or ctypes.windll.shell32.IsUserAnAdmin():
        raise ValueError("Le banc exige une session Windows interactive non administrateur.")
    checked_bytes(BENCH / "CONSENT.json", CONSENT_SHA)
    _, _, python, digest = PROFILES[side]
    checked_bytes(python, digest)
    review(side)


def bundle():
    return zipfile.ZipFile(io.BytesIO(checked_bytes(BUNDLE, BUNDLE_SHA)))


def read_evidence(archive, side, action):
    business, gui = EVIDENCE[side]
    path = f"{business}/BUSINESS_RESULTS.json" if action == "business" else f"{gui}/gui/GUI_RESULTS.json"
    return json.loads(archive.read("evidence/" + path))


def archived_report(migration):
    if migration is None or migration.id != RECORDED_RUN:
        return None
    with bundle() as archive:
        status = json.loads(archive.read("VALIDATION_STATUS.json"))
        fields = ("validated_at_utc", "business_before", "business_initial_candidate", "business_final",
                  "gui_before", "gui_final", "module_routes", "platform_verdict", "reported_tokens_total",
                  "active_migration_seconds", "limitations")
        return {**{key: status[key] for key in fields},
                "captures": {side: read_evidence(archive, side, "gui")["captures"] for side in PROFILES}}


def scope(settings, project, migration, side):
    owner = project.id if side == "original" else migration.id
    return settings.data_dir.resolve() / "desktop-demo" / owner / side


def history(directory):
    runs = []
    for path in directory.glob("*/request.json"):
        req = json.loads(path.read_text(encoding="utf-8"))
        status_path = path.with_name("status.json")
        status = json.loads(status_path.read_text(encoding="utf-8")) if status_path.exists() else {"status": "starting"}
        if status["status"] in {"starting", "running"} and time.time() - req["created"] > req["timeout"] + 90:
            status.update(status="interrupted", error="La fin de cette exécution n’a pas été enregistrée.")
        runs.append({"id": path.parent.name, "action": req["action"], "created": req["created"], **status})
    return sorted(runs, key=lambda row: row["created"], reverse=True)


def describe(settings, project, migration=None):
    sides = {}
    for side in PROFILES if migration else ["original"]:
        reason = None
        try:
            check_binding(settings, project, migration, side)
            check_host(side)
        except (OSError, ValueError, KeyError) as exc:
            reason = str(exc)
        sides[side] = {"available": reason is None, "reason": reason,
                       "runs": history(scope(settings, project, migration, side))[:12]}
    record = load_record(settings, project)
    recorded = RECORDED_RUN if record and record["archive_sha256"] == ORIGINAL_ZIP else None
    try:
        archive = archived_report(migration)
        archive_error = None
    except (OSError, ValueError, KeyError, zipfile.BadZipFile):
        archive, archive_error = None, "Le dossier de preuves archivé est absent ou son intégrité a changé."
    return {"sides": sides, "recorded_id": recorded, "archive": archive, "archive_error": archive_error}


def start(settings, project, migration, side, action):
    check_binding(settings, project, migration, side)
    check_host(side)
    name, _, python, _ = PROFILES[side]
    expected = review(side)
    directory = scope(settings, project, migration, side)
    with launch_lock:
        if any(row["status"] in {"starting", "running"} and row["action"] == action for row in history(directory)):
            raise ValueError("Cette action est déjà en cours.")
        folder = directory / str(uuid.uuid4())
        folder.mkdir(parents=True)
        snapshot = copy_project(BENCH / name, folder / "app")
        if {k: v["sha256"] for k, v in fingerprints(snapshot).items()} != expected:
            raise ValueError("Les fichiers de la copie diffèrent de la revue. Lancement bloqué.")
        command = [str(python), "-E", "-s", "-B"]
        expected_ids, captures = [], []
        if action == "app":
            command += [str(snapshot / "main.py"), "--database", str(folder / "demo.sqlite3"), "--demo"]
        else:
            with bundle() as archive:
                reference = read_evidence(archive, "original", action)
            if action == "business":
                expected_ids = [row["test"] for row in reference["observations"]]
                recorder = folder / "business_runner.py"
                recorder.write_bytes(checked_bytes(BUSINESS_RUNNER, RUNNER_SHA))
                command += [str(recorder), "--root", str(snapshot), "--output", str(folder / "business.json")]
            elif action == "gui":
                expected_ids = [row["check"] for row in reference["checks"]]
                captures = reference["captures"]
                command += [str(snapshot / "tests/gui_validation.py"), "--output", str(folder / "gui")]
            else:
                raise ValueError("Action inconnue.")
        temp = folder / "temp"
        temp.mkdir()
        env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC") if key in os.environ}
        env.update(PATH=str(python.parent) + os.pathsep + str(Path(env["SYSTEMROOT"]) / "System32"),
                   TEMP=str(temp), TMP=str(temp))
        req = {"created": time.time(), "action": action, "arguments": command, "timeout": 900,
               "side": side, "project_id": project.id, "migration_id": migration.id if migration else None,
               "review_sha256": PROFILES[side][1], "consent": "explicit_external_desktop_action",
               "expected_ids": expected_ids, "capture_names": captures}
        (folder / "request.json").write_text(json.dumps(req), encoding="utf-8")
        try:
            subprocess.Popen([sys.executable, "-I", str(Path(__file__).with_name("demo_process.py")), str(folder)],
                             env=env, cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, shell=False, creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError as exc:
            (folder / "status.json").write_text(json.dumps({"status": "failed", "error": str(exc)}), encoding="utf-8")
            raise ValueError("Le superviseur externe n’a pas démarré.") from exc
    return {"id": folder.name, "status": "starting"}


def live_file(directory, run_id, name):
    folder = directory / str(run_id)
    permitted = {"stdout.log", "stderr.log", "business.json", "business.json.log", "GUI_RESULTS.json"}
    request = json.loads((folder / "request.json").read_text(encoding="utf-8"))
    if name not in permitted and name not in request["capture_names"]:
        raise LookupError("Fichier absent de cette exécution.")
    parent = folder / "gui" if name.endswith(".png") or name == "GUI_RESULTS.json" else folder
    return safe_path(parent, name).read_bytes()
