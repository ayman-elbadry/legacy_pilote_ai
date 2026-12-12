"""Build a private local distribution with no credentials, dependencies or personal paths.

Raw scientific evidence remains unchanged in the workspace. Public copies redact
paths only, retain verdicts/counters, and carry their own checksums and provenance.
No publication or network transmission is performed.
"""

import hashlib
import io
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pypdfium2 as pdfium

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.core.config import Settings

BLOCKED_PARTS = {
    ".git",
    ".venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    "runtime",
    "dist",
    "test-results",
    "playwright-report",
    "FINAL_DELIVERY",
}
TEXT = {
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".cjs",
    ".mjs",
    ".json",
    ".md",
    ".txt",
    ".csv",
    ".yml",
    ".yaml",
    ".xml",
    ".rels",
    ".svg",
    ".html",
    ".css",
    ".ps1",
    ".sh",
    ".mmd",
    ".diff",
    ".patch",
    ".ipynb",
    ".toml",
    ".cfg",
    ".ini",
}
PROFILE = os.environ.get("USERPROFILE", str(Path.home()))
SUBSTITUTIONS = []
for prefix, replacement in [(PROFILE, "%USERPROFILE%"), (str(ROOT), "%PROJECT_ROOT%")]:
    for candidate in [prefix, prefix.replace("\\", "/")]:
        for _ in range(4):
            SUBSTITUTIONS.append((candidate, replacement))
            candidate = candidate.replace("\\", "\\\\")
SUBSTITUTIONS.sort(key=lambda row: len(row[0]), reverse=True)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def redact_text(text):
    for pattern, replacement in SUBSTITUTIONS:
        text = re.sub(re.escape(pattern), lambda match: replacement, text, flags=re.IGNORECASE)
    return text


def public_bytes(data, name):
    if data.startswith(b"PK\x03\x04"):
        if Path(name).name in {"engine_snapshot.zip", "validated_engine.zip"}:
            # Scientific source snapshots retain their exact recorded hashes.
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                for member in archive.namelist():
                    content = archive.read(member)
                    assert (
                        PROFILE.encode() not in content and PROFILE.replace("\\", "/").encode() not in content
                    ), member
            return data
        result = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            values = {
                m.filename: public_bytes(archive.read(m), m.filename)
                for m in archive.infolist()
                if not m.is_dir()
            }
        for member in list(values):
            if Path(member).name == "checksums.json":
                original = json.loads(values[member])
                prefix = str(Path(member).parent).replace("\\", "/")
                prefix = "" if prefix == "." else prefix + "/"
                values[member] = json.dumps({n: sha(values[prefix + n]) for n in original}, indent=2).encode()
        with zipfile.ZipFile(result, "w", zipfile.ZIP_DEFLATED) as output:
            for member, content in values.items():
                output.writestr(member, content)
        return result.getvalue()
    if data.startswith(b"%PDF"):
        doc = pdfium.PdfDocument(data)
        text = "\n".join(p.get_textpage().get_text_range() for p in doc)
        metadata = json.dumps(doc.get_metadata_dict())
        assert PROFILE.casefold() not in text.casefold() and PROFILE.casefold() not in metadata.casefold()
        return data
    if (
        Path(name).suffix.lower() in TEXT
        or Path(name).name.startswith(".")
        or Path(name).name in {"Dockerfile", "LICENSE"}
    ):
        try:
            text = data.decode("utf-8")
        except UnicodeError:
            return data
        return redact_text(text).encode("utf-8")
    return data


def allowed(name):
    path = Path(name)
    if any(p in BLOCKED_PARTS for p in path.parts) or path.name == ".env" or path.suffix in {".log", ".pyc"}:
        return False
    if name.startswith("deliverables/archive/") or name == "deliverables/LegacyPilot-AI-source.zip":
        return False
    if name.startswith("deliverables/"):
        parts = Path(name).parts
        if len(parts) > 2 and parts[1] == "screenshots":
            return path.name.startswith("audit-") or path.name in {
                "dashboard.png",
                "dashboard-mobile.png",
                "migration.png",
                "runner-local.png",
            }
        if len(parts) > 2 and parts[1] == "defense":
            return parts[2] in {
                "production-audit",
                "semantics_original",
                "semantics_reproduced",
                "semantics_product_audited",
                "semantics_original.zip",
                "semantics_reproduced.zip",
                "semantics_product_audited.zip",
            }
        if len(parts) == 2:
            return path.name.startswith(
                (
                    "rapport_academique_final",
                    "rapport_pedagogique",
                    "guide_code_fichier_par_fichier",
                    "presentation_soutenance_finale",
                    "points_a_maitriser",
                )
            ) or path.name in {
                "GUIDE_CODE_FICHIER_PAR_FICHIER.md",
                "SCRIPT_SOUTENANCE.md",
                "LIVRAISON_FINALE.md",
            }
    return True


