"""Shared factual text for academic and teaching documents, from local run artifacts."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PILOT_ID = "b4d512be-15c9-4478-8578-f8c880063201"


def evidence_text():
    pilot = json.loads((ROOT / "experiments/local-runs" / (PILOT_ID + ".json")).read_text(encoding="utf-8"))
    assert pilot["final"]["verdict"] == "PASSED"
    assert pilot["baseline"]["tests_run"] == 3 and pilot["baseline"]["python_version"] == "2.7.18"
    assert [test["verdict"] for test in pilot["tests"]] == ["FAILED", "PASSED"]
    assert pilot["tests"][0]["failures"] == 2
    summary = json.loads((ROOT / "experiments/local_summary.json").read_text(encoding="utf-8"))
    token_label = f"{pilot['tokens']:,}".replace(",", " ")
    trace = (
        "Le 10 décembre 2026, une migration réelle de semantics a réussi sans Docker : "
        "analyse Tree-sitter, baseline de 3 tests réussis sous Python 2.7.18, plan Groq approuvé, "
        "conversion Fissix, 2 échecs de division sous Python 3.14.0, feedback du vérificateur, "
        "correction LLM avec // et str, puis 3 tests réussis et validation globale PASSED. "
        f"Les quatre agents ont réellement appelé Groq qwen/qwen3.8-27b. Le pilote {PILOT_ID} "
        f"a consommé {token_label} tokens déclarés, avec deux tentatives, reprises Groq comprises. "
        "Ses événements conservent aussi les réponses 429 et un incident de connexion. "
        "Ces preuves se trouvent dans experiments/local-runs/. Le pilote est distinct de la matrice comparative."
    )
    security = (
        "Le runner local est réservé aux fixtures de développeur auditées et aux projets dont les versions exactes ont été réellement revues et approuvées par un développeur. "
        "Il vérifie la provenance, les empreintes, l’inventaire, les tests inchangés et la copie temporaire avant chaque exécution. "
        "Les imports ZIP/GitHub sont inventoriés sans exécution ; les variantes non revues restent BLOCKED ou en attente de revue. L’approbation du plan n’accorde pas la confiance d’exécution. "
        "subprocess utilise une liste d’arguments, shell=False, timeout et environnement minimal sans clé Groq. "
        "Ce mécanisme n’isole ni le système, ni le disque, ni le réseau, ni les ressources ; "
        "subprocess et venv ne sont pas une isolation équivalente à Docker. "
        "Docker reste optionnel et non testé ici. Le runner distant est préparé, non connecté et non testé ; aucune publication n’a eu lieu."
    )
    study = (
        f"La matrice enregistrée contient {summary['observations']} observations sur 25 prévues, "
        "cinq fixtures et cinq configurations A/B/C/D/E, une répétition, ordre mélangé avec graine 26. "
        "A est le LLM seul ; B les rôles sans réparation ; C les rôles avec feedback ; D C sans Tree-sitter ; E Fissix seul. "
        "Les résultats détaillent succès, régressions couvertes, blocages, tokens réels, tentatives de correction et durées incluant les attentes du fournisseur. "
        "Les variantes auditables peuvent limiter le LLM : un correctif structurellement différent est bloqué même s’il paraît correct. "
        "Les erreurs de format, quotas et limites de sélection d’outils sont conservés. "
        "Ce petit corpus et l’unique répétition ne démontrent pas de supériorité statistique ni de généralisation à des dépôts externes. "
        "La couverture des fixtures et le coût monétaire ne sont pas mesurés."
    )
    study += " Les tokens sont les compteurs disponibles des réponses structurées réussies. La consommation des requêtes échouées sans compteur disponible reste inconnue."
    study += " Les durées utilisent les horodatages réels de création et de mesure finale, attentes et frais de contrôle compris. Le compteur moteur historique sous-estimait le temps avant approbation ; ce défaut a été corrigé après l’étude, et sa valeur d’origine reste disponible séparément."
    return pilot, summary, trace, security, study


def academic_sections(sections, tests, coverage):
    _, summary, trace, security, study = evidence_text()
    comparisons = "\n\n".join(
        f"{row['configuration']} : {row['successes']}/{row['observations']} succès ; "
        f"{row['blocked']} blocages ; {row['regressions_observed']} exécution(s) avec régression observée ; "
        f"{row['correction_attempts']} tentative(s) de correction ; {row['tokens']} tokens ; "
        f"{row['execution_seconds']:.2f} secondes d’exécution cumulée, attentes du fournisseur incluses."
        for row in summary["configurations"]
    )
    replacements = {
        "Résumé et abstract": trace
        + "\n\n"
        + study
        + "\n\nAbstract: LegacyPilot AI preserves the existing four-agent LangGraph workflow while making Docker optional through a TestRunner interface. An actual Python 2.7 baseline, Groq planning and corrective feedback produced a passing Python 3 migration of an audited fixture. Local execution is restricted to developer-approved sources and is not an OS security sandbox. The recorded small-sample comparison retains failures and blocks and does not establish statistical superiority.",
        "État de l’art du code legacy": "Les migrations Python 2 vers Python 3 combinent syntaxe et comportement : division entière, itérateurs, texte et API supprimées. Une réécriture mécanique ne couvre pas tous ces cas. Les tests constituent un oracle partiel. Python 2 n’est plus maintenu ; son usage ici est limité à la caractérisation de fixtures auditées, jamais à un dépôt inconnu sur l’hôte [4].",
        "Implémentation": "L’adaptation conserve les couches API, services, repository, agents, outils, worker et workflows. TestRunner sépare le choix d’exécution du graphe : DockerRunner conserve le code antérieur ; LocalPythonRunner vérifie les fixtures et lance les deux interpréteurs ; StaticAnalysisRunner n’exécute pas le projet ; RemoteRunner est une proposition bloquée. Le frontend affiche runner, versions Python, provenance, résultats avant/après, erreurs et corrections. La mémoire SQLite et les checkpoints LangGraph/Git sont persistants. Groq est réel ; les doublures restent réservées aux tests du produit.",
        "Sécurité": security
        + "\n\nLes ZIP restent limités en taille et inventaire, les chemins dangereux et métadonnées Git sont rejetés, les patches et tests sont protégés. Le mode Docker conserve ses restrictions réseau et ressources, mais n’a pas été vérifié sur cette machine. Le mode local suppose que l’application, le manifeste et les développeurs ne sont pas compromis.",
        "Résultats": f"La suite enregistrée contient {tests} tests backend, aucun échec, et {coverage:.2f} % de couverture du périmètre mesuré. Les tests frontend et navigateur sont consignés dans reports/. Les tests de contrôle du graphe utilisent des doublures identifiées ; les expériences ci-dessous utilisent de vrais interpréteurs et Groq.\n\n"
        + trace
        + "\n\n"
        + study
        + "\n\n"
        + comparisons,
        "Analyse comparative": study
        + "\n\n"
        + comparisons
        + "\n\nUn blocage avant exécution ne prouve pas une régression. Une régression observée exige une baseline réussie et un test cible échoué. Une tentative de correction ne signifie pas réparation réussie. Les échecs de format du modèle et l’autorisation limitée des variantes sont des facteurs confondants ; aucun classement général des architectures n’est défendable sur ce seul protocole.",
        "Limites": security
        + "\n\nCorpus de cinq petits programmes et une répétition par condition, sans annotation indépendante. L’ablation D utilise une détection AST moins complète que l’analyse Tree-sitter ; elle ne sépare pas parfaitement l’effet du parseur et des règles. Pas de couverture des fixtures, coût monétaire, dépendances externes installées, tests de caractérisation générés ou évaluation des trois dépôts legacy externes. PostgreSQL/Compose et l’isolation distante restent non validés.",
        "Perspectives": "Valider une exécution distante éphémère avec conteneur restreint, sans secrets ni données privées, après autorisation de transmission. Élargir le corpus et répéter les expériences avec protocole figé. Améliorer les contrats d’outils, la couverture et l’ablation AST. La prise en charge de dépôts externes n’est pas remplacée par un assouplissement de la politique locale.",
        "Conclusion générale": "Une migration réelle avec baseline, quatre agents, Groq, détection de régressions et correction a réussi sans Docker. Les traces permettent de vérifier chaque étape. La contribution concerne un moteur contrôlable et une preuve sur fixture approuvée ; les résultats comparatifs sont descriptifs et ne démontrent ni équivalence totale, ni supériorité statistique, ni exécution sûre de code arbitraire sur Windows.",
        "Annexes": "Architecture : docs/architecture.md. Installation sans Docker : docs/no_docker.md. Démonstration : docs/demo.md. Résultats : experiments/local_results.csv et local_summary.json, rapports et événements dans local-runs/. Notebook exécuté dans notebooks/. Les captures proviennent de l’application locale ; les résultats fonctionnels sont établis par les traces de tests, pas par les captures seules.",
    }
    return [(title, replacements.get(title, body)) for title, body in sections]


def academic_slides(slides):
    _, summary, _, _, _ = evidence_text()
    updated = list(slides)
    updated[6] = (
        "Architecture conservée et runner extensible",
        "React → FastAPI → File SQL → Worker\nLangGraph → TestRunner configurable\nSQLite, mémoire et checkpoints Git",
        "Le choix du runner n’efface pas les agents ou les boucles existantes.",
        None,
    )
    updated[13] = (
        "Exécution locale : une limite explicite",
        "Fixtures auditées et provenance vérifiée\nZIP/GitHub bloqués en local\nsubprocess et venv ne sont pas une isolation Docker",
        "Expliquer les droits Windows conservés et les variantes AST déjà approuvées.",
        "runner-local.png",
    )
    updated[15] = (
        "Une migration réellement réussie",
        "semantics : 3 tests Python 2.7 réussis\n2 échecs de division après Fissix\nFeedback et correction Groq\n3 tests Python 3 réussis",
        "Ouvrir l’exécution pilote et montrer / → //, y compris le cas négatif.",
        "semantics-tests.png",
    )
    updated[16] = (
        "Comparaison A / B / C / D / E",
        "A : LLM seul · B : sans feedback\nC : feedback · D : sans Tree-sitter\nE : Fissix seul, aucun token LLM",
        "Même politique d’audit, ordre mélangé, une répétition. Les blocages sont conservés.",
        None,
    )
    updated[17] = (
        "Résultats comparatifs enregistrés",
        "\n".join(
            f"{row['configuration']} : {row['successes']}/{row['observations']} succès, {row['blocked']} blocages, {row['tokens']} tokens"
            for row in summary["configurations"]
        ),
        "Les blocages de provenance ne sont pas des régressions. Ces observations ne suffisent pas à un classement statistique.",
        None,
    )
    updated[18] = (
        "Limites et étapes suivantes",
        "Petit corpus et variantes sources limitées\nQuotas et erreurs structurées du modèle\nDistant et PostgreSQL non validés",
        "Aucune exécution ni publication de dépôt externe sans autorisation.",
        None,
    )
    updated[19] = (
        "Une preuve concrète, une portée mesurée",
        "Migration réelle sans Docker démontrée\nContrôles et preuves conservés\nGénéralisation scientifique encore à établir",
        "Présenter un résultat traçable, sans annoncer une équivalence générale.",
        None,
    )
    return updated


def teaching_sections(report, memo, verification):
    _, summary, trace, security, study = evidence_text()

    def p(text):
        return {"kind": "paragraph", "text": text}

    def grid(headers, rows):
        return {"kind": "table", "headers": headers, "rows": rows}

    oral = (
        "LegacyPilot AI aide à migrer Python 2 vers Python 3 en conservant les comportements couverts par les tests. "
        "Quatre agents analysent, planifient, transforment et vérifient. LangGraph organise leurs échanges, la mémoire garde les erreurs et Git permet le rollback. "
        "Une migration réelle de semantics a détecté deux erreurs de division, puis Groq les a corrigées et les trois tests ont repassé. "
        "Sans Docker, nous exécutons uniquement des fixtures auditées. Ce mode local n’est pas une isolation de sécurité, et nos petites expériences ne prouvent pas une supériorité générale."
    )
    replacements = {
        "L’isolation et les règles de sécurité": [
            p(security),
            p(
                "Le développeur approuve le manifeste avant les essais ; le LLM ne peut pas élargir ses propres droits. Le contenu exécuté est une copie vérifiée. Le timeout limite la durée mais pas l’accès au disque ou au réseau. Une variante non auditée est bloquée avant son exécution et proposée à une validation distante séparée."
            ),
        ],
        "Les résultats vérifiés et leur portée": [
            p(trace),
            grid(
                ["Preuve", "Résultat", "Interprétation"],
                [
                    [
                        "Backend",
                        str(verification["backend"]["passed"]) + " tests réussis",
                        "Règles du produit et contrôles d’exécution",
                    ],
                    [
                        "Frontend",
                        str(verification["frontend"]["passed"]) + " tests réussis",
                        "États et interactions d’interface",
                    ],
                    [
                        "Navigateur",
                        str(verification["browser"]["passed"]) + " tests réussis",
                        "Parcours réels dans Chromium",
                    ],
                    ["Baseline pilote", "3 tests Python 2.7.18 réussis", "Référence avant migration"],
                    ["Première tentative", "2 échecs, 3 tests exécutés", "Régression réelle de division"],
                    [
                        "Correction et validation",
                        "3 tests Python 3.14 réussis",
                        "Comportements couverts préservés",
                    ],
                ],
            ),
            p(
                "Les tests avec MockLLMProvider contrôlent les branches du moteur. Ils sont distincts des expériences locales, qui utilisent de vrais interpréteurs et des réponses Groq non préparées. Les trois dépôts legacy externes n’ont pas été exécutés."
            ),
        ],
        "La question scientifique et les expériences à réaliser": [
            p(study),
            grid(
                ["Configuration", "Succès/observations", "Bloqués", "Tokens"],
                [
                    [
                        r["configuration"],
                        f"{r['successes']}/{r['observations']}",
                        str(r["blocked"]),
                        str(r["tokens"]),
                    ]
                    for r in summary["configurations"]
                ],
            ),
            p(
                "Il faut distinguer une régression observée, un blocage de sécurité, une panne de fournisseur et une correction réussie. Les variantes approuvées restreignent les sorties du modèle. Une seule répétition ne permet pas une conclusion statistique. E mesure Fissix seul, sans consommer de tokens."
            ),
        ],
        "Les limites et les prochaines validations": [
            p(security),
            p(
                "Les cinq fixtures sont petites. La politique locale est volontairement restrictive et ne remplace pas un runner isolé pour un projet inconnu. Les dépôts externes, PostgreSQL/Compose, la couverture des fixtures, la génération des tests et l’exécution distante restent à valider. Des résultats descriptifs ne prouvent pas la supériorité du multi-agents."
            ),
        ],
        "Le parcours pratique pour découvrir l’application": [
            p(
                "Conserver .env. Lancer scripts/start-backend.ps1, scripts/start-worker.ps1 et npm run dev dans frontend, dans trois terminaux. Ouvrir http://127.0.0.1:5173/new. Vérifier Python 2.7.18 et Python 3.14. Choisir Fixture approuvée puis semantics. Ne pas importer l’archive ZIP pour obtenir une autorisation locale."
            ),
            p(
                "Lire Analyse et Baseline, examiner le Plan, accepter les risques et approuver. Suivre Agents, Diff, Vérification et Rapport. Pour une preuve déjà enregistrée, ouvrir la migration pilote : "
                + PILOT_ID
                + ". Une relance peut être bloquée par Groq ; le résultat réel doit rester visible."
            ),
            p(
                "Sous Python 2, 5 / 2 vaut 2 et -5 / 2 vaut -3. Sous Python 3, / produit 2.5 et -2.5. // conserve ici l’arrondi vers moins l’infini. int(-2.5) donnerait -2 : il ne respecte donc pas le contrat du test négatif."
            ),
        ],
        "Une présentation orale courte et honnête": [
            p(oral),
            p(trace),
            p(
                "Montrer un test, un diff, une décision et un verdict réel. Expliquer ce qu’un PASSED permet de conclure, puis les limites. Préparer les captures et JSON si le réseau est indisponible, en les présentant comme des exécutions enregistrées."
            ),
        ],
    }
    for section in report:
        if section["title"] in replacements:
            section["blocks"] = replacements[section["title"]]
        if section["title"] == "La question scientifique et les expériences à réaliser":
            section["title"] = "La question scientifique et les expériences réalisées"
            revised = ROOT / "experiments/reliability-v2/summary.json"
            if revised.exists():
                current = json.loads(revised.read_text(encoding="utf-8"))
                section["blocks"].append(
                    p(
                        f"Le tableau ci-dessus conserve les 25 observations initiales. Après amélioration, l’étude distincte comporte {current['observations']} essais réels sur 75 prévus ; {current['unexecuted']} restent non exécutés à cause du quota quotidien Groq TPD. C a réussi les cinq fixtures du premier bloc disponible, mais les trois répétitions LLM n’ont pas été obtenues. Les effectifs, taux et limites actualisés figurent dans le rapport académique final distinct."
                    )
                )
        if section["title"] == "Tree-sitter AST et Fissix ont des rôles différents":
            section["blocks"].append(
                p(
                    "Dans l’étude révisée du 11 décembre, Tree-sitter conserve l’arbre, les symboles et les positions du code. Pour rendre la comparaison C/D plus équitable, les risques publiés viennent des mêmes règles tokenize dans les deux conditions ; chaînes et commentaires sont exclus. D retire l’arbre et l’outil Tree-sitter, sans supprimer ces règles. Fissix conserve sa fonction de réécriture mécanique. Cette distinction évite d’attribuer au seul parseur une différence causée par des règles manquantes."
                )
            )

    # Update introductory examples and revision-sheet statements without removing the teaching material.
    def refresh(value):
        if isinstance(value, list):
            return [refresh(item) for item in value]
        if isinstance(value, dict):
            return {key: refresh(item) for key, item in value.items()}
        if not isinstance(value, str):
            return value
        if "Le runner prévoit Docker sans réseau" in value:
            return "Réponse courte : TestRunner propose local, static, docker et remote. Le local exécute les fixtures auditées et les versions explicitement revues par un développeur, sans isolation OS ; les variantes inconnues restent bloquées."
        if "103 tests ne prouvent" in value:
            return f"Réponse courte : {verification['backend']['passed']} tests du produit ne prouvent pas une supériorité scientifique. La migration pilote est réussie ; les comparaisons réelles gardent les blocages et restent descriptives."
        if value.startswith("Cette édition pédagogique explique"):
            return "Cette édition conserve le projet existant et explique son fonctionnement sans Docker. Une migration réelle avec les quatre agents et Groq a réussi sur une fixture auditée. Les preuves, les échecs comparatifs et les limites de sécurité sont présentés séparément, sans confondre un cas réussi et une garantie générale."
        if value.startswith("La fixture semantics du dépôt contient"):
            return "La fixture semantics a réellement permis d’observer ce scénario : trois tests réussis sous Python 2.7, deux échecs de division après conversion, puis trois tests réussis après correction Groq. Le cas négatif distingue l’arrondi vers moins l’infini de la troncature vers zéro. Les traces détaillées figurent au chapitre des résultats."
        if value.startswith("Dans l’état actuel, le graphe peut produire"):
            return "Avec le runner local, une provenance absente ou une baseline bloquée arrête la migration. L’analyse statique peut produire un plan mais ne valide jamais les tests. Une vraie validation exige baseline et tests concordants."
        if value.startswith("Le runner prévoit Docker sans réseau"):
            return security
        if value.startswith("103 tests ne prouvent"):
            return study
        if value.startswith("« LegacyPilot AI accompagne"):
            return oral
        if value == "La baseline du parcours existant est bloquée sans Docker.":
            return (
                "Pilote semantics : 3 tests avant, 2 échecs détectés, 3 tests après correction, sans Docker."
            )
        if value.startswith("Dix observations statiques ; aucune conclusion"):
            return "25 essais réels A/B/C/D/E sur cinq fixtures, avec succès, échecs et blocages conservés. Une seule répétition : aucune supériorité statistique démontrée."
        return value.replace(
            "Politique de test Docker et comparaison à la baseline.",
            "TestRunner configurable et comparaison à une baseline réelle.",
        )

    report, memo = refresh(report), refresh(memo)
    memo[0]["blocks"].append(
        p(
            "Démonstration : référence Python 2.7.18, cible Python 3.14 ; 3 tests avant, 2 échecs détectés, puis 3 tests réussis après correction."
        )
    )
    return report, memo
