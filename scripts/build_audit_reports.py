"""Generate the audit and acceptance reports from actual local validation records."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    verify = json.loads((ROOT / "reports/verification-summary.json").read_text())
    study = json.loads((ROOT / "experiments/reliability-v2/summary.json").read_text())
    live = json.loads((ROOT / "reports/product-live-validation.json").read_text())
    cases = [
        (
            "HIGH",
            "Mise en file non atomique",
            "Le contrôle de statut, l’insertion du job et le statut queued utilisaient des transactions séparées : double soumission ou écrasement d’un état worker.",
            "repositories/store.py ; services/migration_service.py",
            "CAS du statut et insertion dans une seule transaction ; suppression du second changement de statut.",
            "test_atomic_enqueue_prevents_concurrent_double_start : un seul job après deux soumissions synchronisées.",
        ),
        (
            "HIGH",
            "Demandes de contrôle écrasables",
            "Le worker pouvait remplacer pause_requested/cancel_requested par running ; une fin de nœud pouvait laisser une annulation tardive sans conclusion.",
            "repositories/store.py ; workers/worker.py",
            "Conserver les demandes de contrôle au démarrage ; conclure cancelled après le retour du graphe si nécessaire.",
            "Tests existants de pause, reprise et annulation ; suite backend intégrale.",
        ),
        (
            "HIGH",
            "ZIP sans chemin de revue",
            "Le preflight arrêtait tout ZIP avant un inventaire exploitable, et aucune autorité ne pouvait approuver une version externe précise.",
            "testing/developer_review.py ; testing/trust.py ; testing/runners.py ; scripts/review_local_project.py",
            "Inventaire statique ; revue interactive distincte du plan ; registre HMAC hors workspace ; variantes exactes revues ; refus des motifs nécessitant isolation.",
            "Tests de signature, refus d’opérations dangereuses et cycle réel Python 2/3 à 30 modules ; la revue réelle du projet indépendant reste non validée.",
        ),
        (
            "HIGH",
            "Variante non revue détruite par rollback",
            "Le rollback immédiat empêchait une revue de la variante refusée.",
            "workflows/migration_graph.py ; workers/worker.py ; services/migration_service.py",
            "Attente awaiting_code_review pour les projets revus, sans exécuter la variante ; reprise au vérificateur seulement après nouvelle autorisation.",
            "test_real_thirty_module_execution_review_resume_and_export : tentative de reprise refusée avant la revue, puis reprise sans retransformation.",
        ),
        (
            "HIGH",
            "Credentials importables ou exportables",
            "Les limites de chemins ne refusaient pas .env, clés privées et signatures de clés Groq ; l’export vérifiait insuffisamment les liens.",
            "core/security.py ; tools/repository_tools.py ; tools/tree_sitter_tools.py ; services/migration_service.py",
            "Refus de noms sensibles et motifs de credentials à l’import, à la lecture d’agent et à l’export ; rejet des jonctions et liens.",
            "test_private_imports_are_refused_without_echo ; tests Zip Slip, limites, doublons et liens existants. Le détecteur n’est pas un détecteur universel de secrets.",
        ),
        (
            "HIGH",
            "Package vide impossible à transformer",
            "Fissix ajoutait une ligne à __init__.py vide, puis SourceEdit rejetait le contexte old vide.",
            "tools/patch_tools.py",
            "Préserver les sources vides ou composées uniquement d’espaces.",
            "Migration réelle du test à 30 modules/classes avec __init__.py vide : baseline 30 tests, attente revue, cible et global 30 tests réussis.",
        ),
        (
            "HIGH",
            "Écriture partielle en cas d’encodage invalide",
            "Les fichiers étaient encodés pendant leur écriture : l’erreur du second pouvait laisser le premier modifié.",
            "tools/patch_tools.py ; agents/code_transformer.py",
            "Parser et encoder tous les fichiers avant la première écriture ; regrouper la réapplication mécanique multifichier.",
            "test_multifile_encoding_error_does_not_write_first_file ; tests des patches et rollback. Une panne disque n’est pas une transaction distribuée.",
        ),
        (
            "MEDIUM",
            "Cache de source obsolète",
            "Le cache utilisait seulement le nom et les arguments, sans empreinte du contenu.",
            "agents/base_agent.py",
            "Inclure le SHA du fichier et invalider les lectures après application de patch ; ne jamais cacher les tests.",
            "test_source_cache_invalidates_after_change et tests existants de cache sans cache de tests.",
        ),
        (
            "MEDIUM",
            "Contexte incomplet ou excessif",
            "L’analyste perdait l’index des fichiers pour les projets dépassant six fichiers ; le planificateur ne recevait pas de structure bornée des dépendances.",
            "agents/prompt_context.py ; agents/legacy_analyst.py ; agents/migration_planner.py ; tools/tree_sitter_tools.py",
            "Index et aperçu structuré explicitement borné, conservation intégrale des faits en base, lecture progressive et résolution des imports locaux/relatifs.",
            "Analyse de tous les modules du test moyen ; tests Tree-sitter et ablation. Une migration Groq d’un projet moyen indépendant reste à réaliser.",
        ),
        (
            "MEDIUM",
            "Ordre des tâches fragile",
            "Un DAG valide présenté dans le désordre était rejeté ; des conversions syntaxiques séparées pouvaient casser l’import de la suite entière.",
            "agents/migration_planner.py ; schemas/domain.py",
            "Tri topologique, rejet des cycles/IDs dupliqués/fichiers invalides et contrainte de regroupement atomique des syntaxes Python 2.",
            "test_planner_sorts_valid_dependencies et tests de plans invalides ; critères de regroupement dans le prompt.",
        ),
        (
            "MEDIUM",
            "Journal UI limité à 200 événements",
            "Le navigateur ne chargeait que la première page ; les dernières erreurs et corrections pouvaient disparaître.",
            "frontend/src/services/api.ts ; frontend/src/App.tsx",
            "Pagination par curseur des événements, pagination des listes et activité visuelle limitée aux statuts réellement actifs.",
            "Sept parcours Chromium réels, dont six onglets, source, Monaco, téléchargements et preuves de correction.",
        ),
        (
            "MEDIUM",
            "Research Lab sans résultats historiques",
            "La page listait les expériences UI sans la matrice réellement enregistrée ni les essais non exécutés.",
            "api/routes.py ; frontend/src/components/RecordedCampaigns.tsx",
            "Endpoint de lecture des deux jeux historiques ; effectifs, taux et essais non lancés séparés.",
            "Parcours Chromium Research Lab et vérification des fichiers summary.json/CSV.",
        ),
        (
            "MEDIUM",
            "Mémoire arrêtée aux 30 premières entrées",
            "La requête limitait les entrées avant de prendre les observations récentes.",
            "repositories/store.py",
            "Lire les 30 dernières, puis restaurer leur ordre chronologique pour le contexte.",
            "Suite backend et vérification de requête ; aucune promesse d’apprentissage des poids du LLM.",
        ),
        (
            "MEDIUM",
            "Compteurs estimés présentés comme réels",
            "L’absence de usage fournisseur entraînait l’ajout d’une estimation au compteur token_usage.",
            "agents/base_agent.py ; workflows/state.py ; workflows/context.py ; llm/reliable_chat.py",
            "Séparer les tokens déclarés du budget conservateur ; gérer les métriques absentes/mal typées et vérifier les gardes avant chaque retry.",
            "Suite providers/budgets ; migration Groq actuelle avec tokens déclarés ; compteurs inconnus explicités.",
        ),
        (
            "MEDIUM",
            "Secrets et origines HTTP locales",
            "CORS seul ne rejetait pas toutes les mutations venant d’un navigateur tiers ; Host arbitraire restait accepté.",
            "main.py",
            "Refus des origines POST étrangères, liste d’hôtes locaux et message JSON générique pour erreurs inattendues.",
            "Tests API ; navigation Chromium locale. La plateforme reste mono-opérateur, non validée comme service public.",
        ),
        (
            "MEDIUM",
            "Installation non reproductible ailleurs",
            "Le script initial ne vérifiait pas clairement les prérequis ; pypdfium2 manquait et les dépendances transitives variaient.",
            "Install-LegacyPilot.ps1 ; backend/requirements-dev.txt ; backend/requirements-lock.txt ; docs/INSTALLATION_FINALE.md",
            "Installateur relatif à son dossier, prérequis explicites, lock observé, aucun logiciel système installé silencieusement.",
            "Installation réelle dans un nouveau dossier sans venv/node_modules/.env copiés ; build et persistance après arrêt/redémarrage. Un second PC physique n’est pas testé.",
        ),
        (
            "MEDIUM",
            "Mélange possible des moteurs expérimentaux",
            "Les corrections du produit invalident les empreintes de la campagne figée ; supprimer le contrôle aurait biaisé la reprise.",
            "scripts/resume_frozen_campaign.py ; scripts/resume_reliability_study.py",
            "Extraire et vérifier le moteur original ; reprendre uniquement les entrées absentes dans les mêmes fichiers, avec son manifeste.",
            f"Reprise réelle : {study['observations']} observations / 75 ; {study['unexecuted']} non exécutées après nouveau TPD. Résultats du produit séparés.",
        ),
        (
            "LOW",
            "Sources non couvertes et messages ambigus",
            "Une suite partielle pouvait passer sans que tout le code Python du projet soit syntaxiquement validé ; la récupération d’un heartbeat ne donnait pas d’explication.",
            "workflows/migration_graph.py ; workers/worker.py ; api/routes.py",
            "Contrôle syntaxique global avant conclusion PASSED ; motif d’interruption enregistré ; prise en charge des valeurs de rapport absentes.",
            "Suite backend, tests de reprises et exports réels ; seules les garanties couvertes sont annoncées.",
        ),
    ]
    cases.extend(
        [
            (
                "HIGH",
                "Noms ZIP invalides et conflits de chemins",
                "Des composants point, caractères Windows interdits ou un fichier parent d’un autre fichier pouvaient produire une erreur serveur au lieu d’un refus exploitable.",
                "core/security.py ; services/migration_service.py",
                "Valider les composants et caractères avant extraction, conserver le nettoyage du dossier temporaire et retourner une erreur contrôlée de fichiers/stockage.",
                "Cinq cas de noms invalides et un conflit parent/enfant refusés avec HTTP 400 ; suite backend complète.",
            ),
            (
                "MEDIUM",
                "Chemins personnels dans les traces enregistrées",
                "Les traces réelles pouvaient afficher le profil Windows dans une capture ou une vidéo destinée au jury.",
                "frontend/src/services/display.ts ; frontend/src/App.tsx ; scripts/build_final_delivery.py",
                "Masquer les préfixes personnels à l’affichage sans modifier les verdicts stockés ; nouvelles captures réelles ; copies de diffusion avec chemins expurgés et empreintes recalculées.",
                "Tests frontend de traces simples et JSON ; nouvelle vidéo réellement enregistrée, lecture hors ligne et contrôle du contenu final. Les originaux locaux restent conservés.",
            ),
            (
                "LOW",
                "Découverte incomplète des tests TypeScript",
                "Le glob Vitest ne sélectionnait que les fichiers test.tsx, omettant les nouveaux tests test.ts.",
                "frontend/vite.config.ts",
                "Inclure explicitement les deux extensions et produire le JSON par invocation directe du CLI Node.",
                "Suite Vitest complète incluant pagination et confidentialité, avec rapport JSON actuel.",
            ),
            (
                "MEDIUM",
                "Démarrage partiel et génération de diagramme",
                "Le lancement ne vérifiait pas qu’une session existante répondait ; une erreur intermédiaire pouvait laisser un service. Le diagramme de soutenance dépendait d’un ID de migration présent en base.",
                "Start-LegacyPilot.ps1 ; scripts/build_final_presentation.py",
                "Contrôle des deux services HTTP et du worker, nettoyage des processus créés en cas d’échec ; compilation du graphe sans invocation ni base historique.",
                "Démarrage, second lancement sans duplication, arrêt et persistance réels ; génération du Mermaid et de la présentation sans appel LLM.",
            ),
        ]
    )
    audit = "# FINAL AUDIT — 11 décembre 2026\n\nCheckpoint avant modifications : tag `checkpoint-before-final-audit-20261211`, commit `302ff08`. Correctifs principaux : checkpoint local `88527d3`. L’architecture existante est conservée. L’audit couvre les modules backend/agents/outils/graphe, l’interface, les configurations, scripts, tests et preuves scientifiques ; le guide du code sert d’index fichier par fichier. Aucun problème CRITICAL exploitable n’a été établi dans ce périmètre ; cela ne prouve pas l’absence de vulnérabilités. Les problèmes HIGH sont traités en priorité.\n\n"
    for number, (severity, title, cause, files, fix, validation) in enumerate(cases, 1):
        audit += f"## AUD-{number:02d} — {severity} — {title}\n\nDescription et cause racine : {cause}\n\nFichiers concernés : {files}.\n\nSolution proposée et correction appliquée : {fix}\n\nValidation : {validation}\n\n"
    audit += "## Risques résiduels\n\nLe mode local dépend d’un audit humain réel et de l’intégrité de l’application/du compte Windows. Il n’isole ni OS, disque, réseau, CPU ni mémoire. Le contrôle statique et les signatures ne prouvent pas la sécurité de tout code. Les interruptions brutales entre Git, SQLite et LangGraph ne sont pas une transaction distribuée. La pause/annulation est coopérative aux frontières des nœuds. Les suites passent pour les cas couverts, pas pour toutes les entrées possibles. RemoteRunner, Docker et PostgreSQL restent non validés ici. Le projet indépendant est absent ; aucune variante dédiée n’a été préparée.\n"
    (ROOT / "FINAL_AUDIT.md").write_text(audit, encoding="utf-8")
    features = [
        (
            "Quatre agents, Groq et boucle de correction semantics",
            "IMPLEMENTED_AND_TESTED",
            f"Groq réel {live['migration_id']} : baseline 3, deux régressions, correction et global PASSED ; {live['tokens']} tokens déclarés.",
        ),
        (
            "LangGraph, approbation, limites, reprise, rollback",
            "IMPLEMENTED_AND_TESTED",
            "Tests réels/doublures identifiés dans la suite ; interruption et limites testées. Atomicité distribuée non garantie.",
        ),
        (
            "Runner local et provenance des fixtures",
            "IMPLEMENTED_AND_TESTED",
            "Interpréteurs réels Python 2.7.18/3.14 ; empreintes et variantes contrôlées, code inconnu refusé.",
        ),
        (
            "Revue humaine d’un nouveau ZIP",
            "PARTIAL",
            "CLI interactive, registre signé et parcours d’attente testés sur sources développeur ; aucune vraie revue humaine du projet indépendant absent.",
        ),
        (
            "Projet moyen : mécanique et tests",
            "IMPLEMENTED_AND_TESTED",
            "Test développeur à 30 modules/classes et 30 tests, vraie baseline/cible, Fissix, attente/reprise/export ; aucun LLM dans ce test.",
        ),
        (
            "Projet moyen indépendant avec quatre agents Groq",
            "BLOCKED",
            "legacy_inventory_python2.zip absent ; aucune réussite garantie ni correction précalculée.",
        ),
        (
            "Imports ZIP, Tree-sitter, sécurité et lecture de code",
            "IMPLEMENTED_AND_TESTED",
            "Imports réels et refus malveillants automatisés ; inventaire et code consultables sans exécution inconnue.",
        ),
        (
            "Import GitHub public",
            "IMPLEMENTED_NOT_TESTED",
            "Voir reports/github-import-validation.json lorsqu’il est disponible ; aucune exécution externe n’est autorisée automatiquement.",
        ),
        (
            "Dashboard, six onglets et Research Lab",
            "IMPLEMENTED_AND_TESTED",
            "Parcours Chromium réels avec données enregistrées, dénominateurs et essais non exécutés.",
        ),
        (
            "Exports ZIP, JSON, PDF et dépôt original",
            "IMPLEMENTED_AND_TESTED",
            "Téléchargements navigateur et vérification du contenu ZIP ; originaux préservés.",
        ),
        (
            "SQLite, jobs et redémarrage",
            "IMPLEMENTED_AND_TESTED",
            "Concurrence contrôlée sur SQLite ; arrêt/redémarrage réel avec conservation d’un projet importé.",
        ),
        (
            "Installateur et démarrage dans un nouveau dossier",
            "IMPLEMENTED_AND_TESTED",
            "Dépendances indépendantes, build et trois services testés ; mêmes prérequis système et même PC.",
        ),
        (
            "Installation sur un autre PC physique",
            "IMPLEMENTED_NOT_TESTED",
            "Procédure portable fournie ; Python 3.14, Node, Git, interpréteur Python 2 et clé Groq à fournir par le professeur.",
        ),
        (
            "Campagne répétée de 75 observations",
            "PARTIAL",
            f"{study['observations']} réalisées, {study['unexecuted']} absentes, quota TPD ; moteur historique conservé ; aucun résultat fabriqué.",
        ),
        (
            "Ollama réel",
            "BLOCKED",
            "Service localhost indisponible et aucun modèle installé ; alternative implémentée, intégration réelle non validée.",
        ),
        (
            "RemoteRunner / dépôts externes en isolation",
            "BLOCKED",
            "Infrastructure distante non connectée et non testée ; aucune publication ni transmission de secret.",
        ),
        (
            "Docker optionnel / PostgreSQL",
            "IMPLEMENTED_NOT_TESTED",
            "Conservés, sans priorité ni validation sur cette machine.",
        ),
        (
            "Java, JavaScript, PHP, C#",
            "NOT_IMPLEMENTED",
            "Périmètre livré : Python 2.7 vers Python 3, ZIP et GitHub public ; bibliothèque standard et unittest.",
        ),
    ]
    github_path = ROOT / "reports/github-import-validation.json"
    if github_path.exists():
        github = json.loads(github_path.read_text())
        if github.get("imported"):
            features[7] = (
                features[7][0],
                "IMPLEMENTED_AND_TESTED",
                "Import réseau réel du commit historique Bottle, inventaire sans exécution ; aucun processus de test externe lancé.",
            )
    report = "# FINAL ACCEPTANCE REPORT — 11 décembre 2026\n\nCe rapport distingue produit, migrations Groq réelles, doublures de tests et étude historique. Un blocage ne vaut jamais succès.\n\n| Fonctionnalité | Statut | Preuve et portée |\n|---|---|---|\n"
    report += "".join(f"| {name} | {status} | {proof} |\n" for name, status, proof in features)
    report += f"\n## Validations exécutées\n\nBackend : {verify['backend']['passed']} réussis, {verify['backend']['failed']} échecs ; couverture mesurée {verify['backend']['coverage_percent']:.2f} % hors worker et processus fils. Frontend : {verify['frontend']['passed']} tests réussis. Chromium : {verify['browser']['passed']} parcours réussis. Build et Ruff réussis. Les tests du produit utilisent des doublures quand indiqué ; la migration live Groq est documentée séparément. Les avertissements LangSmith et de taille du module Monaco restent présents.\n\nSources : reports/backend-tests.xml, coverage.json, vitest-results.json, playwright-results.json, clean-install-validation.json, product-live-validation.json et FINAL_AUDIT.md.\n"
    acceptance = [
        ("Démarrage complet", "reports/launcher-validation.json ; clean-install-validation.json"),
        ("Import fixture", "tests API/runners ; import réel dans installation propre"),
        ("Import ZIP valide", "parcours Chromium workspace et final-audit"),
        (
            "Refus ZIP dangereux",
            "tests security et final_audit : liens, traversal, taille, doublons, caractères et conflits",
        ),
        (
            "Analyse multifichier",
            "30 modules du test développeur ; 34 fichiers Bottle analysés sans exécution",
        ),
        ("Plan valide", "tests du planificateur et plan Groq réel conservé"),
        (
            "Approbation et reprise",
            "tests LangGraph ; approbation de plan réelle semantics ; revue de variante contrôlée dans test moyen",
        ),
        ("Migration réussie", "reports/product-live-validation.json : vrai Groq"),
        ("Régression réelle", "deux divisions échouées dans semantics et test runner réel"),
        ("Correction Groq", "code et événements de semantics_product_audited"),
        ("Vérification finale", "mêmes trois IDs de tests, PASSED global réel"),
        (
            "Échec et rollback",
            "tests workflow/tools avec fournisseur et runner contrôlés ; Git réellement restauré",
        ),
        ("Quota atteint", "journaux réels TPD de la campagne, état de reprise conservé"),
        ("LLM invalide", "tests providers/reliability avec réponses HTTP/JSON contrôlées"),
        ("Reprise interruption", "tests workflow ; restauration des compteurs et des tests observés"),
        (
            "Annulation",
            "tests API/workflow, contrôle coopératif ; pas de promesse de coupure immédiate d’un appel en cours",
        ),
        ("Variante non auditée", "tests runner et attente du vrai snapshot à 30 modules"),
        ("Téléchargement", "trois téléchargements Chromium et contenu ZIP vérifié"),
        ("Original préservé", "comparaison du projet développeur original avant/après et workspace séparé"),
        (
            "Redémarrage sans perte",
            "arrêt/redémarrage réels du dossier propre et lecture de la migration live après redémarrage",
        ),
    ]
    report += (
        "\n## Les vingt scénarios d’acceptation\n\n| N° | Scénario | Preuve et méthode |\n|---:|---|---|\n"
        + "".join(f"| {i} | {name} | {proof} |\n" for i, (name, proof) in enumerate(acceptance, 1))
    )
    report += "\n## Installation, démarrage et reprise\n\nDepuis le dossier extrait des sources :\n\n```powershell\npowershell.exe -NoProfile -ExecutionPolicy Bypass -File .\\Install-LegacyPilot.ps1\n# Renseigner la clé et le modèle Groq dans le .env privé.\npowershell.exe -NoProfile -ExecutionPolicy Bypass -File .\\Start-LegacyPilot.ps1\n# Interface : http://127.0.0.1:5173\n# Arrêt :\npowershell.exe -NoProfile -ExecutionPolicy Bypass -File .\\Start-LegacyPilot.ps1 -Stop\n# Campagne historique seulement, après arrêt des services :\n.\\.venv\\Scripts\\python.exe scripts/resume_frozen_campaign.py --approve-reviewed-plans\n```\n"
    report += "\n## Actions manuelles et limites ouvertes\n\nFournir les prérequis système et sa propre clé Groq. Effectuer la vraie revue du projet indépendant dès qu’il est disponible, puis des variantes exactes avant toute exécution. Reprendre les essais absents quand le fournisseur le permet, sans modifier le moteur figé. Valider une infrastructure distante avant tout dépôt nécessitant isolation. Lire docs/DEVELOPER_REVIEW.md et docs/INSTALLATION_FINALE.md. La sécurité locale n’est pas une sandbox et les tests ne prouvent pas une équivalence complète. Aucun fichier ni dépôt n’a été publié ou envoyé au professeur.\n"
    report += "\n## Chemins absolus des livrables\n\n"
    for relative in [
        "FINAL_DELIVERY",
        "FINAL_DELIVERY/LegacyPilot-AI-source.zip",
        "deliverables/rapport_academique_final.pdf",
        "deliverables/rapport_academique_final.docx",
        "deliverables/presentation_soutenance_finale.pptx",
        "deliverables/presentation_soutenance_finale.pdf",
        "deliverables/rapport_pedagogique.pdf",
        "deliverables/guide_code_fichier_par_fichier.pdf",
        "deliverables/defense/demonstration-hors-ligne.html",
        "docs/INSTALLATION_FINALE.md",
        "FINAL_AUDIT.md",
    ]:
        report += "- `" + str(ROOT / relative) + "`\n"
    (ROOT / "FINAL_ACCEPTANCE_REPORT.md").write_text(report, encoding="utf-8")
    (ROOT / "reports/final-audit-summary.json").write_text(
        json.dumps(
            {
                "date": "2026-12-11",
                "issues": len(cases),
                "statuses": features,
                "live_product_migration": live["migration_id"],
                "historical_study_observations": study["observations"],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(
        "Audit and acceptance generated:",
        len(cases),
        "issues;",
        study["observations"],
        "historical observations",
    )


if __name__ == "__main__":
    main()
