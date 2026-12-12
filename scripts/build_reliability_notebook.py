"""Execute a distinct notebook from the preserved old and new actual observations."""

from pathlib import Path
import nbformat as nb
from IPython.core.interactiveshell import InteractiveShell
from IPython.utils.capture import capture_output

ROOT = Path(__file__).resolve().parents[1]
cells = [
    nb.v4.new_markdown_cell(
        "# LegacyPilot AI — Évaluation finale de fiabilité\n\n11 décembre 2026. Les 25 observations initiales restent séparées. La nouvelle étude vise 75 essais ; les données réellement obtenues et le quota TPD déterminent les effectifs. Aucun résultat manquant n’est imputé."
    ),
    nb.v4.new_code_cell(
        "from pathlib import Path\nimport json, hashlib\nimport pandas as pd\nfrom IPython.display import display, Image\nroot=next((base for base in [Path.cwd(),*Path.cwd().parents] if (base/'experiments/reliability-v2/study.json').is_file()),Path.cwd())\nold=json.loads((root/'experiments/local_summary.json').read_text(encoding='utf-8'))\nstudy=json.loads((root/'experiments/reliability-v2/study.json').read_text(encoding='utf-8'))\nsummary=json.loads((root/'experiments/reliability-v2/summary.json').read_text(encoding='utf-8'))\ndata=pd.read_csv(root/'experiments/reliability-v2/results.csv')\nassert len(old['rows'])==25\nassert hashlib.sha256((root/'experiments/local_matrix.json').read_bytes()).hexdigest()==study['old_study_sha256']\nassert len(data)==len(study['runs'])\nassert not data[['repetition','fixture','configuration']].duplicated().any()\nprint('Observés:',len(data),'Non exécutés:',len(study['unexecuted']))\nprint('Arrêt réel du fournisseur:',study.get('quota_stop'))"
    ),
    nb.v4.new_markdown_cell(
        "## Définitions\n\nGlobal : succès / toutes les observations. Blocage : sécurité + technique + fournisseur / observations. Conditionnel à exécution : succès / baseline réelle réussie et au moins un processus cible, même si une tentative ultérieure est bloquée. Conditionnel à évaluation complète : seules issues succès ou échec fonctionnel ; ce dernier taux doit être accompagné du petit dénominateur qu’il conserve."
    ),
    nb.v4.new_code_cell(
        "display(pd.DataFrame(summary['configurations'])[['configuration','observations','successes','target_executed','fully_evaluable','global_success_rate','block_rate','conditional_success_given_execution','conditional_success_given_evaluable']])\ndisplay(pd.crosstab([data.repetition,data.configuration],data.outcome))\ndisplay(data[['repetition','fixture','configuration','outcome','target_executed','tokens_reported','wall_seconds','quota_events','format_events','connection_events']])"
    ),
    nb.v4.new_code_cell(
        "for item in study['runs']:\n    r=json.loads((root/'experiments/reliability-v2'/item['report']).read_text(encoding='utf-8'))\n    assert r['model']==study['model']\n    assert r['protocol']['manifest_sha256']==study['manifest_sha256']\n    assert r['protocol']['response_mode']==study['settings']['groq_response_mode']\n    if item['configuration']=='E':\n        assert r['tokens']==0 and not any(e['agent']=='provider' or e['kind']=='llm' for e in r['events'])\n    if item['configuration']=='D':\n        assert not any(e['kind']=='tool' and e['payload'].get('name')=='parse_with_tree_sitter' for e in r['events'])\nprint('Paramètres, absence de LLM dans E et absence d’outil Tree-sitter dans D vérifiés sur les traces réelles.')"
    ),
    nb.v4.new_markdown_cell("## Figures issues des données mesurées"),
    nb.v4.new_code_cell(
        "display(Image(filename=str(root/'deliverables/figures/reliability_outcomes.png')))\ndisplay(Image(filename=str(root/'deliverables/figures/reliability_costs.png')))"
    ),
    nb.v4.new_markdown_cell(
        "## Interprétation\n\nLa nouvelle version a réparé les cinq fixtures dans la première série C disponible. Ce constat porte sur cinq petits programmes et un seul bloc LLM achevé pour C, avec un modèle et un protocole modifiés par rapport à l’étude initiale. Les conditions ne permettent ni généralisation ni attribution à une seule amélioration. D garde des blocages de variantes et E est répété trois fois sans appels LLM. La limite quotidienne a empêché les autres répétitions. Les durées incluent attentes et contrôle ; les tokens sans compteur lors d’échecs restent inconnus. Les sources externes n’ont pas été exécutées. Les deux taux conditionnels ne doivent pas masquer les blocages."
    ),
    nb.v4.new_code_cell(
        "proofs=json.loads((root/'reports/defense-evidence.json').read_text(encoding='utf-8'))\nproof=next(p for p in proofs if p['label']=='semantics_reproduced')\nr=json.loads((root/proof['path']/'full_report.json').read_text(encoding='utf-8'))\nassert r['baseline']['verdict']=='PASSED' and r['baseline']['tests_run']==3\nassert [t['verdict'] for t in r['tests']]==['FAILED','PASSED']\nassert r['tests'][0]['failures']==2 and r['final']['verdict']=='PASSED'\nassert {'legacy_analyst','migration_planner','regression_verifier','code_transformer'} <= {e['agent'] for e in r['events'] if e['kind']=='llm'}\ndisplay(pd.DataFrame([{'phase':'baseline',**r['baseline']},{'phase':'première tentative',**r['tests'][0]},{'phase':'réparation',**r['tests'][1]},{'phase':'global',**r['final']['global_tests']}])[['phase','verdict','python_version','tests_run','failures','errors']])"
    ),
]
book = nb.v4.new_notebook(
    cells=cells,
    metadata={
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "execution": {
            "engine": "embedded IPython",
            "date": "2026-12-11",
            "scope": "actual recorded data; no model responses generated",
        },
    },
)
shell = InteractiveShell.instance()
counter = 0
for cell in book.cells:
    if cell.cell_type != "code":
        continue
    counter += 1
    with capture_output() as captured:
        result = shell.run_cell(cell.source)
    if result.error_in_exec or result.error_before_exec:
        raise RuntimeError("Notebook cell failed") from (result.error_in_exec or result.error_before_exec)
    cell.execution_count = counter
    cell.outputs = []
    if captured.stdout:
        cell.outputs.append(nb.v4.new_output("stream", name="stdout", text=captured.stdout))
    if captured.stderr:
        cell.outputs.append(nb.v4.new_output("stream", name="stderr", text=captured.stderr))
    for item in captured.outputs:
        cell.outputs.append(nb.v4.new_output("display_data", data=item.data, metadata=item.metadata))
nb.write(book, ROOT / "notebooks/reliability_final_evaluation.ipynb")
print("Executed", counter, "authored cells from actual old/new evidence")
