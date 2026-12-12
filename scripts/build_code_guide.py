"""Teach the actual repository file by file, reading source without executing it."""

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.build_learning_report import setup_fonts, section, paragraph, code, table, build_pdf, build_docx

PURPOSES = {
    "frontend/src/services/display.ts": (
        "Masque les préfixes de dossiers personnels dans les traces affichées et enregistrées à l’écran.",
        "Une assertion -2.5 != -3 reste identique ; seul C:/Users/nom est remplacé par %USERPROFILE%. Les preuves brutes stockées ne sont pas modifiées.",
    ),
    "backend/app/testing/developer_review.py": (
        "Autorité de revue humaine : inventaire exact, opérations à examiner, registre signé et validation des variantes.",
        "Un changement d’un seul octet crée une nouvelle empreinte. L’agent ne dispose d’aucun outil pour approuver cette empreinte ; le développeur utilise un terminal interactif après lecture du code.",
    ),
    "frontend/src/components/TrustReviewInfo.tsx": (
        "Affiche l’attente de revue, l’empreinte, les alertes et la procédure du développeur sans accorder de confiance depuis le navigateur.",
        "Un ZIP s’analyse sans exécution. Le bouton Reprendre ne peut exécuter sa variante qu’après validation du registre côté runner.",
    ),
    "frontend/src/components/RecordedCampaigns.tsx": (
        "Présente les campagnes enregistrées et sépare les observations des essais non exécutés.",
        "Un taux de 5/5 sur une petite condition ne devient pas une preuve de supériorité générale ; les dénominateurs et blocages restent visibles.",
    ),
    "backend/app/main.py": (
        "Entrée FastAPI : configuration, base, routes, CORS et authentification locale.",
        "create_app crée une application, pas une migration. La clé Groq reste côté serveur.",
    ),
    "backend/app/api/routes.py": (
        "Contrôleur HTTP : imports, démarrage, approbation, événements et exports.",
        "POST /projects/import/fixture avec fixture_id=semantics crée une provenance explicite. Un ZIP du même nom ne reçoit pas cette autorisation.",
    ),
    "backend/app/core/config.py": (
        "Contrat des variables .env et des limites du système.",
        "TEST_RUNNER=local choisit un runner ; il ne rend pas tous les projets exécutables.",
    ),
    "backend/app/core/security.py": (
        "Validation des chemins, URLs et entrées dangereuses.",
        "Un chemin ../secret.py doit être rejeté avant lecture ou écriture.",
    ),
    "backend/app/schemas/domain.py": (
        "Contrats Pydantic : tâches, décisions, patches, tests et entrées API.",
        "Une SourceEdit nomme un fichier, un ancien texte exact et un nouveau texte. Elle n’autorise pas une commande shell.",
    ),
    "backend/app/database/models.py": (
        "Tables SQLAlchemy pour projets, migrations, événements, mémoire, jobs et expériences.",
        "Migration.state stocke le contexte courant ; Event conserve les observations dans le temps.",
    ),
    "backend/app/database/session.py": (
        "Création des connexions et sessions de base de données.",
        "SQLite sert en local. La présence d’un adaptateur PostgreSQL ne prouve pas son déploiement ici.",
    ),
    "backend/app/repositories/store.py": (
        "Transactions, états, journaux, mémoire et réclamation de jobs.",
        "claim permet à un worker de réclamer un job queued sans qu’un deuxième worker le réclame simultanément.",
    ),
    "backend/app/services/migration_service.py": (
        "Cas d’usage : importer, copier, créer la migration, approuver et exporter.",
        "Le projet original reste conservé ; les modifications se font dans un workspace dédié.",
    ),
    "backend/app/workers/worker.py": (
        "Consommateur de file durable : crée le contexte et lance ou reprend le graphe.",
        "L’API renvoie vite ; le worker effectue les tâches longues. Une exception de quota produit un état bloqué, pas PASSED.",
    ),
    "backend/app/workflows/state.py": (
        "Structure du contexte partagé entre nœuds LangGraph.",
        "baseline_results est la référence ; previous_errors est le feedback ; token_usage est un compteur, pas un secret.",
    ),
    "backend/app/workflows/context.py": (
        "Raccorde outils autorisés, store, runner, provider, événements et budgets.",
        "guard empêche de poursuivre lorsque le budget est épuisé ou que l’utilisateur annule.",
    ),
    "backend/app/workflows/migration_graph.py": (
        "Orchestration réelle : analyse, baseline, plan, interrupt, transformation, vérification, correction et rollback.",
        "Un FAILED peut revenir à transform ; un dépassement borné restaure le checkpoint. Une approbation reprend le thread existant.",
    ),
    "backend/app/agents/base_agent.py": (
        "Socle : permissions, cache de lectures, boucle d’observation et compteurs LLM.",
        "Relire le même fichier utilise le cache de cette instance. run_unit_tests n’est jamais mis en cache.",
    ),
    "backend/app/agents/legacy_analyst.py": (
        "Inventorie le code et demande une analyse structurée au modèle.",
        "Sur semantics, il doit distinguer le risque de division et l’usage de unicode.",
    ),
    "backend/app/agents/migration_planner.py": (
        "Construit des tâches avec dépendances, périmètre, critères et risques à approuver.",
        "Les modifications d’un même fichier sont groupées pour éviter des états intermédiaires déjà connus comme régressifs.",
    ),
    "backend/app/agents/code_transformer.py": (
        "Applique Fissix puis, si nécessaire, un correctif LLM à contexte exact.",
        "Après restauration du checkpoint, la base Fissix est reconstruite avant la réparation minimale ; les tests restent protégés.",
    ),
    "backend/app/agents/regression_verifier.py": (
        "Contrôle la syntaxe et les vrais tests, compare la baseline et transmet les erreurs.",
        "Une recommandation du modèle ne peut pas transformer une absence de preuve en réussite.",
    ),
    "backend/app/agents/prompt_context.py": (
        "Condense le contexte transmis au modèle sans supprimer les preuves brutes.",
        "Le prompt reçoit une trace bornée et signale sa troncature ; les sorties complètes restent enregistrées.",
    ),
    "backend/app/llm/providers.py": (
        "Interface provider, compatibilité du mode antérieur et doublure de tests.",
        "MockLLMProvider sert aux tests du produit. Il n’est pas sélectionnable comme succès de migration dans .env.",
    ),
    "backend/app/llm/reliable_chat.py": (
        "Appels Groq JSON réels, validation, reprises bornées et télémétrie sans secrets.",
        "HTTP 429 déclenche un délai borné ; TPD arrête les appels quotidiens. Les champs inconnus du JSON sont rejetés.",
    ),
    "backend/app/tools/contracts.py": (
        "Schémas d’arguments des outils et catalogue exposé aux agents.",
        "read_source_file attend file, pas files. Une erreur d’argument peut être renvoyée au modèle sans exécuter une action inconnue.",
    ),
    "backend/app/tools/tree_sitter_tools.py": (
        "Lecture, Tree-sitter, AST, inventaire, complexité et règles communes de risques.",
        "C et D partagent les règles tokenize ; D retire l’arbre et l’outil Tree-sitter. Les mots dans des commentaires ne deviennent pas des instructions.",
    ),
    "backend/app/tools/patch_tools.py": (
        "Fixers Fissix, remplacements exacts, validation syntaxique et protection des tests.",
        "Si old apparaît zéro ou deux fois, le patch est refusé : il ne faut pas modifier un endroit ambigu.",
    ),
    "backend/app/tools/git_tools.py": (
        "Initialisation, checkpoints, diff et restauration du workspace.",
        "Le checkpoint Git sauvegarde les fichiers. Il est distinct du checkpoint LangGraph qui sauvegarde le parcours.",
    ),
    "backend/app/tools/repository_tools.py": (
        "Extraction ZIP, import public et copies dédiées avec limites.",
        "L’extraction vérifie le contenu et les chemins ; importer n’autorise pas l’exécution locale.",
    ),
    "backend/app/tools/sandbox_tools.py": (
        "Implémentation Docker conservée et comparaison déterministe des tests.",
        "compare_baseline compare verdicts, identifiants, nombre de tests et ignorés ; compiler ne suffit pas.",
    ),
    "backend/app/tools/code_analysis_tools.py": (
        "Analyses statiques complémentaires et mesures de code.",
        "Une alerte statique est une observation, pas la preuve qu’un calcul métier est correct.",
    ),
    "backend/app/testing/runners.py": (
        "Interface et choix des runners local, static, docker et remote.",
        "LocalPythonRunner vérifie puis exécute la copie auditée ; RemoteRunner retourne BLOCKED car il n’est pas opérationnel.",
    ),
    "backend/app/testing/trust.py": (
        "Provenance, manifeste, empreintes, inventaire exact et variantes sources approuvées.",
        "Un correctif plausible mais absent de l’audit reste bloqué. Le LLM ne peut pas modifier sa propre liste d’autorisation.",
    ),
    "backend/app/testing/interpreters.py": (
        "Détection des Python et construction d’un environnement enfant minimal.",
        "Python 2.7.18 est distinct de Python 3. Les tests enfants ne reçoivent pas GROQ_API_KEY.",
    ),
    "backend/app/testing/local_harness.py": (
        "Lanceur unittest compatible Python 2/3 avec résultats structurés.",
        "Les mêmes identifiants doivent passer avant et après. Le marqueur JSON vient d’une exécution, pas du LLM.",
    ),
    "frontend/src/main.tsx": (
        "Monte React, le routeur et le cache de requêtes.",
        "Le navigateur ne lance pas Python ; il appelle l’API.",
    ),
    "frontend/src/App.tsx": (
        "Pages réelles : tableau de bord, import, détails, plan, diff, tests et laboratoire.",
        "NewMigration importe une fixture ; MigrationDetail lit l’état persistant. Les listes demandent summary=true pour limiter les données.",
    ),
    "frontend/src/types.ts": (
        "Types TypeScript des données de l’interface.",
        "TestEvidence décrit ce que le backend renvoie ; le type ne remplace pas un résultat réel.",
    ),
    "frontend/src/style.css": (
        "Présentation et règles responsive.",
        "Une modification de couleur ne modifie ni la baseline ni un verdict.",
    ),
    "frontend/src/services/api.ts": (
        "Point d’accès HTTP, erreurs, jeton local et téléchargement.",
        "Le jeton API de la plateforme n’est pas la clé Groq.",
    ),
    "frontend/src/components/AgentGraph.tsx": (
        "Affichage des quatre rôles à partir des événements réels.",
        "Une animation ou un graphe ne suffit pas à prouver la réussite : regarder les tests.",
    ),
    "frontend/src/components/CodeDiff.tsx": (
        "Affichage Monaco des versions avant et après.",
        "Choisir la tentative : une ancienne modification peut avoir été restaurée.",
    ),
    "frontend/src/components/RunnerInfo.tsx": (
        "Affiche le runner, les interpréteurs et les limites de confiance.",
        "Disponible signifie que les outils existent, pas que tout dépôt est autorisé.",
    ),
}


