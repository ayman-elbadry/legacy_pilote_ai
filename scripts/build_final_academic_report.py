"""Distinct final academic report from measured evidence; preserve prior reports."""

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.build_learning_report import (
    setup_fonts,
    section,
    paragraph,
    table,
    code,
    callout,
    build_pdf,
    build_docx,
)


def picture(path, caption):
    return {"kind": "image", "path": path, "caption": caption, "preserve_aspect": True}


def figures(summary):
    target = ROOT / "deliverables/figures"
    target.mkdir(exist_ok=True)
    configurations = summary["configurations"]
    categories = ["success", "functional_failure", "security_block", "technical_block", "provider_error"]
    names = ["Succès", "Échec fonctionnel", "Blocage sécurité", "Blocage technique", "Erreur fournisseur"]
    colors = ["#4f9b78", "#d87a6a", "#d6ad51", "#9a8bb9", "#6e95b6"]
    fig, ax = plt.subplots(figsize=(10, 4.8))
    bottom = np.zeros(5)
    for key, label, color in zip(categories, names, colors):
        values = np.array([r["outcomes"].get(key, 0) for r in configurations])
        ax.bar(list("ABCDE"), values, bottom=bottom, label=label, color=color)
        bottom += values
    ax.set(
        xlabel="Configuration",
        ylabel="Observations réellement enregistrées",
        title="Résultats de la répétition expérimentale — données réelles",
    )
    ax.legend(ncol=3, fontsize=8)
    fig.tight_layout()
    fig.savefig(target / "reliability_outcomes.png", dpi=180)
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.3))
    axes[0].bar(list("ABCDE"), [r["tokens_reported"] for r in configurations], color="#7662ad")
    axes[0].set(title="Tokens déclarés cumulés", ylabel="Tokens disponibles dans les réponses")
    axes[1].bar(list("ABCDE"), [r["wall_seconds"] for r in configurations], color="#608f9f")
    axes[1].set(title="Durées cumulées de bout en bout", ylabel="Secondes, attentes comprises")
    fig.tight_layout()
    fig.savefig(target / "reliability_costs.png", dpi=180)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(10, 4.8))
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.axis("off")
    nodes = [
        (0.02, 0.66, "React / FastAPI\nimports, plan, preuves"),
        (0.36, 0.66, "SQLite / Worker\nfile et mémoire"),
        (0.70, 0.66, "LangGraph\ninterruptions persistantes"),
        (0.02, 0.21, "Analyste / Planificateur\nTree-sitter + Groq"),
        (0.36, 0.21, "Transformateur / Vérificateur\nFissix, LLM, feedback"),
        (0.70, 0.21, "TestRunner + Git\nconfiance, tests, rollback"),
    ]
    for x, y, label in nodes:
        ax.add_patch(
            FancyBboxPatch(
                (x, y), 0.28, 0.2, boxstyle="round,pad=.008", facecolor="#f0edfa", edgecolor="#7662ad"
            )
        )
        ax.text(x + 0.14, y + 0.1, label, ha="center", va="center", fontsize=10)
    for a, b in [
        ((0.31, 0.76), (0.35, 0.76)),
        ((0.65, 0.76), (0.69, 0.76)),
        ((0.84, 0.65), (0.16, 0.43)),
        ((0.31, 0.31), (0.35, 0.31)),
    ]:
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="->", mutation_scale=13, color="#60647a"))
    ax.add_patch(
        FancyArrowPatch((0.65, 0.31), (0.69, 0.31), arrowstyle="<->", mutation_scale=13, color="#60647a")
    )
    ax.text(
        0.5,
        0.05,
        "Tests réels → feedback borné → correction ou retour au checkpoint ; le local n’isole pas le système",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout()
    fig.savefig(target / "architecture_finale.png", dpi=180)
    fig.savefig(target / "architecture_finale.svg")
    plt.close(fig)


def main():
    summary = json.loads((ROOT / "experiments/reliability-v2/summary.json").read_text(encoding="utf-8"))
    original = json.loads((ROOT / "experiments/local_summary.json").read_text(encoding="utf-8"))
    roots = json.loads((ROOT / "reports/root_causes_original.json").read_text(encoding="utf-8"))
    tests = json.loads((ROOT / "reports/verification-summary.json").read_text(encoding="utf-8"))
    proofs = json.loads((ROOT / "reports/defense-evidence.json").read_text(encoding="utf-8"))
    proof = next(
        (p for p in proofs if p["label"] == "semantics_product_audited"),
        next(p for p in proofs if p["label"] == "semantics_reproduced"),
    )
    r = json.loads((ROOT / proof["path"] / "full_report.json").read_text(encoding="utf-8"))
    figures(summary)
    setup_fonts()

    def pct(value):
        return "non calculable" if value is None else f"{value * 100:.1f} %"

    scientific_rows = [
        [
            v["configuration"],
            str(v["observations"]),
            f"{v['successes']}/{v['observations']}",
            pct(v["global_success_rate"]),
        ]
        for v in summary["configurations"]
    ]
    rate_rows = [
        [
            v["configuration"],
            pct(v["block_rate"]),
            f"{v['successes']}/{v['target_executed']} = {pct(v['conditional_success_given_execution'])}",
        ]
        for v in summary["configurations"]
    ]
    report = [
        section(
            "Résumé et portée de la contribution",
            paragraph(
                "LegacyPilot AI, sujet n°26 du Master d’excellence en IA, conserve quatre agents, LangGraph, Tree-sitter, Fissix, Groq, FastAPI, React et SQLite. Une migration réelle de semantics avec baseline Python 2, régression Python 3, correction Groq et validation finale a été reproduite. Ce rapport final est distinct du rapport pédagogique et du rapport académique antérieur."
            ),
            paragraph(
                f"L’étude initiale contient 25 observations. La nouvelle étude contient {summary['observations']} observations réellement effectuées sur 75 prévues, avec trois répétitions planifiées de cinq fixtures et cinq configurations. {summary['unexecuted']} essais restent non exécutés. Le bilan conserve tous les succès, échecs et blocages et ne conclut pas à une supériorité générale du multi-agents."
            ),
            paragraph(
                "Mots-clés : IA agentique ; migration Python 2/3 ; LangGraph ; Tree-sitter ; tests de régression ; revue humaine ; reproductibilité."
            ),
            paragraph(
                "Abstract — LegacyPilot AI coordinates four specialized roles to migrate Python 2 code while retaining behavioral evidence. A real Groq-assisted migration reproduced a Python 2 baseline, two Python 3 division regressions, corrective feedback and passing final tests. The product audit adds exact-version developer review for independent projects, atomic queue submission, bounded context previews and a portable Windows installer. The historical experimental engine is preserved separately from product changes. Recorded failures, security blocks and provider errors remain visible. The small fixture corpus and incomplete repetitions do not establish general multi-agent superiority. Local execution requires trusted reviewed code and is not an operating-system sandbox."
            ),
            callout(
                "Les fixtures préauditées et les projets revus explicitement par un développeur constituent la frontière d’autorisation locale. Chaque variante inconnue exige une nouvelle revue de ses empreintes ; l’approbation d’un plan ne suffit pas. subprocess et venv ne constituent pas une isolation de sécurité. Aucun dépôt externe inconnu n’a été exécuté ou publié."
            ),
        ),
        section(
            "Introduction générale et problématique",
            paragraph(
                "Un changement de version peut conserver la syntaxe tout en modifiant les calculs. Le cas suivi répartit un montant entier : 5 / 2 vaut 2 sous Python 2, et -5 / 2 vaut -3 ; Python 3 produit 2.5 et -2.5. Les tests métier sont l’oracle partiel. La règle // ne doit pas être appliquée à toutes les divisions sans connaître leur contrat."
            ),
            code(
                "def split_bill(total, people):\n    return total / people\n\n# Assertions originales, jamais modifiées :\nself.assertEqual(split_bill(5, 2), 2)\nself.assertEqual(split_bill(-5, 2), -3)"
            ),
            paragraph(
                "Les quatre rôles séparent compréhension, planification, transformation et vérification. Les observations et outils se rapprochent du principe ReAct ; la mémoire de feedback motive une comparaison avec et sans réparation. Ces références ne constituent pas une preuve des résultats propres à LegacyPilot. Le projet ne réentraîne pas les poids du modèle."
            ),
        ),
        section(
            "État de l’art et positionnement",
            paragraph(
                "Les conversions mécaniques telles que Fissix traitent des règles syntaxiques connues, mais ne déterminent pas à elles seules le contrat métier d’une division ou d’une API de texte. Les tests de caractérisation constituent un oracle partiel : un succès ne couvre que les assertions réellement exécutées. LegacyPilot conserve les tests originaux plutôt que de les réécrire pour rendre une transformation acceptable."
            ),
            paragraph(
                "ReAct (Yao et al., ICLR 2023) étudie des décisions combinant observations et actions outillées. Notre système s’en inspire avec des demandes d’outils encodées en JSON, validées avant exécution ; cela ne signifie pas que son protocole expérimental reproduit ReAct. Reflexion (Shinn et al., 2023) motive l’utilisation de feedback textuel et de mémoire. Ici, la mémoire SQLite conserve des observations et erreurs, sans réentraîner les poids de Groq."
            ),
            paragraph(
                "La contribution étudiée est une orchestration traçable de quatre rôles, des conversions mécaniques et une boucle de tests/correction. Les ablations comparent cette architecture à des variantes sous conditions décrites. Les références bibliographiques apportent un cadre conceptuel ; leurs résultats ne sont jamais transférés à nos mesures. Le confinement d’un programme inconnu et son autorisation humaine sont deux questions distinctes."
            ),
        ),
        section(
            "Architecture technique et invariants",
            picture(
                "figures/architecture_finale.png",
                "Architecture des modules réellement présents ; les flèches représentent les dépendances de contrôle et de preuve.",
            ),
            paragraph(
                "React appelle FastAPI ; MigrationService crée le workspace et les checkpoints Git. Le worker consomme une file SQLite et exécute le StateGraph LangGraph. SQLite conserve les événements, états, mémoires et checkpoints du graphe. Le plan provoque une interruption ; une approbation explicite reprend le même thread. Git restaure les fichiers en cas d’échec de tâche. Les deux stockages ne forment pas une transaction distribuée."
            ),
            table(
                ["Composant", "Responsabilité réelle"],
                [
                    ["Legacy Analyst", "Inventaire, risques et observations avec outils autorisés."],
                    ["Migration Planner", "Tâches, dépendances, critères et signalement des risques."],
                    ["Code Transformer", "Fissix puis réparation LLM à contexte exact, tests protégés."],
                    ["Regression Verifier", "Tests réels, comparaison à la baseline et feedback."],
                    ["TestRunner", "local, static, docker optionnel, remote préparé non opérationnel."],
                ],
            ),
            code(
                "subprocess.run(\n    [executable, *flags, str(harness), str(snapshot)],\n    shell=False, timeout=settings.test_timeout_seconds,\n    capture_output=True, env=clean_environment(executable),\n)"
            ),
            paragraph(
                "L’extrait illustre le contrat du runner ; le code complet se trouve dans backend/app/testing/runners.py. Avant cette commande, provenance, manifeste, fichiers, tests et AST de variantes approuvées sont vérifiés, puis la copie temporaire est contrôlée à nouveau. Aucun résultat JSON LLM n’autorise directement une commande système."
            ),
        ),
        section(
            "Graphe LangGraph et contrôle de la migration",
            picture(
                "figures/langgraph_reel.png",
                "Chemin de la configuration C : approbation, tests, feedback et rollback ; branches A/E omises pour la lisibilité.",
            ),
            paragraph(
                "Le graphe complet réellement construit par build_graph(...).get_graph().draw_mermaid() est livré dans figures/langgraph_reel.mmd. Il conserve également les branches de sélection A/E, replanification et rollback. Le dessin ci-dessus détaille le chemin principal de C sans prétendre montrer toutes les arêtes. Les tests réels du vérificateur décident de la correction, de la validation ou de l’arrêt ; l’approbation du plan ne modifie jamais les règles d’autorisation du runner local."
            ),
        ),
        section(
            "Analyse des 25 observations initiales",
            table(
                ["Configuration", "Succès initiaux"],
                [[v["configuration"], f"{v['successes']}/5"] for v in original["configurations"]],
            ),
            paragraph(
                "Les catégories terminales de l’analyse initiale sont : "
                + ", ".join(f"{k} : {v}" for k, v in roots["counts"].items())
                + ". Une issue bloquée peut aussi avoir révélé une régression avant son blocage. Ces dimensions ne doivent pas être confondues."
            ),
            table(
                ["Blocage C", "Cause racine établie"],
                [
                    [
                        "files",
                        "Régression du contrat de liste, puis compréhension non auditée bloquée avant exécution.",
                    ],
                    [
                        "imports",
                        "readfp supprimé en Python 3.14, puis choix de read_string hors variante auditée read_file.",
                    ],
                    [
                        "semantics",
                        "Deux régressions détectées ; vérificateur relisant source et tests pendant trois rounds sans décision.",
                    ],
                    [
                        "products",
                        "HTTP 400 avant baseline, sans corps d’erreur conservé ; cause exacte non déterminable.",
                    ],
                ],
            ),
            paragraph(
                "Le rapport détaillé docs/ROOT_CAUSE_ANALYSIS.md et le JSON reports/root_causes_original.json décrivent individuellement les 25 cas, les erreurs et les propositions non exécutées. Un HTTP 400 ancien n’est pas automatiquement classé comme erreur de format. Les quotas du pilote ne sont pas attribués aux essais sans événement probant."
            ),
        ),
        section(
            "Améliorations de fiabilité et coût du contexte",
            paragraph(
                "Les petits fichiers sources et tests sont fournis dès la première décision. Les lectures identiques sont mémorisées au sein d’une instance d’agent ; les processus de tests ne sont jamais mis en cache. Les observations additionnelles sont conservées, les doublons ne sont pas réexécutés et le dernier round demande explicitement une décision finale. Les limites de boucles et budgets restent actives."
            ),
            paragraph(
                "Les schémas Pydantic rejettent les champs supplémentaires. Analyste et vérificateur reçoivent un schéma d’observation sans la définition inutile des tâches. Les résultats de tests transmis au modèle sont condensés ; les sorties complètes restent dans les preuves. Avant une correction, Fissix reconstruit la base mécanique, puis le LLM est invité à modifier une expression ou une API, sans refactoriser l’algorithme."
            ),
            paragraph(
                "Le provider Groq utilise le mode JSON avec validation locale, une reprise de format bornée, une reprise de transport bornée et les reprises 429 limitées. Le mode de soumission par outil reste sélectionnable pour compatibilité. La documentation Groq indique que JSON Object Mode garantit la syntaxe JSON, pas la conformité au schéma : Pydantic reste nécessaire. Les paramètres effectifs du modèle, dont reasoning_effort=none, sont fixés dans le manifeste."
            ),
            code(
                'class ObservationDecision(BaseModel):\n    model_config = ConfigDict(extra="forbid")\n    summary: str\n    tools: list[ToolRequest] = []\n    recommendations: list[str] = []\n    replan: bool = False'
            ),
            paragraph(
                "Les événements fournisseur conservent statut HTTP, catégorie autorisée, délai, durée et compteurs disponibles, sans corps d’erreur contenant du code ou des secrets. Les tokens d’une réponse invalide avec compteur restent chargés. Une requête sans compteur ne permet pas d’inventer une consommation nulle."
            ),
        ),
        section(
            "Protocole répété et équité de l’ablation",
            paragraph(
                "Trois blocs complets de 25 essais sont planifiés. Chaque bloc utilise les mêmes cinq fixtures et configurations A/B/C/D/E ; l’ordre est mélangé avec des graines dérivées de 2611. Les mêmes paramètres Groq, température, versions, tests, manifeste de confiance et budgets s’appliquent. La nouvelle étude a son propre manifeste, archive du moteur, empreintes et fichiers bruts ; les résultats initiaux sont conservés."
            ),
            table(
                ["Condition", "Définition"],
                [
                    ["A", "Une transformation LLM, sans Fissix, réparation ni collaboration."],
                    [
                        "B",
                        "Analyse et plan multi-agents, transformation Fissix, vérification déterministe sans correction.",
                    ],
                    ["C", "Architecture avec feedback, mémoire et réparation Groq bornée."],
                    ["D", "C sans arbre Tree-sitter ni outil de parsing Tree-sitter."],
                    ["E", "Fissix seul, sans requête LLM."],
                ],
            ),
            paragraph(
                "L’ancienne ablation perdait toutes les règles de risques quand l’AST Python 3 ne pouvait pas parser du Python 2. La nouvelle détection commune repose sur tokenize, exclut chaînes et commentaires et utilise les mêmes règles pour C et D. Un test vérifie l’égalité des risques sur les fichiers des cinq fixtures. Tree-sitter reste responsable de la structure et des positions dans C ; D conserve l’AST quand il peut parser."
            ),
            callout(
                "Sur ces petits programmes, les sources complètes rendent certaines informations structurelles redondantes. L’ablation n’isole donc pas une précision générale du parseur. Les changements groupés de prompts, provider et contexte ne permettent pas d’attribuer une amélioration à une seule composante."
            ),
        ),
        section(
            "Définitions des taux et dénominateurs",
            table(
                ["Indicateur", "Définition utilisée"],
                [
                    [
                        "Succès global",
                        "Succès / essais réellement observés ; les essais jamais lancés sont déclarés séparément.",
                    ],
                    ["Blocage", "Blocages sécurité + techniques + fournisseur / observations."],
                    [
                        "Succès conditionnel à exécution",
                        "Succès / essais avec baseline réelle réussie et au moins une exécution cible de tests, y compris les essais partiels ensuite bloqués.",
                    ],
                    [
                        "Succès parmi évaluables",
                        "Succès / issues terminales succès ou échec fonctionnel ; les blocages non résolus sont exclus. Ce taux peut sembler élevé avec un très petit dénominateur.",
                    ],
                ],
            ),
            paragraph(
                "Un échec fonctionnel nécessite une preuve de test. Un blocage de variante ne démontre pas que le correctif est faux. Un échec de fournisseur avant baseline n’est pas une régression. Les résultats de l’ancienne et de la nouvelle étude sont présentés séparément, car les conditions ont changé."
            ),
        ),
        section(
            "Résultats répétés réellement disponibles",
            paragraph(
                f"{summary['observations']} observations enregistrées ; {summary['unexecuted']} planifiées mais non lancées. État du lot : {'arrêt des appels LLM pour quota quotidien, références E complétées' if summary.get('quota_stop') else 'terminé' if summary['complete'] else 'en cours'}. Les répétitions effectives par configuration sont dans le manifeste et le tableau brut."
            ),
            paragraph(
                "La livraison précédente contenait 38 observations. La reprise utilise exclusivement l’archive du moteur historique, vérifiée par empreintes, et ne relance que les entrées absentes. Un nouvel arrêt TPD laisse les autres essais non exécutés. Une erreur fournisseur peut survenir avant baseline ou après des tests réels ; le statut terminal et les observations intermédiaires restent séparés. L’état persistant et les erreurs sont conservés dans experiments/reliability-v2/resume_state.json et study.json."
            ),
            table(["Condition", "N", "Succès", "Taux global"], scientific_rows),
            table(
                ["Condition", "Bloc 1 : N/succès", "Blocs 2 et 3 : N/succès"],
                [
                    [
                        v["configuration"],
                        f"{v['repetitions']['1']['n']}/{v['repetitions']['1']['successes']}",
                        "; ".join(
                            f"{v['repetitions'][str(rep)]['n']}/{v['repetitions'][str(rep)]['successes']}"
                            for rep in [2, 3]
                        ),
                    ]
                    for v in summary["configurations"]
                ],
            ),
            table(["Condition", "Taux de blocage", "Succès parmi essais exécutés"], rate_rows),
            picture(
                "figures/reliability_outcomes.png",
                "Toutes les issues terminales sont conservées. Une couleur représente une catégorie, pas une mesure d’équivalence complète.",
            ),
            paragraph(
                "Arrêt pour quota : "
                + (
                    json.dumps(summary["quota_stop"], ensure_ascii=False)
                    if summary.get("quota_stop")
                    else "aucun arrêt quotidien enregistré."
                )
            ),
            paragraph(
                "Les effectifs, catégories et taux sont descriptifs. Trois répétitions sur les mêmes cinq fixtures ne sont pas quinze projets indépendants. Aucun test de significativité ni classement général n’est revendiqué. Les petits dénominateurs conditionnels et les variantes préauditées peuvent fortement influencer les résultats."
            ),
        ),
        section(
            "Tokens, reprises et durées",
            paragraph(
                "Télémétrie du nouveau lot : "
                + ", ".join(
                    f"{key} = {sum(row[key] for row in summary['rows'])}"
                    for key in [
                        "provider_requests",
                        "llm_calls",
                        "quota_events",
                        "connection_events",
                        "format_events",
                    ]
                )
                + ". Ces compteurs incluent les incidents récupérés par retry ; ils ne représentent pas tous des échecs terminaux. Les HTTP 400 initiaux restent de cause inconnue, car le détail n’avait pas été journalisé."
            ),
            table(
                ["Condition", "Tokens déclarés", "Durée totale en secondes"],
                [
                    [v["configuration"], str(v["tokens_reported"]), f"{v['wall_seconds']:.2f}"]
                    for v in summary["configurations"]
                ],
            ),
            picture(
                "figures/reliability_costs.png",
                "Sommes sur les observations disponibles ; les effectifs et reprises diffèrent. Aucun tarif monétaire n’est supposé.",
            ),
            paragraph(
                "Les durées utilisent les horodatages réels de création et de fin et incluent attente fournisseur et contrôle. Le défaut historique perdant le temps avant approbation a été corrigé et testé. Les compteurs du moteur historique restent conservés séparément dans le premier jeu. Les tokens sont les valeurs retournées par le fournisseur, pas une estimation de facture complète des appels sans compteur."
            ),
        ),
        section(
            "Reproductibilité de semantics et preuves de soutenance",
            paragraph(
                f"L’exécution reproduite retenue est {proof['migration_id']}, avec {proof['tokens']} tokens déclarés. La baseline exécute trois tests sous Python 2.7.18. Fissix corrige unicode mais conserve / ; les tests positifs et négatifs échouent. Le vérificateur produit un feedback, Groq corrige le code, puis les trois tests et la validation globale passent sous Python 3.14."
            ),
            code(r["changes"][-1]["new"]),
            picture(
                "defense/production-audit/baseline-produit.png",
                "Capture réelle de la baseline Python 2 : trois tests exécutés et réussis.",
            ),
            picture(
                "defense/production-audit/regressions-produit.png",
                "Capture réelle des deux régressions sous Python 3, avant correction. Les traces complètes restent dans les JSON.",
            ),
            picture(
                "defense/production-audit/finaux-produit.png",
                "Trois tests réussis après feedback et correction Groq ; même inventaire de tests.",
            ),
            picture(
                "defense/production-audit/diff-produit.png",
                "Partie visible du diff réel de correction : / devient // pour le contrat testé ; aucune assertion n’est réécrite.",
            ),
            paragraph(
                "Le dossier deliverables/defense contient code avant/après, baseline, plan approuvé, premier patch, deux erreurs, feedback, correction, tests finaux, diff Git et traces des quatre agents. Les fichiers checksums.json attestent l’intégrité des paquets. La vidéo WebM et sa page HTML sont lisibles hors ligne et indiquent qu’il s’agit d’une exécution déjà terminée."
            ),
            callout(
                "Une reproduction n’est pas la promesse d’un résultat identique à chaque nouvel appel : le service distant et ses quotas restent variables. La vidéo de secours conserve une preuve vérifiable sans présenter des appels simulés comme un lancement en direct."
            ),
        ),
        section(
            "Audit final du produit et installation reproductible",
            paragraph(
                f"La suite du produit comporte {tests['backend']['passed']} tests backend réussis, {tests['frontend']['passed']} tests frontend et {tests['browser']['passed']} parcours Chromium. Les doublures de fournisseur utilisées par les tests sont explicitement distinctes de la migration Groq réelle présentée ci-dessus. Le moteur du produit corrigé et ses empreintes sont séparés du moteur expérimental d6a7521, pour ne pas mélanger les conditions."
            ),
            paragraph(
                "Les corrections couvrent la soumission atomique des jobs, la conservation des demandes d’annulation, les fichiers de package vides, l’encodage avant écriture de patches multifichiers, les lectures mises en cache invalidées par contenu, les dépendances ordonnées, les aperçus de contexte bornés et le chargement complet des événements. Research Lab montre les vrais jeux de données, leurs dénominateurs et les essais non lancés. FINAL_AUDIT.md décrit causes, gravité, corrections et preuves."
            ),
            paragraph(
                "Une autorisation humaine est désormais possible pour un nouveau projet approprié au mode local : inventaire sans exécution, lecture réelle du code, validation interactive d’une empreinte et registre signé hors workspace. Les variantes inconnues suspendent le graphe avant exécution, jusqu’à une nouvelle revue ; les tests et fichiers protégés restent identiques. Les motifs demandant une isolation sont refusés. Aucun endpoint ou outil d’agent ne peut accorder cette autorisation. Une signature HMAC ne protège pas contre un compte Windows compromis."
            ),
            paragraph(
                "Le test de taille moyenne crée lui-même 30 modules/classes et 30 tests connus, utilise réellement Fissix et Python 2/3, attend la revue de la variante, reprend et vérifie l’export. Les autorisations y sont une préparation contrôlée de test ; ce n’est pas une migration Groq d’un dépôt externe ni une validation de legacy_inventory_python2.zip, absent lors de la recherche."
            ),
            paragraph(
                "Install-LegacyPilot.ps1 a été exécuté dans un dossier distinct sans copier le venv, node_modules ou le .env privé. L’installation des dépendances, le build, le démarrage des trois services et la persistance après arrêt/redémarrage ont été vérifiés. Les outils système du même PC et les caches de téléchargement restent utilisés ; un second ordinateur physique n’a pas été testé. Voir reports/clean-install-validation.json et docs/INSTALLATION_FINALE.md."
            ),
        ),
        section(
            "Dépôts externes et sécurité de l’exécution",
            paragraph(
                "Bottle 0.12.8, Click 3.3 et Requests v2.2.1 ont été étudiés statiquement aux commits de datasets/sources.json. Bottle utilise un lanceur unittest et des profils de dépendances optionnels ; Click requiert pytest/colorama et une locale adaptée ; Requests conserve un environnement pytest ancien. Leur exécution n’a pas été validée. Les détails et contraintes sont dans docs/EXTERNAL_REPOSITORIES_STUDY.md."
            ),
            paragraph(
                "Une VM hébergée jetable avec conteneurs restreints pourrait fournir une alternative distante. Les sources publiques exactes et dépendances doivent être revues, le processus de test ne doit recevoir aucun secret, credentials ou socket Docker. Réseau, disque, processus, ressources et durée doivent être contraints. Les permissions GitHub et masques de logs ne constituent pas à eux seuls cette isolation."
            ),
            callout(
                "Aucun de ces dépôts n’a été exécuté localement, publié ou envoyé à un service distant. RemoteRunner demeure préparé mais non opérationnel. La faisabilité documentaire n’est pas une validation d’infrastructure."
            ),
        ),
        section(
            "Validation du produit et limites",
            paragraph(
                f"Les rapports de tests enregistrent {tests['backend']['passed']} tests backend réussis, {tests['frontend']['passed']} tests frontend et {tests['browser']['passed']} parcours navigateur. Les tests du produit avec doublures sont distincts des migrations réellement exécutées. Les nouvelles vérifications portent sur cache de lectures, conservation du contexte, validation des réponses, comptage des retries et équité des risques C/D."
            ),
            paragraph(
                "Limites : petit corpus, une seule famille de versions, variante locale restreinte par audit, oracle de tests incomplet, absence d’exécution externe et de couverture des fixtures, modèle hébergé non entièrement contrôlable, résultats de provider sans compteurs parfois inconnus, plateforme mono-opérateur. Le succès des tests ne prouve pas une équivalence totale."
            ),
            paragraph(
                "Le runner local conserve les droits de l’utilisateur Windows. Les empreintes, timeout, environnement minimal et flags Python limitent les entrées et l’exposition, pas l’accès au système. Aucun résultat scientifique ne justifie de supprimer ces contrôles."
            ),
        ),
        section(
            "Perspectives et conclusion",
            paragraph(
                "L’analyse des causes a séparé les restrictions de confiance des régressions et des pannes du fournisseur. Les améliorations ciblent le contexte utile, les relectures, les schémas et les reprises bornées. Les résultats répétés, même défavorables, restent décrits par leurs effectifs réels et leurs dénominateurs."
            ),
            paragraph(
                "Les prochaines étapes sont la validation d’un service distant autorisé, l’élargissement indépendant du corpus, une annotation des risques, davantage de répétitions et des ablations séparant prompts, provider et mémoire. Aucune supériorité artificielle des agents ni généralisation de sécurité à du code inconnu n’est annoncée."
            ),
        ),
        section(
            "Références et annexes vérifiables",
            table(
                ["Source", "Usage"],
                [
                    [
                        "LangGraph — https://docs.langchain.com/oss/python/langgraph/persistence",
                        "Checkpoints, threads et persistance du graphe.",
                    ],
                    [
                        "Tree-sitter — https://tree-sitter.github.io/py-tree-sitter/",
                        "Analyse syntaxique et API des liaisons Python.",
                    ],
                    [
                        "ReAct, Yao et al., ICLR 2023 — arxiv.org/abs/2210.03629",
                        "Contexte des décisions et actions outillées.",
                    ],
                    [
                        "Reflexion, Shinn et al., 2023 — arxiv.org/abs/2303.11366",
                        "Contexte du feedback et de la mémoire, sans transposer leurs résultats.",
                    ],
                    [
                        "Groq — console.groq.com/docs/structured-outputs",
                        "JSON Object Mode et nécessité de valider le schéma.",
                    ],
                    ["Groq — console.groq.com/docs/rate-limits", "Quotas, en-têtes et Retry-After."],
                    [
                        "GitHub — docs.github.com/en/actions/concepts/security/compromised-runners",
                        "Risques de jetons et exfiltration ; service distant non validé.",
                    ],
                    [
                        "Code et preuves locales",
                        "experiments/reliability-v2, reports, deliverables/defense et docs/ROOT_CAUSE_ANALYSIS.md.",
                    ],
                ],
            ),
            paragraph(
                "Documentation Groq et GitHub consultée pour cette édition du 11 décembre 2026. Les versions et paramètres réellement utilisés figurent dans les manifestes ; les résultats viennent exclusivement des journaux locaux."
            ),
        ),
    ]
    target = ROOT / "deliverables/rapport_academique_final_contenu.json"
    target.write_text(
        json.dumps({"date": "2026-12-11", "sections": report}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    markdown = "# LegacyPilot AI — Rapport académique final distinct\n\n11 décembre 2026\n\n"
    for i, s in enumerate(report, 1):
        markdown += f"## {i}. {s['title']}\n\n"
        for block in s["blocks"]:
            if block["kind"] in {"paragraph", "callout"}:
                markdown += block["text"] + "\n\n"
            elif block["kind"] == "code":
                markdown += "```python\n" + block["text"] + "\n```\n\n"
            elif block["kind"] == "image":
                markdown += f"![{block['caption']}]({block['path']})\n\n"
            elif block["kind"] == "table":
                markdown += (
                    "| "
                    + " | ".join(block["headers"])
                    + " |\n|"
                    + "|".join(["---"] * len(block["headers"]))
                    + "|\n"
                )
                markdown += "".join("| " + " | ".join(map(str, row)) + " |\n" for row in block["rows"]) + "\n"
    (ROOT / "deliverables/rapport_academique_final.md").write_text(markdown, encoding="utf-8")
    pages = build_pdf(
        "rapport_academique_final.pdf",
        "LegacyPilot AI — Rapport académique final",
        "Analyse des causes, fiabilité, protocole répété et preuves réelles",
        report,
    )
    build_docx(
        "rapport_academique_final.docx",
        "LegacyPilot AI — Rapport académique final",
        "Analyse des causes, fiabilité, protocole répété et preuves réelles",
        report,
    )
    print(
        json.dumps(
            {
                "final_report_pages": pages,
                "sections": len(report),
                "actual_observations": summary["observations"],
            }
        )
    )


if __name__ == "__main__":
    main()
