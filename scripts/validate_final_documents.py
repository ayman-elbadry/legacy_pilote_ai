"""Validate rendered reports and exported evidence without exposing credentials."""

import json
import sys
import zipfile
from pathlib import Path

import nbformat
import pypdfium2 as pdfium
from docx import Document

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.core.config import Settings


def main():
    summary = json.loads((ROOT / "experiments/local_summary.json").read_text(encoding="utf-8"))
    assert summary["matrix_finished"] and summary["observations"] == 25
    assert all(row["observations"] == 5 for row in summary["configurations"])
    secret = Settings().groq_api_key.encode()
    validation = {"date": "2026-12-11", "initial_comparative_observations": 25, "documents": {}}
    directory = ROOT / "runtime/report-preview"
    directory.mkdir(exist_ok=True)
    for name in [
        "rapport_pedagogique",
        "points_a_maitriser",
        "rapport_academique_final",
        "guide_code_fichier_par_fichier",
    ]:
        path = ROOT / "deliverables" / name
        content = path.with_suffix(".pdf").read_bytes()
        assert not secret or secret not in content
        document = pdfium.PdfDocument(content)
        texts = []
        outside = 0
        for page in document:
            textpage = page.get_textpage()
            texts.append(textpage.get_text_range())
            for index in range(textpage.count_chars()):
                if not textpage.get_text_range(index, 1).strip():
                    continue
                left, bottom, right, top = textpage.get_charbox(index)
                if left < -1 or bottom < -1 or right > page.get_width() + 1 or top > page.get_height() + 1:
                    outside += 1
        full = "\n".join(texts)
        if name == "rapport_pedagogique":
            assert len(texts[-1]) > 700, "Almost empty trailing page"
            assert "QUESTIONS_SOUTENANCE.md" in full, "Table filename split across lines"
            assert "reports/groq-agent-smoke.json" in full, "Table filename split across lines"
            assert "La question scientifique et les expériences à réaliser" not in full
        assert outside == 0, (name, "characters outside page", outside)
        for forbidden in [
            "103 tests ne prouvent",
            "comparaison A/B/C/D reste à réaliser",
            "bloqués par l’absence de Docker",
        ]:
            assert forbidden not in full, (name, forbidden)
        assert "sans Docker" in full and "2.7" in full
        word = Document(path.with_suffix(".docx"))
        with zipfile.ZipFile(path.with_suffix(".docx")) as archive:
            assert archive.testzip() is None
            assert not secret or all(secret not in archive.read(member) for member in archive.namelist())
        indices = sorted(
            set(
                [
                    0,
                    next(
                        (i for i, t in enumerate(texts) if "division" in t and i > 1),
                        min(3, len(document) - 1),
                    ),
                    next(
                        (i for i, t in enumerate(texts) if "local" in t and "sécurité" in t and i > 2),
                        len(document) - 1,
                    ),
                ]
            )
        )
        for index in indices:
            document[index].render(scale=1.3).to_pil().save(directory / f"{name}-{index + 1}.png")
        validation["documents"][name] = {
            "pdf_pages": len(document),
            "pdf_text_characters": len(full),
            "characters_outside_page": outside,
            "word_paragraphs": len(word.paragraphs),
            "word_tables": len(word.tables),
            "secret_scan": "passed",
            "rendered_pages": [i + 1 for i in indices],
        }
    with zipfile.ZipFile(ROOT / "deliverables/presentation_soutenance_finale.pptx") as archive:
        assert archive.testzip() is None
        assert not secret or all(secret not in archive.read(member) for member in archive.namelist())
    notebook = nbformat.read(ROOT / "notebooks/agentic_migration_evaluation.ipynb", as_version=4)
    assert all(cell.execution_count for cell in notebook.cells if cell.cell_type == "code")
    assert not any(
        output.output_type == "error"
        for cell in notebook.cells
        if cell.cell_type == "code"
        for output in cell.outputs
    )
    validation["notebook"] = "all authored code cells executed without error"
    revised = nbformat.read(ROOT / "notebooks/reliability_final_evaluation.ipynb", as_version=4)
    assert all(cell.execution_count for cell in revised.cells if cell.cell_type == "code")
    assert not any(
        o.output_type == "error" for c in revised.cells if c.cell_type == "code" for o in c.outputs
    )
    current = json.loads((ROOT / "experiments/reliability-v2/summary.json").read_text(encoding="utf-8"))
    validation["new_comparative_observations"] = current["observations"]
    validation["unexecuted"] = current["unexecuted"]
    with zipfile.ZipFile(ROOT / "deliverables/migrations/semantics-validated.zip") as archive:
        assert json.loads(archive.read("report.json"))["final"]["verdict"] == "PASSED"
        assert b"total // people" in archive.read("project/semantics.py")
    (ROOT / "reports/learning-report-validation.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(validation, ensure_ascii=False))


if __name__ == "__main__":
    main()
