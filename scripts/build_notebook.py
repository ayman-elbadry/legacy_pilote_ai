"""Build and execute the notebook using measured static results, never invented runs."""

from pathlib import Path

import nbformat as nbf
from IPython.core.interactiveshell import InteractiveShell
from IPython.utils.capture import capture_output

root = Path(__file__).resolve().parents[1]
cells = [
    nbf.v4.new_markdown_cell(
        "# LegacyPilot AI — Évaluation\n\nAgentic Minds · Université Hassan II · 10 décembre 2026\n\nCe notebook distingue le jeu statique historique du 27 novembre et la nouvelle matrice locale réelle A/B/C/D/E sans Docker. Le premier jeu n’exécute aucun test ; la seconde partie utilise Python 2.7.18, Python 3.14, Groq et les fixtures auditées. Les blocages et limites sont conservés."
    ),
    nbf.v4.new_code_cell(
        "from pathlib import Path\nimport json\nimport pandas as pd\nimport matplotlib.pyplot as plt\nfrom IPython.display import display\nroot = Path.cwd()\ndata = pd.read_csv(root / 'experiments/static_results.csv')\nmanifest = json.loads((root / 'experiments/manifest.json').read_text())\ndisplay(data)\nmanifest"
    ),
    nbf.v4.new_markdown_cell(
        "## Nettoyage et validation des observations\n\nConserver les blocages ; distinguer absence de tests et succès. Les durées sont des timings locaux sans contrôle de charge ni répétitions statistiques."
    ),
    nbf.v4.new_code_cell(
        "numeric = ['python_files','legacy_issues','symbols','changed_files','python3_compilable_files','duration_seconds','tests_executed','tokens']\ndata[numeric] = data[numeric].apply(pd.to_numeric, errors='coerce')\nassert data[['project','parser']].duplicated().sum() == 0\nassert (data.status == 'STATIC_ONLY').all()\nassert data.tests_executed.sum() == 0\ndisplay(data[numeric].describe().round(4))"
    ),
    nbf.v4.new_markdown_cell(
        "## Comparaison statique des parseurs\n\nL’AST Python 3 n’accepte pas certaines syntaxes Python 2. Le nombre de patterns détectés dépend des règles implémentées et n’est pas une mesure de précision ou de rappel sans annotation de référence."
    ),
    nbf.v4.new_code_cell(
        "comparison = data.pivot(index='project', columns='parser', values=['legacy_issues','symbols'])\ndisplay(comparison)\nfigures = root / 'deliverables/figures'\nfigures.mkdir(parents=True, exist_ok=True)\nplt.rcParams.update({'font.size': 11})\nfig, ax = plt.subplots(figsize=(9, 4.5))\ndata.pivot(index='project', columns='parser', values='legacy_issues').plot.bar(ax=ax, color=['#9aa5b8','#7662d8'])\nax.set(title='Patterns legacy détectés — observations statiques', xlabel='Fixture', ylabel='Nombre de patterns')\nax.tick_params(axis='x', rotation=0)\nax.legend(title='Parseur')\nfig.tight_layout()\nfig.savefig(figures / 'static_patterns.png', dpi=180)\nplt.show()"
    ),
    nbf.v4.new_code_cell(
        "fig, ax = plt.subplots(figsize=(9, 4.5))\ndata.pivot(index='project', columns='parser', values='duration_seconds').plot.bar(ax=ax, color=['#9aa5b8','#7662d8'])\nax.set(title='Durées locales de l’analyse et conversion statiques', xlabel='Fixture', ylabel='Secondes (une observation par condition)')\nax.tick_params(axis='x', rotation=0)\nfig.tight_layout()\nfig.savefig(figures / 'static_durations.png', dpi=180)\nplt.show()\ndisplay(data.groupby('parser')[['legacy_issues','symbols','duration_seconds']].agg(['mean','sum']))"
    ),
    nbf.v4.new_markdown_cell(
        "## Hypothèses et interprétation\n\n- H1 (régressions) : non évaluée, aucune baseline de dépôt exécutée.\n- H2 (feedback) : non évaluée expérimentalement ; seuls les contrôles du graphe sont testés avec doublures.\n- H3 (Tree-sitter) : observations partielles d’extraction syntaxique, insuffisantes pour une conclusion sur la fiabilité des migrations.\n- H4 (coût) : non évaluée, zéro appel LLM et timings statiques seulement.\n\n## Limites\n\nCinq fixtures contrôlées, règles limitées, une mesure temporelle par condition, pas de baseline fonctionnelle, pas de modèle réel, biais de compatibilité de l’AST et absence de contrôles de charge. Les dépôts publics ont été téléchargés et leurs licences vérifiées, mais pas exécutés.\n\n## Conclusion\n\nLe notebook établit une chaîne reproductible depuis les mesures enregistrées jusqu’aux tableaux et figures. Il ne permet pas encore de valider les hypothèses sur la supériorité d’une architecture multi-agents. Les expériences complètes doivent être réalisées dans une sandbox opérationnelle avec un fournisseur configuré."
    ),
]
cells[-1] = nbf.v4.new_markdown_cell(
    "## Portée du jeu statique historique\n\nCes dix observations ne permettent pas, à elles seules, d’évaluer les hypothèses sur les régressions ou le feedback. Le détecteur AST-only diffère aussi par ses règles. Les durées statiques ne mesurent pas le coût des agents. Les résultats fonctionnels nouveaux sont présentés séparément ci-dessous."
)
cells.extend(
    [
        nbf.v4.new_markdown_cell(
            "## Migration pilote avec les quatre agents et Groq\n\nTrace réelle distincte du protocole comparatif : baseline Python 2, régressions après Fissix, feedback, correction LLM, tests finaux. Les erreurs fournisseur et reprises font partie des événements."
        ),
        nbf.v4.new_code_cell(
            "pilot = json.loads((root / 'experiments/local-runs/b4d512be-15c9-4478-8578-f8c880063201.json').read_text(encoding='utf-8'))\nassert pilot['final']['verdict'] == 'PASSED'\nassert pilot['baseline']['tests_run'] == 3\ndisplay(pd.DataFrame([{'stage':'baseline', **pilot['baseline']}] + [{'stage':f'attempt {i+1}', **r} for i,r in enumerate(pilot['tests'])] + [{'stage':'global', **pilot['final']['global_tests']}])[['stage','verdict','python_version','tests_run','failures','errors','duration']])\nprint('Tokens déclarés, reprises comprises:', pilot['tokens'])"
        ),
        nbf.v4.new_markdown_cell(
            "## Matrice locale A/B/C/D/E\n\nMême modèle, température, budgets et politique de confiance. Ordre mélangé, graine 26, une répétition sur cinq fixtures. Aucun mock. La liste des variantes auditées peut bloquer un correctif valide mais différent de l’AST préautorisé. Les dépôts externes et le runner distant n’ont pas été exécutés."
        ),
        nbf.v4.new_code_cell(
            "local = pd.read_csv(root / 'experiments/local_results.csv')\nlocal_summary = json.loads((root / 'experiments/local_summary.json').read_text(encoding='utf-8'))\nassert not local[['fixture','configuration']].duplicated().any()\nassert (local.loc[local.configuration.eq('E'),'tokens'] == 0).all()\nassert (local.loc[local.configuration.eq('D'),'tree_sitter_tool_calls'] == 0).all()\ndisplay(local[['fixture','configuration','status','baseline_verdict','success','regression_observed','correction_attempts','tokens','execution_seconds']])\ndisplay(pd.DataFrame(local_summary['configurations']))"
        ),
        nbf.v4.new_code_cell(
            "status_table = pd.crosstab(local.configuration, local.status).reindex(list('ABCDE'), fill_value=0)\ndisplay(status_table)\nfig, ax = plt.subplots(figsize=(9, 4.8))\nstatus_table.plot.bar(stacked=True, ax=ax, colormap='Set2')\nax.set(title='Résultats réels des cinq configurations — une répétition', xlabel='Configuration', ylabel='Nombre de fixtures')\nax.tick_params(axis='x', rotation=0)\nax.legend(title='État enregistré', fontsize=9)\nfig.tight_layout()\nfig.savefig(figures / 'local_outcomes.png', dpi=180)\nfrom IPython.display import Image as DisplayImage\ndisplay(DisplayImage(filename=str(figures / 'local_outcomes.png')))\nplt.close(fig)"
        ),
        nbf.v4.new_markdown_cell(
            "## Interprétation et limites\n\nLe pilote prouve qu’une boucle réelle peut détecter et réparer les deux régressions couvertes de semantics sans Docker. Il ne prouve pas une équivalence générale. La matrice conserve les succès, régressions observées et blocages : un blocage de provenance n’est pas une régression, et une tentative n’est pas nécessairement une réparation réussie. Les tokens proviennent des compteurs Groq, les durées incluent les attentes ; aucun prix n’est inventé. La couverture des fixtures est inconnue. Une seule répétition et un petit corpus ne justifient ni significativité statistique ni classement général. L’ablation D confond l’absence de Tree-sitter et une détection AST moins riche. Le mode local n’est pas une isolation de sécurité ; les trois dépôts externes restent hors exécution locale."
        ),
    ]
)
notebook = nbf.v4.new_notebook(
    cells=cells,
    metadata={"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}},
)
directory = root / "notebooks"
directory.mkdir(exist_ok=True)
shell = InteractiveShell.instance()
shell.run_cell("import matplotlib; matplotlib.use('Agg')")
count = 0
for index, cell in enumerate(notebook.cells):
    if cell.cell_type != "code":
        continue
    for figure_name in ["static_patterns.png", "static_durations.png"]:
        if figure_name in cell.source:
            cell.source += (
                "\nfrom IPython.display import Image as DisplayImage\n"
                f"display(DisplayImage(filename=str(figures / '{figure_name}')))"
            )
    print("Executing authored notebook cell", index, flush=True)
    count += 1
    with capture_output() as captured:
        result = shell.run_cell(cell.source)
    if result.error_in_exec or result.error_before_exec:
        raise RuntimeError("Notebook cell failed") from (result.error_in_exec or result.error_before_exec)
    cell.execution_count = count
    cell.outputs = []
    if captured.stdout:
        cell.outputs.append(nbf.v4.new_output("stream", name="stdout", text=captured.stdout))
    if captured.stderr:
        cell.outputs.append(nbf.v4.new_output("stream", name="stderr", text=captured.stderr))
    for output in captured.outputs:
        cell.outputs.append(nbf.v4.new_output("display_data", data=output.data, metadata=output.metadata))
notebook.metadata["execution"] = {
    "engine": "embedded IPython",
    "reason": "Jupyter subprocess transport stalled on this Windows host; authored cells executed directly",
    "date": "2026-12-10",
}
nbf.write(notebook, directory / "agentic_migration_evaluation.ipynb")
print("Executed notebook:", directory / "agentic_migration_evaluation.ipynb")