def proof_hashes(files):
    for name in list(files):
        if Path(name).name != "checksums.json":
            continue
        names = json.loads(files[name])
        parent = Path(name).parent.as_posix()
        files[name] = json.dumps({n: sha(files[parent + "/" + n]) for n in names}, indent=2).encode()


def scan(data, name, secret):
    assert not secret or secret not in data, "Credential in " + name
    for prefix in [PROFILE, PROFILE.replace("\\", "/"), PROFILE.replace("\\", "\\\\")]:
        assert prefix.encode().lower() not in data.lower(), "Personal path in " + name
    if data.startswith(b"PK\x03\x04"):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            assert archive.testzip() is None
            for member in archive.namelist():
                scan(archive.read(member), name + "/" + member, secret)


def main():
    destination = ROOT / "FINAL_DELIVERY"
    destination.mkdir(exist_ok=True)
    secret = Settings().groq_api_key.encode()
    candidates = (
        subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT
        )
        .decode()
        .split("\0")
    )
    files, changes = {}, []
    for name in sorted(set(filter(None, candidates))):
        path = ROOT / name
        if not path.is_file() or not allowed(name):
            continue
        original = path.read_bytes()
        public = public_bytes(original, name)
        files[name] = public
        if original != public:
            changes.append(
                {
                    "path": name,
                    "original_sha256": sha(original),
                    "distribution_sha256": sha(public),
                    "change": "personal/project path redaction or container metadata/checksums",
                }
            )
    proof_hashes(files)
    files["DISTRIBUTION_PRIVACY.md"] = (
        "# Distribution privacy\n\nRaw original evidence is preserved in the developer workspace. This distribution redacts local user/project path prefixes in text evidence; verdicts, test IDs, failures, model outputs, tokens and durations are retained. Public proof checksums describe the redacted copies. The historical and live-validated engine ZIPs retain their original bytes and SHA256. Private .env, keys, runtime databases, review authority, virtual environments, node_modules, caches, old recordings with personal trace paths and old report editions are excluded. The current video records the actual interface with displayed home prefixes masked; no verdict or activity is simulated.\n"
    ).encode()
    files["DISTRIBUTION_REDACTIONS.json"] = json.dumps(changes, indent=2).encode()
    archive_path = destination / "LegacyPilot-AI-source.zip"
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            scan(data, name, secret)
            archive.writestr(name, data)
    # The same public source archive is made available at the established path.
    (ROOT / "deliverables/LegacyPilot-AI-source.zip").write_bytes(archive_path.read_bytes())
    bundle = {}
    for name, data in files.items():
        target = None
        if name.startswith("deliverables/defense/"):
            target = name.removeprefix("deliverables/")
        elif name.startswith("deliverables/") and len(Path(name).parts) == 2:
            target = Path(name).name
        elif name.startswith(("docs/", "experiments/", "reports/", "notebooks/")):
            target = name
        elif name in {
            "FINAL_AUDIT.md",
            "FINAL_ACCEPTANCE_REPORT.md",
            "PROJECT_STATUS.md",
            "FINALIZATION_STATUS.md",
            "DISTRIBUTION_PRIVACY.md",
            "DISTRIBUTION_REDACTIONS.json",
        }:
            target = name
        if target:
            bundle[target] = data
    # Copies outside the source ZIP keep standalone proof hashes valid too.
    for name, data in bundle.items():
        output = destination / name
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)
    state = json.loads((ROOT / "experiments/reliability-v2/summary.json").read_text())
    checks = json.loads((ROOT / "reports/verification-summary.json").read_text())
    readme = f"""# LegacyPilot AI — Livraison auditée du 11 décembre 2026

Extraire LegacyPilot-AI-source.zip dans un dossier de votre choix, puis ouvrir PowerShell DANS ce dossier :

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\\Install-LegacyPilot.ps1
# Configurer sa propre clé Groq, son modèle et les interpréteurs dans .env.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\\Start-LegacyPilot.ps1
```

Interface : http://127.0.0.1:5173 ; API : http://127.0.0.1:8000/docs. Arrêt : ajouter -Stop au script de démarrage.

Prérequis : Python 3.14, Node >=20 avec npm et Git. Python 2.7.18 est nécessaire à la baseline locale et doit être installé séparément si absent, sans installation silencieuse. Aucun secret n’est inclus. Voir docs/INSTALLATION_FINALE.md et docs/DEVELOPER_REVIEW.md.

Produit : {checks["backend"]["passed"]} tests backend, {checks["frontend"]["passed"]} frontend et {checks["browser"]["passed"]} parcours Chromium réussis. Migration Groq réelle semantics : baseline 3 tests, deux régressions, correction et trois tests finaux réussis (6 328 tokens déclarés). Le code exact de cette validation est archivé séparément ; les dernières protections de noms ZIP et helpers de tests sont couvertes par la suite finale.

Campagne historique : {state["observations"]}/75 observations, {state["unexecuted"]} non exécutées après TPD. Après arrêt des services, reprise exclusivement par `.\\.venv\\Scripts\\python.exe scripts/resume_frozen_campaign.py --approve-reviewed-plans`. Aucune supériorité générale du multi-agents n’est établie.

Présentation : presentation_soutenance_finale.pptx et .pdf. Rapports : rapport_academique_final.pdf/.docx et rapport_pedagogique.pdf/.docx. Guide du code : guide_code_fichier_par_fichier.pdf/.docx. Scénario : docs/demo.md. Lecteur hors ligne : defense/production-audit/demonstration-hors-ligne.html. La vidéo navigue réellement dans les preuves d’une migration terminée ; ce n’est pas un nouvel appel Groq en direct.

Le projet indépendant legacy_inventory_python2.zip n’a pas été trouvé dans les dossiers inspectés : sa migration reste non validée. Le test moyen développeur à 30 modules valide la mécanique Fissix, les tests réels et le parcours de revue, sans LLM. Les variantes inconnues nécessitent une vraie revue humaine et les opérations demandant isolation restent bloquées. subprocess et venv ne sont pas des sandboxes. RemoteRunner et une validation distante de dépôt externe restent non opérationnels. Installation propre testée sur le même PC, pas sur un second ordinateur physique.

Les copies de diffusion expurgent les préfixes de chemins personnels, sans modifier les verdicts ou compteurs ; voir DISTRIBUTION_PRIVACY.md et DISTRIBUTION_REDACTIONS.json. Les preuves brutes restent conservées localement. Aucun fichier n’a été publié ou envoyé au professeur. Contrôler FINAL_ACCEPTANCE_REPORT.md avant la démonstration.
"""
    (destination / "README_LIVRAISON.md").write_text(readme, encoding="utf-8")
    scan(archive_path.read_bytes(), archive_path.name, secret)
    hashes = {
        p.relative_to(destination).as_posix(): sha(p.read_bytes())
        for p in destination.rglob("*")
        if p.is_file() and p.name != "DELIVERY_MANIFEST.json"
    }
    manifest = {
        "date": "2026-12-11",
        "files": hashes,
        "source_files": len(files),
        "redacted_items": len(changes),
        "source_archive_sha256": sha(archive_path.read_bytes()),
        "secret_and_personal_path_scan": "passed",
        "excluded_dependencies_and_private_runtime": True,
        "published": False,
    }
    (destination / "DELIVERY_MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (ROOT / "reports/final-bundle-validation.json").write_text(
        json.dumps(
            {
                "date": "2026-12-11",
                "files": len(hashes),
                "source_files": len(files),
                "redacted_items": len(changes),
                "archive_sha256": manifest["source_archive_sha256"],
                "credential_scan": "passed",
                "personal_path_scan": "passed",
                "publication": "none",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(
        "FINAL_DELIVERY verified:",
        len(hashes),
        "files;",
        len(files),
        "source entries;",
        len(changes),
        "redacted copies",
    )


if __name__ == "__main__":
    main()