def main():
    sections = [
        section(
            "Lire le projet dans le bon ordre",
            paragraph(
                "Ce guide suit le code réel du dépôt, sans recommencer son architecture. Commencer par l’interface et suivre un clic jusqu’au service, au worker, au graphe, aux agents et au runner. Les extraits sont des débuts de fonctions existantes : ils expliquent un mécanisme et ne sont pas tous exécutables seuls."
            ),
            code(
                "Interface → api.ts → routes.py → MigrationService\n→ Store / Job → worker.py → migration_graph.py\n→ agents et outils → TestRunner → événements → interface"
            ),
            paragraph(
                "Démarrage unique : powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\\Start-LegacyPilot.ps1. Arrêt avec le même script et -Stop. Ne pas lancer le worker de file pendant une campagne CLI séquentielle."
            ),
        ),
        section(
            "Exemple métier à maîtriser",
            code(
                "Python 2 :  5 / 2 == 2 ; -5 / 2 == -3\nPython 3 :  5 / 2 == 2.5 ; -5 / 2 == -2.5\nContrat de la fixture : utiliser //, après revue du besoin."
            ),
            paragraph(
                "Ne pas remplacer toutes les divisions par // : un autre projet peut attendre des décimales. int(-2.5) vaut -2, donc ne conserve pas l’arrondi du test négatif."
            ),
            paragraph(
                "Les paquets de preuve dans deliverables/defense permettent de suivre code initial, baseline, plan, premier patch, régressions, feedback, correction, tests et diff."
            ),
        ),
    ]
    md = "# Guide du code réel — fichier par fichier\n\n11 décembre 2026\n\n"
    files = sorted((ROOT / "backend/app").rglob("*.py")) + sorted(
        p for p in (ROOT / "frontend/src").rglob("*") if p.is_file()
    )
    for path in files:
        relative = path.relative_to(ROOT).as_posix()
        source = path.read_text(encoding="utf-8")
        purpose, example = PURPOSES.get(
            relative,
            (
                "Module de paquet ou ressource du frontend.",
                "Vérifier les imports et usages avant de le modifier.",
            ),
        )
        if path.name == "__init__.py":
            purpose, example = (
                "Déclare un paquet Python.",
                "Un fichier vide n’est pas un agent ni un runner supplémentaire.",
            )
        blocks = [paragraph(purpose), paragraph("Exemple simple : " + example)]
        if path.suffix == ".py" and source.strip():
            tree = ast.parse(source)
            definitions = [
                n for n in tree.body if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
            ]
            blocks.append(
                paragraph(
                    "Définitions présentes : "
                    + (", ".join(n.name for n in definitions) or "initialisation du module")
                )
            )
            if definitions:
                node = definitions[0]
                snippet = "\n".join(
                    source.splitlines()[node.lineno - 1 : min(node.end_lineno, node.lineno + 7)]
                )
                blocks.append(code(snippet))
        elif path.suffix in {".tsx", ".ts"}:
            lines = source.splitlines()
            blocks.append(code("\n".join(lines[:7])))
        sections.append(section(relative, *blocks))
        md += f"## [{relative}](../{relative})\n\n{purpose}\n\nExemple : {example}\n\n"
        for b in blocks[2:]:
            md += ("```python\n" + b["text"] + "\n```\n\n") if b["kind"] == "code" else b["text"] + "\n\n"
    scripts = [
        ("Start-LegacyPilot.ps1", "Démarrage et arrêt des trois services, journaux et contrôle des ports."),
        (
            "scripts/run_trusted_migration.py",
            "Une exécution réelle d’une fixture, avec approbation développeur explicite.",
        ),
        (
            "scripts/run_reliability_study.py",
            "Création initiale du protocole répété ; ne pas le relancer pour écraser un lot existant.",
        ),
        (
            "scripts/resume_reliability_study.py",
            "Reprend uniquement la liste non exécutée, vérifie le moteur et enregistre le quota.",
        ),
        ("scripts/campaign_state.py", "Écriture atomique et sonde de quota distincte des expériences."),
        ("scripts/summarize_reliability.py", "Calcule les taux avec dénominateurs explicites."),
        (
            "scripts/analyze_root_causes.py",
            "Analyse les 25 journaux initiaux sans inventer les détails HTTP manquants.",
        ),
        ("scripts/build_defense_evidence.py", "Assemble et empreinte les preuves existantes."),
        (
            "frontend/tests/record-defense.cjs",
            "Enregistre réellement la navigation dans l’application sur une exécution terminée.",
        ),
        (
            "scripts/build_final_academic_report.py",
            "Produit le rapport final distinct depuis les données brutes.",
        ),
        ("scripts/build_learning_report.py", "Produit le rapport pédagogique et la fiche de maîtrise."),
        (
            "scripts/validate_final_documents.py",
            "Vérifie PDF, Word, notebooks et absence de clé dans les documents.",
        ),
    ]
    sections.append(
        section(
            "Scripts de validation et de livraison",
            table(["Fichier", "Rôle réel"], [[a, b] for a, b in scripts]),
            paragraph(
                "Les anciens scripts et résultats restent conservés. Les tests backend/tests et frontend/tests contrôlent le produit ; ils ne remplacent pas les essais réels de migration. Les scripts de rapports ne doivent jamais réécrire les journaux pour améliorer un score."
            ),
        )
    )
    md += "## Scripts importants\n\n" + "".join(f"- [{a}](../{a}) : {b}\n" for a, b in scripts)
    sections.append(
        section(
            "Questions pour vérifier sa compréhension",
            paragraph(
                "Pouvoir suivre une migration en nommant un fichier à chaque étape. Expliquer pourquoi un plan ne prouve pas la non-régression, pourquoi le local refuse un ZIP inconnu, pourquoi un quota n’est pas une régression et pourquoi une vidéo enregistrée doit être annoncée comme telle."
            ),
            paragraph(
                "Connaître la différence entre Git (fichiers), checkpoints LangGraph (parcours) et mémoire SQL (observations). Connaître les taux global, de blocage et conditionnel. Savoir montrer une preuve précise, au lieu de réciter une liste de technologies."
            ),
        )
    )
    setup_fonts()
    out = ROOT / "deliverables"
    (out / "GUIDE_CODE_FICHIER_PAR_FICHIER.md").write_text(md, encoding="utf-8")
    pages = build_pdf(
        "guide_code_fichier_par_fichier.pdf",
        "Comprendre le code réel de LegacyPilot AI",
        "Parcours pédagogique, responsabilités et extraits des fichiers existants",
        sections,
    )
    build_docx(
        "guide_code_fichier_par_fichier.docx",
        "Comprendre le code réel de LegacyPilot AI",
        "Parcours pédagogique, responsabilités et extraits des fichiers existants",
        sections,
    )
    (ROOT / "reports/code-guide-index.json").write_text(
        json.dumps(
            {
                "files": len(files),
                "paths": [p.relative_to(ROOT).as_posix() for p in files],
                "pdf_pages": pages,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print("Guide:", len(files), "real source files;", pages, "PDF pages")


if __name__ == "__main__":
    main()
