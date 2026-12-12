"""Write current status documents and verification counts from actual artifacts."""

import json
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    summary = json.loads((ROOT / "experiments/local_summary.json").read_text(encoding="utf-8"))
    suites = ET.parse(ROOT / "reports/backend-tests.xml").getroot().findall("testsuite")
    total = sum(int(s.get("tests", 0)) for s in suites)
    failed = sum(int(s.get("failures", 0)) + int(s.get("errors", 0)) for s in suites)
    skipped = sum(int(s.get("skipped", 0)) for s in suites)
    front = json.loads((ROOT / "reports/vitest-results.json").read_text(encoding="utf-8"))
    browser = json.loads((ROOT / "reports/playwright-results.json").read_text(encoding="utf-8"))
    coverage = json.loads((ROOT / "reports/coverage.json").read_text(encoding="utf-8"))["totals"][
        "percent_covered"
    ]
    bandit = json.loads((ROOT / "reports/bandit.json").read_text(encoding="utf-8"))
    verification = {
        "date": "2026-12-10",
        "backend": {
            "passed": total - failed - skipped,
            "failed": failed,
            "skipped": skipped,
            "coverage_percent": coverage,
            "evidence": "reports/backend-tests.xml",
        },
        "frontend": {
            "passed": front["numPassedTests"],
            "failed": front["numFailedTests"],
            "evidence": "reports/vitest-results.json",
        },
        "browser": {
            "passed": browser["stats"]["expected"],
            "failed": browser["stats"]["unexpected"],
            "skipped": browser["stats"]["skipped"],
            "evidence": "reports/playwright-results.json",
        },
        "build": "passed; large Monaco chunk warning retained",
        "static_experiments": 10,
        "full_experiments": {
            "attempted": summary["observations"],
            "passed": sum(row["successes"] for row in summary["configurations"]),
            "blocked": sum(row["blocked"] for row in summary["configurations"]),
        },
        "local_matrix_finished": summary["matrix_finished"],
        "sandbox_runtime": "LocalPythonRunner verified on audited fixtures; no OS isolation. Docker unavailable and not tested.",
        "remote_runner": "proposal only, not connected or tested; no upload",
        "postgresql": "not validated",
        "live_llm": "Groq qwen/qwen3.8-27b; all four agents used in real passing semantics pilot",
        "groq_migration_id": "b4d512be-15c9-4478-8578-f8c880063201",
        "groq_successful_run_tokens": 21365,
        "bandit": {
            "total": len(bandit["results"]),
            "low": sum(r["issue_severity"] == "LOW" for r in bandit["results"]),
            "medium": sum(r["issue_severity"] == "MEDIUM" for r in bandit["results"]),
            "high": sum(r["issue_severity"] == "HIGH" for r in bandit["results"]),
        },
        "notebook": "executed with embedded IPython; real static and local data kept separate",
        "datasets": "3 pinned external repositories retained without execution; 5 approved local fixtures",
    }
    (ROOT / "reports/verification-summary.json").write_text(
        json.dumps(verification, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    table = "| Configuration | Observations | Succès | Bloqués | Régressions observées | Tentatives de correction | Tokens | Secondes* |\n|---|---:|---:|---:|---:|---:|---:|---:|\n"
    for r in summary["configurations"]:
        table += f"| {r['configuration']} | {r['observations']} | {r['successes']} | {r['blocked']} | {r['regressions_observed']} | {r['correction_attempts']} | {r['tokens']} | {r['execution_seconds']:.2f} |\n"
    content = f"""# Finalisation sans Docker — 10 décembre 2026

## Résultat prioritaire atteint

La migration réelle de semantics a réussi avec quatre agents et Groq, sans Docker. Identifiant : b4d512be-15c9-4478-8578-f8c880063201. Baseline Python 2.7.18 : 3 tests réussis ; première conversion Fissix : 2 échecs de division sous Python 3.14 ; feedback du vérificateur et correction LLM ; 3 tests réussis puis validation globale PASSED. Deux tentatives, 21 365 tokens déclarés, reprises incluses. Les tests, événements, approbation et diffs sont dans experiments/local-runs/. Ce pilote est distinct de la matrice comparative.

## Vérifications du logiciel

- Backend : {verification["backend"]["passed"]} tests réussis, {failed} échec, {skipped} ignoré ; couverture du périmètre mesuré {coverage:.2f} %.
- Frontend : {verification["frontend"]["passed"]} tests réussis, {verification["frontend"]["failed"]} échec.
- Chromium : {verification["browser"]["passed"]} tests réussis, {verification["browser"]["failed"]} échec, {verification["browser"]["skipped"]} ignoré.
- Build React réussi ; avertissement de taille du module Monaco conservé.
- Python 2.7.18 installé avec accord explicite dans le dossier utilisateur dédié. Python 3.14 par défaut conservé, PATH et associations inchangés. Signature officielle valide : reports/python27-installer.json.
- Quatre modes TestRunner : local testé ; static testé sans exécution ; docker conservé mais non testé ici ; remote préparé mais non opérationnel.

## Expériences comparatives réelles

{summary["observations"]} observations enregistrées sur 25 prévues ; matrice terminée : {summary["matrix_finished"]}. Ordre mélangé (graine 26), une répétition par fixture et configuration. A : LLM seul ; B : sans feedback ; C : avec feedback ; D : sans Tree-sitter ; E : Fissix seul.

{table}
*Durées cumulées du moteur, attentes fournisseur incluses. Les reprises et blocages sont conservés. Les régressions sont des échecs de tests couverts après une baseline réussie ; un blocage avant exécution n’est pas une régression. Une tentative de correction ne garantit pas une réparation réussie. Les tokens sont rapportés par Groq, pas estimés. Aucun coût monétaire ni couverture des fixtures n’est inventé.

Les quotas, erreurs de format, boucles d’outils non convergentes et variantes AST non autorisées peuvent limiter les essais. Le corpus est petit et la politique d’audit restreint les propositions du modèle. D utilise aussi une détection AST moins riche. Cette étude descriptive ne démontre pas de supériorité statistique. Données : experiments/local_results.csv et local_summary.json ; protocole : local_matrix.json ; traces complètes : local-runs/.

## Limites de sécurité et fonctionnalités ouvertes

Le runner local utilise subprocess avec shell=False, timeout et environnement minimal sans clé LLM. Il ne fournit aucune isolation équivalente à Docker ou à une VM : droits Windows, disque, réseau, CPU et RAM restent ceux du processus utilisateur. Il n’exécute que les cinq fixtures de développeur auditées, leurs tests inchangés et les variantes déjà approuvées. Le manifeste, l’application et la machine doivent être de confiance. Toute modification non autorisée, lien, jonction ou fichier supplémentaire est bloqué, et la copie temporaire est contrôlée avant exécution.

Les imports GitHub/ZIP inconnus ne sont jamais autorisés automatiquement localement. Le runner distant retourne BLOCKED : contrat et proposition GitHub Actions documentés, aucun connecteur opérationnel ni essai distant. Les trois dépôts externes restent non exécutés. PostgreSQL/Compose, dépendances de projets externes, couverture des fixtures et tests de caractérisation restent à valider ou développer. Aucun dépôt ou fichier n’a été publié.

## Tester et présenter

Suivre README.md puis docs/no_docker.md. Lancer les trois terminaux API/worker/React ; choisir Nouvelle migration > Fixture approuvée > semantics, examiner la baseline et approuver le plan. Les onglets Vérification et Agents montrent les erreurs et corrections. Un nouvel essai dépend de la disponibilité réelle de Groq ; conserver un blocage comme tel. La trace pilote est déjà consultable. Scénario détaillé : docs/demo.md. Rapports mis à jour : deliverables/rapport_pedagogique.pdf et rapport_academique.pdf, avec versions Word ; points à maîtriser : deliverables/points_a_maitriser.pdf.
"""
    content = content.replace(
        "Durées cumulées du moteur", "Durées cumulées de bout en bout, entre création et mesure finale"
    )
    content += "\nLes durées comparatives proviennent des horodatages réels de création et de mesure finale, frais de contrôle et attentes compris. Le compteur moteur historique perdait le temps avant approbation ; il est conservé séparément et a été corrigé après cette étude. Les tokens totalisent les compteurs disponibles des réponses structurées réussies ; la consommation des requêtes échouées sans compteur reste inconnue.\n"
    (ROOT / "FINALIZATION_STATUS.md").write_text(content, encoding="utf-8")
    (ROOT / "PROJECT_STATUS.md").write_text(
        content.replace("# Finalisation sans Docker", "# État courant du projet sans Docker", 1)
        + "\nLa version antérieure demeure dans l’historique Git. Le développement existant a été adapté, pas recommencé.\n",
        encoding="utf-8",
    )
    (ROOT / "docs/evaluation.md").write_text(
        """# Évaluation scientifique sans Docker

Question : les outils, la mémoire et le feedback améliorent-ils la fiabilité par rapport au LLM seul ? H1 concerne les régressions, H2 les corrections, H3 Tree-sitter et H4 le coût en tokens/temps.

Le protocole fixe cinq fixtures auditées et cinq configurations A/B/C/D/E. Le modèle est qwen/qwen3.8-27b via Groq, température 0, maximum 30 000 tokens par run, 3 tentatives par tâche et 600 secondes par défaut. Les paramètres effectifs sont aussi enregistrés dans chaque rapport de la matrice. Ordre mélangé avec graine 26 ; une répétition. Les empreintes source et du manifeste sont conservées. Le pilote exploratoire est séparé de la matrice ; son provider a été ajusté en cours de reprise pour réduire les prompts répétés. Un formatage ultérieur du code ne change pas le comportement de la matrice chargée en mémoire.

A effectue un appel de transformation LLM et compare les tests ; B emploie les rôles sans réparation ni replanification ; C conserve feedback/mémoire/réparation ; D retire Tree-sitter et ses outils ; E utilise Fissix seul et aucun LLM. Tous suivent la même politique de provenance et les tests originaux. Les scripts ne fournissent pas les correctifs préaudités au modèle et n’auto-approuvent jamais ses nouvelles variantes. L’option explicite d’approbation développeur examine le périmètre du plan ; l’interface conserve sa validation humaine.

"""
        + table
        + """\nSuccès : verdict final PASSED avec baseline et tests concordants. Régression observée : vérification FAILED après baseline PASSED, sur les comportements testés. Blocage : outil, politique de confiance, provider ou budget empêchant de conclure. Tentatives de correction : essais après le premier, pas nécessairement réussis. Durées : temps du moteur incluant les attentes fournisseur ; tokens : compteurs réels et cumulés sur reprise. La couverture des fixtures et le coût monétaire restent inconnus.

Les variantes de code permises par l’audit peuvent bloquer des correctifs structurellement différents mais plausibles. Le LLM peut aussi ne pas converger dans la limite de sélection d’outils. Ne pas assimiler ces blocages à une régression ni ignorer leur fréquence dans le bilan. Le nombre de répétitions et le corpus ne justifient ni test de significativité ni généralisation. L’ablation AST-only possède un détecteur de patterns plus limité, ce qui confond une partie de H3.

Les dix observations statiques historiques sont conservées séparément dans static_results.csv. Les nouveaux résultats réels sont dans local_results.csv, local_summary.json et local-runs/. Le notebook exécute ces données séparément et illustre le pilote réel. Les tests du graphe avec doubles ne sont pas des observations scientifiques sur le LLM.

Bottle, Click et Requests restent disponibles à des commits précis avec licences/empreintes dans datasets/sources.json ; ils n’ont pas été exécutés localement. Leur validation exige une exécution distante isolée autorisée. RemoteRunner est préparé et non opérationnel ; aucun fichier n’a été transmis.
""",
        encoding="utf-8",
    )
    evaluation_path = ROOT / "docs/evaluation.md"
    evaluation = evaluation_path.read_text(encoding="utf-8").replace(
        "Durées : temps du moteur incluant les attentes fournisseur",
        "Durées : horodatages réels de création et de mesure finale, attentes et frais de contrôle inclus",
    )
    evaluation += "\nLe compteur moteur de cette version expérimentale perdait le temps avant approbation. Les données conservent cette valeur sous original_engine_recorded_seconds, mais les comparaisons utilisent les horodatages réels. La conservation du temps et des observations sur reprise a été corrigée et testée séparément après le démarrage de la matrice ; le processus de l’étude a conservé ses modules initiaux. Les requêtes échouées sans compteur ont une consommation de tokens inconnue.\n"
    evaluation_path.write_text(evaluation, encoding="utf-8")
    manifest_path = ROOT / "experiments/manifest.json"
    historical = json.loads(manifest_path.read_text(encoding="utf-8"))
    historical.update(
        date="2026-12-10",
        scope="Historical static observations plus separate real local fixture study",
        configurations_A_B_C_D="See local_matrix.json and local_summary.json",
        local_configurations="ABCDE",
        local_observations=summary["observations"],
        blockers=[
            "Docker unavailable, optional for approved local fixtures",
            "Remote runner not operational; external sources not executed",
        ],
        note="Local pilot passed; comparative outcomes retained; no statistical superiority claim",
    )
    historical["hypotheses"] = {
        "H1": "descriptive local observations only",
        "H2": "real pilot repair and comparative outcomes recorded",
        "H3": "confounded AST-only ablation; no general parser-quality claim",
        "H4": "actual tokens and times recorded; no monetary cost inferred",
    }
    manifest_path.write_text(json.dumps(historical, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(verification, ensure_ascii=False))


if __name__ == "__main__":
    main()
