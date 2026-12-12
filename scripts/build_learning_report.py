"""Build a French teaching report and an oral-defense revision sheet from verified evidence."""

import json
import sys
import re
import textwrap
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    PageBreak,
    PageTemplate,
    Paragraph,
    Preformatted,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "deliverables"
DATE = "11 décembre 2026"
sys.path.insert(0, str(ROOT))
from scripts.local_evidence import teaching_sections


def paragraph(text):
    return {"kind": "paragraph", "text": text}


def section(title, *blocks):
    return {"title": title, "blocks": list(blocks)}


def code(text):
    return {"kind": "code", "text": textwrap.dedent(text).strip()}


def bullets(*items):
    return {"kind": "bullets", "items": list(items)}


def table(headers, rows):
    return {"kind": "table", "headers": headers, "rows": rows}


def callout(text):
    return {"kind": "callout", "text": text}


def evidence():
    summary = json.loads((ROOT / "reports/verification-summary.json").read_text(encoding="utf-8"))
    suites = ET.parse(ROOT / "reports/backend-tests.xml").getroot()
    count = sum(int(item.get("tests", 0)) for item in suites.findall("testsuite"))
    assert count == summary["backend"]["passed"]
    return summary


def workflow_figure():
    directory = OUT / "figures"
    directory.mkdir(parents=True, exist_ok=True)
    labels = [
        "Importer\nCopie isolée",
        "Analyser\nRisques du code",
        "Baseline\nTests avant",
        "Planifier\nTâches précises",
        "Approuver\nDécision humaine",
        "Transformer\nPatch ciblé",
        "Vérifier\nTests après",
        "Rapport\nPreuves et limites",
    ]
    positions = [(0.02 + 0.25 * i, 0.64) for i in range(4)] + [(0.77 - 0.25 * i, 0.20) for i in range(4)]
    fig, ax = plt.subplots(figsize=(11, 4.6))
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.axis("off")
    for index, ((xpos, ypos), label) in enumerate(zip(positions, labels)):
        patch = FancyBboxPatch(
            (xpos, ypos),
            0.21,
            0.22,
            boxstyle="round,pad=0.007,rounding_size=0.02",
            facecolor="#eef0ff" if index != 4 else "#fff1d8",
            edgecolor="#7662d8",
            linewidth=1.3,
        )
        ax.add_patch(patch)
        ax.text(
            xpos + 0.105,
            ypos + 0.11,
            label,
            ha="center",
            va="center",
            fontsize=11,
            color="#202640",
            linespacing=1.7,
        )
    for index in range(7):
        x1, y1 = positions[index]
        x2, y2 = positions[index + 1]
        start, end = (
            ((x1 + 0.215, y1 + 0.11), (x2 - 0.01, y2 + 0.11))
            if index < 3
            else (
                ((x1 + 0.105, y1 - 0.01), (x2 + 0.105, y2 + 0.235))
                if index == 3
                else ((x1 - 0.01, y1 + 0.11), (x2 + 0.22, y2 + 0.11))
            )
        )
        ax.add_patch(
            FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=14, color="#5c6180", linewidth=1.2)
        )
    ax.add_patch(
        FancyArrowPatch(
            (0.375, 0.19),
            (0.625, 0.19),
            connectionstyle="arc3,rad=.35",
            arrowstyle="-|>",
            mutation_scale=14,
            color="#b66724",
            linewidth=1.4,
        )
    )
    ax.text(
        0.50,
        0.015,
        "Échec réparable : retour au transformateur avec le résultat des tests",
        ha="center",
        fontsize=10,
        color="#98561e",
    )
    ax.text(
        0.50,
        0.97,
        "Une tâche peut être corrigée, replanifiée ou restaurée selon le verdict",
        ha="center",
        fontsize=11,
        color="#424861",
    )
    fig.tight_layout(pad=0.4)
    target = directory / "workflow_pedagogique.png"
    fig.savefig(target, dpi=190, facecolor="white")
    fig.savefig(target.with_suffix(".svg"), facecolor="white")
    plt.close(fig)
    return target


def content(summary):
    coverage = f"{summary['backend']['coverage_percent']:.2f}".replace(".", ",")
    report = [
        section(
            "Le projet expliqué avec une situation concrète",
            paragraph(
                "Une entreprise possède un petit programme ancien qui répartit une somme entre plusieurs personnes. Le programme fonctionne sous Python 2. L’entreprise souhaite passer à Python 3 pour maintenir son logiciel plus facilement. Elle veut conserver les règles de calcul déjà utilisées."
            ),
            paragraph(
                "LegacyPilot AI est l’application que nous développons pour accompagner ce travail. Elle reçoit un projet Python, examine son code, propose un plan de migration, applique des modifications dans une copie et rassemble des résultats de vérification. L’objectif est de rendre chaque transformation contrôlable et explicable."
            ),
            callout(
                "L’idée à retenir : moderniser un programme consiste à changer sa technologie en préservant les comportements métier couverts par les vérifications."
            ),
            paragraph(
                "Le projet est réalisé par Agentic Minds, composé d’Aymane EL BADRY et d’Oumaima EL HABTI, dans le module Intelligence Artificielle Agentique du Master d’excellence en Intelligence Artificielle. L’établissement est l’Université Hassan II de Casablanca, Faculté des Sciences Ben M’Sik. L’encadrement est assuré par Pr. CHEMLAL Yman."
            ),
            paragraph(
                "Cette édition pédagogique explique l’implémentation existante. Le moteur et l’interface sont développés ; l’analyse et la planification avec Groq ont été exécutées. La migration complète avec tests de dépôts dans Docker reste à valider, car Docker n’est pas disponible dans l’environnement vérifié."
            ),
        ),
        section(
            "Le problème de la division et la notion de régression",
            paragraph(
                "Le terme legacy désigne ici un logiciel ancien dont les fonctionnalités restent utiles. Une migration change sa version de langage ou sa technologie. Une régression apparaît lorsqu’un comportement qui fonctionnait avant le changement ne satisfait plus le contrat attendu."
            ),
            code("""def split_bill(total, people):
    return total / people"""),
            paragraph(
                "Dans cet exemple, total et people sont des entiers et le métier exige un nombre entier d’unités. Sous Python 2, 5 / 2 donne 2. Sous Python 3, le même calcul donne 2.5. La fonction peut être acceptée par l’analyse syntaxique Python 3 tout en produisant un résultat différent."
            ),
            code("""# Contrat attendu dans la fixture
self.assertEqual(split_bill(5, 2), 2)
self.assertEqual(split_bill(-5, 2), -3)"""),
            paragraph(
                "Ces assertions sont des attentes explicites. Si la première obtient 2.5 après migration, le test échoue et rend la différence visible. Pour ce contrat précis, une réparation possible remplace / par //, qui réalise une division avec arrondi vers le bas."
            ),
            code("""def split_bill(total, people):
    return total // people"""),
            callout(
                "Il ne faut pas remplacer tous les / par //. La décision dépend du contrat métier. Un calcul scientifique qui exige un résultat décimal ne doit pas recevoir cette modification."
            ),
            paragraph(
                "La fixture semantics du dépôt contient cet exemple ainsi qu’un usage de unicode. Le scénario vise à montrer une transformation mécanique, une régression détectée puis une réparation. Ce déroulement complet avec modèle réel et Docker est un test à réaliser ; il n’est pas un résultat déjà obtenu."
            ),
        ),
        section(
            "Le vocabulaire indispensable",
            table(
                ["Mot", "Sens dans LegacyPilot"],
                [
                    ["Dépôt", "Dossier de code, fichiers de configuration et tests d’un projet."],
                    ["Migration", "Passage d’un projet vers une autre version de langage ou de technologie."],
                    [
                        "Comportement métier",
                        "Résultat attendu par l’utilisateur, par exemple la règle de partage d’une somme.",
                    ],
                    ["Régression", "Comportement attendu qui ne fonctionne plus après une modification."],
                    ["Baseline", "Résultat de référence mesuré avant la transformation."],
                    ["Test", "Programme qui compare un résultat obtenu à une attente explicite."],
                    [
                        "LLM",
                        "Modèle de langage capable de produire du texte ou du code à partir d’une consigne.",
                    ],
                    [
                        "Agent",
                        "Rôle logiciel doté d’un objectif, d’outils autorisés, d’un état et de règles de décision.",
                    ],
                    [
                        "Outil",
                        "Fonction exécutée par l’application : lire un fichier, parser du code ou lancer des tests.",
                    ],
                    ["Patch", "Modification ciblée d’un fichier, avec un contexte précis."],
                    ["Diff", "Présentation des lignes ajoutées et supprimées entre deux états."],
                    ["Workspace", "Copie de travail isolée du dépôt original."],
                    ["Checkpoint", "État enregistré permettant une reprise ou une restauration."],
                    ["Rollback", "Restauration des fichiers au checkpoint choisi."],
                    ["Sandbox", "Environnement restreint prévu pour exécuter le code d’un dépôt importé."],
                    ["Worker", "Processus distinct qui traite les tâches longues de migration."],
                    ["API", "Interface HTTP utilisée par le navigateur pour communiquer avec le backend."],
                    [
                        "Token",
                        "Unité de traitement du modèle, utilisée pour suivre la consommation des appels.",
                    ],
                ],
            ),
        ),
        section(
            "Le parcours complet d’une migration",
            {
                "kind": "image",
                "path": "figures/workflow_pedagogique.png",
                "caption": "Flux général. Les branches de correction, de replanification et de rollback sont décidées selon les résultats et les limites.",
            },
            bullets(
                "Importer : l’utilisateur fournit un ZIP ou un dépôt GitHub public. Une copie de travail est créée.",
                "Analyser : le moteur inventorie les fichiers et repère des risques de migration.",
                "Mesurer la baseline : les tests de référence doivent s’exécuter dans l’environnement Python source.",
                "Planifier : l’agent propose des tâches, leurs fichiers, risques et critères d’acceptation.",
                "Approuver : l’utilisateur examine le plan avant l’application des modifications.",
                "Transformer : une tâche modifie les fichiers autorisés et produit un diff.",
                "Vérifier : les tests de la version cible sont comparés à la baseline.",
                "Décider : accepter la tâche, demander une correction, replanifier ou restaurer le checkpoint.",
                "Rapporter : l’application conserve les résultats disponibles et leurs limitations.",
            ),
            paragraph(
                "Dans l’état actuel, le graphe peut produire un plan même si la baseline est bloquée. Un plan constitue une proposition de travail. Une validation complète nécessite ensuite une baseline exécutable et des preuves concordantes. Après avoir installé Docker, il faut créer une nouvelle migration pour obtenir cette référence avant transformation."
            ),
        ),
        section(
            "Les quatre agents et leurs responsabilités",
            paragraph(
                "Les quatre agents sont des rôles logiciels spécialisés. Ils ne nécessitent pas quatre modèles différents et ne s’exécutent pas obligatoirement en parallèle. Dans notre implémentation, le graphe les appelle suivant l’état de la migration et les résultats obtenus."
            ),
            table(
                ["Agent", "Entrées", "Travail et sortie"],
                [
                    [
                        "Legacy Analyst",
                        "Code, inventaire et observations des outils",
                        "Comprendre la structure et les risques ; produire un rapport d’analyse.",
                    ],
                    [
                        "Migration Planner",
                        "Analyse, baseline et erreurs connues",
                        "Décomposer la migration ; produire des tâches avec dépendances et critères d’acceptation.",
                    ],
                    [
                        "Code Transformer",
                        "Tâche approuvée, sources utiles et feedback",
                        "Proposer et appliquer des modifications ciblées ; produire un patch et un diff.",
                    ],
                    [
                        "Regression Verifier",
                        "Code modifié, tests et baseline",
                        "Examiner les résultats ; produire un verdict et un feedback exploitable.",
                    ],
                ],
            ),
            paragraph(
                "L’analyste utilise réellement Tree-sitter pour extraire des informations. Il peut demander une lecture de source ou une analyse complémentaire. Le planificateur doit cibler des fichiers existants et fournir des identifiants de tâches cohérents. Les dépendances d’une tâche doivent apparaître avant celle-ci dans le plan."
            ),
            paragraph(
                "Le transformateur commence normalement par Fissix pour les conversions mécaniques couvertes. Après un échec, le LLM peut proposer une réparation à partir des sources, des erreurs et des patches précédemment échoués. Les modifications sont limitées aux fichiers approuvés et les fichiers de tests sont protégés."
            ),
            paragraph(
                "Le vérificateur exploite les résultats d’outils. En cas d’échec, son rôle LLM peut suggérer des analyses supplémentaires, une réparation ou une replanification. Le verdict ne devient pas positif simplement parce que le modèle affirme que le changement est correct."
            ),
            callout(
                "À l’oral : l’analyste comprend, le planificateur organise, le transformateur modifie et le vérificateur contrôle. Chacun possède des outils autorisés et partage l’état de la migration."
            ),
        ),
        section(
            "La décision d’un agent et le rôle du modèle de langage",
            paragraph(
                "Un LLM reçoit une consigne et un contexte, puis produit une réponse. Un agent du projet utilise cette réponse dans une boucle contrôlée : il observe les données, demande un outil autorisé, reçoit le résultat puis formule une décision ou une nouvelle demande."
            ),
            code("""Consigne du rôle + faits connus + mémoire
        → réponse structurée du modèle
        → validation des noms et paramètres
        → exécution locale de l’outil autorisé
        → nouvelle observation ou décision finale"""),
            paragraph(
                "Les outils ont des contrats Pydantic. Par exemple, read_source_file attend un paramètre file contenant un seul chemin relatif. Une demande utilisant files avec une liste est invalide. Le moteur renvoie alors un message de correction au modèle dans la limite du nombre de tours autorisé."
            ),
            paragraph(
                "Cette capacité d’observation, d’action et d’adaptation donne son caractère agentique au système. Les capacités restent encadrées : un agent ne dispose pas d’un accès shell arbitraire. Les conditions du graphe, la validation des patches et les verdicts sont aussi des règles déterministes de l’application."
            ),
            paragraph(
                "Groq fournit l’accès au modèle distant. La configuration locale utilise qwen/qwen3.8-27b ; le nom est fourni par LLM_MODEL et peut être changé. Nous n’avons pas entraîné ce modèle. L’application l’utilise en inférence. Ollama possède également un provider implémenté ; son fonctionnement réel n’a pas été validé dans l’environnement décrit."
            ),
            paragraph(
                "Les journaux conservent décisions synthétiques, actions et preuves. Ils ne demandent pas au modèle d’exposer son raisonnement interne privé. Les commentaires et README du dépôt sont traités comme des données non fiables et ne doivent pas modifier les autorisations des agents."
            ),
        ),
        section(
            "Tree-sitter AST et Fissix ont des rôles différents",
            paragraph(
                "Tree-sitter construit un arbre syntaxique du code source [R1]. Le parcours de cet arbre permet de reconnaître une définition de fonction, un import ou une instruction print et de retrouver sa position. Une chaîne contenant le mot print n’est donc pas automatiquement interprétée comme une ancienne instruction print."
            ),
            paragraph(
                "L’AST Python fournit aussi une structure du programme, mais l’AST de Python 3 rejette certaines syntaxes Python 2. L’implémentation complète Tree-sitter avec AST lorsque le source est compatible, notamment pour vérifier la syntaxe de la cible et calculer des métriques Radon."
            ),
            paragraph(
                "Fissix réalise des réécritures connues : print, xrange, certaines exceptions ou certains imports renommés. Le transformateur privilégie ces règles pour les cas mécaniques couverts. Le LLM intervient pour la planification et pour des transformations ou réparations qui demandent davantage de contexte."
            ),
            table(
                ["Composant", "Question traitée", "Limite à connaître"],
                [
                    [
                        "Tree-sitter",
                        "Quelle structure et quelles constructions trouve-t-on dans ce fichier ?",
                        "Un arbre syntaxique ne prouve pas le comportement métier.",
                    ],
                    [
                        "AST Python",
                        "Le code est-il syntaxiquement analysable par la version cible ?",
                        "Une syntaxe acceptée peut conserver une erreur de comportement.",
                    ],
                    [
                        "Fissix",
                        "Quelle conversion connue peut-on appliquer ?",
                        "Les règles mécaniques ne résolvent pas toutes les différences entre versions.",
                    ],
                    [
                        "LLM",
                        "Quel plan ou quelle réparation proposer selon le contexte ?",
                        "La proposition doit être validée ; elle peut être erronée.",
                    ],
                    [
                        "Tests",
                        "Les comportements couverts satisfont-ils encore leurs attentes ?",
                        "Ils ne couvrent pas forcément tous les cas possibles.",
                    ],
                ],
            ),
        ),
        section(
            "LangGraph orchestre les étapes et les retours",
            paragraph(
                "Un graphe est composé de nœuds et de transitions. Ici, les nœuds représentent l’analyse, la baseline, la planification, l’approbation, la transformation et la vérification. Une transition conditionnelle choisit la suite à partir du verdict et des limites disponibles."
            ),
            paragraph(
                "Après un succès vérifié, la tâche est enregistrée puis le moteur sélectionne la suivante. Après un échec réparable, le transformateur reçoit un feedback. Une dépendance ou une stratégie inadéquate peut demander un nouveau plan. Lorsque la limite est atteinte, le checkpoint de la tâche est restauré et une intervention humaine est requise."
            ),
            paragraph(
                "LangGraph permet aussi d’interrompre un parcours et d’enregistrer son état en attendant une décision humaine [R2]. Le même identifiant de migration est utilisé pour retrouver le thread du graphe lors de la reprise."
            ),
            paragraph(
                "Les limites comprennent le nombre de tentatives par tâche, le nombre de tours de demande d’outils, le budget de tokens, la durée et la détection d’erreurs répétées. Ces garde-fous empêchent une correction de se poursuivre indéfiniment."
            ),
            callout(
                "À l’oral : LangGraph choisit quand les rôles et outils travaillent. Le LLM propose des décisions ou des patches ; les règles du graphe décident si le parcours continue, revient en arrière ou attend l’utilisateur."
            ),
            paragraph(
                "La pause et l’annulation sont coopératives aux frontières des nœuds. Les checkpoints du graphe et les fichiers Git ne forment pas une transaction distribuée. Une extinction brutale au milieu d’un outil demande donc une vérification du workspace avant une reprise critique."
            ),
        ),
        section(
            "L’état partagé la mémoire et les checkpoints",
            paragraph(
                "MigrationState est le dossier de travail commun d’une migration. Il contient notamment son identifiant, le chemin de la copie, l’analyse, la baseline, le plan, la tâche en cours, les tests, les erreurs, les diffs, les tokens et les checkpoints."
            ),
            paragraph(
                "Les agents n’ont pas besoin de s’envoyer des messages libres entre eux. Le planificateur lit le rapport de l’analyste ; le transformateur lit le plan ; le vérificateur lit les résultats. Un retour de vérification devient une information disponible pour la tentative suivante."
            ),
            paragraph(
                "La mémoire persistante stocke les décisions et des patches échoués dans la base. Lors d’une réparation, le modèle reçoit ces informations afin de disposer du contexte des essais précédents. Cette mémoire est liée à la migration ; elle ne constitue pas un apprentissage des poids du modèle."
            ),
            table(
                ["Mécanisme", "Ce qu’il conserve", "Utilité"],
                [
                    [
                        "État LangGraph",
                        "Contexte et progression du parcours",
                        "Reprendre une étape ou attendre une approbation.",
                    ],
                    [
                        "Mémoire SQL",
                        "Décisions, erreurs et traces de migration",
                        "Retrouver les preuves et alimenter une nouvelle décision.",
                    ],
                    [
                        "Checkpoint Git",
                        "État des fichiers dans la copie de travail",
                        "Restaurer les fichiers après un échec.",
                    ],
                ],
            ),
            paragraph(
                "Il faut distinguer ces mécanismes : retrouver la position du graphe et restaurer les fichiers sont deux opérations différentes. Les traces rendent cette différence visible et permettent une intervention humaine lorsque nécessaire."
            ),
        ),
        section(
            "L’architecture de l’application et le trajet d’un clic",
            paragraph(
                "Le frontend React présente les formulaires, plans, événements et résultats. FastAPI reçoit les requêtes HTTP. Le service applique les règles métier ; le repository centralise l’accès SQLAlchemy à la base. Les schémas Pydantic valident les données échangées."
            ),
            code("""Navigateur React
    → API FastAPI
    → service et repository
    → job enregistré dans la base
    → worker dédié
    → graphe LangGraph, agents et outils
    → résultats et événements persistés
    → affichage dans le navigateur"""),
            paragraph(
                "Lorsque l’utilisateur clique sur lancer, l’API enregistre un job. Le worker est un autre processus qui réclame ce job et réalise le travail long. Cela évite de faire dépendre tout le traitement d’une seule requête du navigateur."
            ),
            paragraph(
                "La base locale utilisée est SQLite. PostgreSQL est prévu dans Docker Compose, mais n’a pas été validé sur cet hôte. Les détails de migration sont en grande partie conservés dans des états JSON et des événements ; la normalisation exhaustive du modèle relationnel reste une évolution."
            ),
            paragraph(
                "Monaco affiche les différences entre deux versions de code. React Flow affiche le graphe agentique. Recharts affiche les mesures disponibles. Le moteur de migration est exécuté côté backend. L’interface lit actuellement les événements par polling ; un endpoint SSE est également exposé."
            ),
        ),
        section(
            "La validation avant et après une transformation",
            paragraph(
                "Une baseline est une référence mesurée avant modification. Pour une migration Python 2.7 vers Python 3, le runner doit d’abord exécuter les tests dans l’environnement Python 2.7, puis exécuter les tests dans l’environnement Python 3 après transformation."
            ),
            paragraph(
                "Le moteur compare la présence d’une baseline réussie, le verdict cible et l’inventaire des tests. Une diminution du nombre de tests ou une augmentation des tests ignorés empêche de conclure simplement à un succès. Les fichiers de tests sont protégés contre les patches afin d’éviter de masquer une erreur en affaiblissant les attentes."
            ),
            table(
                ["Verdict", "Interprétation"],
                [
                    [
                        "PASSED",
                        "Les vérifications prévues réussissent avec une baseline concordante ; la portée reste celle des tests.",
                    ],
                    ["FAILED", "Des tests ou vérifications échouent après transformation."],
                    ["BLOCKED", "Une ressource nécessaire, par exemple la sandbox, est indisponible."],
                    ["INCONCLUSIVE", "Les preuves disponibles ne suffisent pas pour conclure."],
                    ["HUMAN_REVIEW_REQUIRED", "Le parcours nécessite une intervention humaine."],
                ],
            ),
            callout(
                "Un résultat PASSED n’est pas une preuve absolue d’équivalence fonctionnelle. Il indique que les comportements couverts par les vérifications retenues satisfont leurs attentes."
            ),
            paragraph(
                "Le runner local exécute unittest avec les interpréteurs Python 2.7 et Python 3 installés, uniquement sur les fixtures auditées et leurs variantes approuvées. Il n’utilise aucune image Docker. Les images concernent seulement le DockerRunner optionnel, non testé sur ce poste. La génération de nouveaux tests de caractérisation, la couverture des projets et l’installation automatique des dépendances restent hors validation."
            ),
        ),
        section(
            "L’isolation et les règles de sécurité",
            paragraph(
                "Un dépôt importé peut contenir du code dangereux, des fichiers trop volumineux ou des instructions trompeuses dans un README. Le moteur doit examiner ce contenu sans lui donner les mêmes droits qu’à l’opérateur du projet."
            ),
            paragraph(
                "Les archives sont limitées en taille et en nombre d’entrées. Les chemins sont vérifiés, les liens et métadonnées Git sont refusés, y compris les variantes de casse comme .Git sous Windows. Le dépôt original reste distinct de la copie migrée."
            ),
            paragraph(
                "Les commandes Git et Docker sont construites avec des listes d’arguments contrôlés, sans shell arbitraire fourni par le modèle. Les patches doivent cibler les fichiers autorisés, avec un contexte de remplacement unique. La syntaxe des changements est vérifiée avant leur écriture."
            ),
            paragraph(
                "La sandbox Docker est configurée avec réseau désactivé, utilisateur non privilégié, workspace en lecture seule et limites de CPU, mémoire, processus, temps et sortie. Elle ne reçoit ni clé Groq ni socket Docker. Le worker Compose qui contrôle Docker est, lui, une infrastructure de confiance privilégiée."
            ),
            callout(
                "Docker reste absent de l’environnement vérifié : la politique de lancement est codée et testée avec doublures, mais son isolation effective n’a pas été éprouvée ici. Sans Docker, le runner retourne BLOCKED et n’exécute pas le dépôt sur l’hôte."
            ),
        ),
        section(
            "Les résultats vérifiés et leur portée",
            table(
                ["Preuve", "Résultat disponible", "Ce que cela établit"],
                [
                    [
                        "Tests backend",
                        f"{summary['backend']['passed']} réussis ; relance réussie le 3 décembre",
                        "Les comportements couverts du produit passent la suite pytest.",
                    ],
                    [
                        "Couverture enregistrée",
                        coverage + " % de lignes, hors workers",
                        "Part du périmètre de code exercée par la suite mesurée ; pas un taux de migration.",
                    ],
                    [
                        "Tests frontend",
                        "6 réussis ; relance réussie le 3 décembre",
                        "Les états d’interface et interactions couverts sont vérifiés.",
                    ],
                    [
                        "Tests navigateur",
                        "3 réussis lors de la livraison initiale",
                        "Navigation, import réel et composant Monaco vérifiés dans Chromium.",
                    ],
                    [
                        "Groq réel",
                        "Connexion, analyse et planification exécutées",
                        "Un modèle distant a produit des décisions et deux tâches, en attente d’approbation.",
                    ],
                    [
                        "Baseline du parcours Groq",
                        "BLOCKED",
                        "Aucune non-régression complète n’a été démontrée pour cette migration.",
                    ],
                    [
                        "Observations statiques",
                        "10 observations sur 5 fixtures",
                        "Parsing et conversions syntaxiques mesurés, sans tests de dépôts exécutés.",
                    ],
                ],
            ),
            paragraph(
                "Les tests de contrôle du graphe utilisent MockLLMProvider et ControlledSandbox. Les patches et restaurations de fichiers sont réels, mais certaines réponses du modèle et certains verdicts sont choisis à l’avance pour exercer des branches précises. C’est une méthode de test du logiciel, distincte d’un résultat de migration obtenue avec un modèle et une sandbox réels."
            ),
            paragraph(
                "Les cinq fixtures couvrent le calcul, les produits, les fichiers, les imports et la sémantique. Bottle, Click et Requests ont été téléchargés à des commits historiques précis avec leurs licences conservées. Leur code n’a pas été exécuté pour établir des résultats de migration."
            ),
            paragraph(
                "Dans le parcours Groq enregistré, l’analyste et le planificateur ont fonctionné avec le modèle distant. Le statut final est awaiting_approval et le plan contient deux tâches. Cela ne valide pas encore le parcours de transformation et de vérification avec ce modèle."
            ),
        ),
        section(
            "La question scientifique et les expériences à réaliser",
            paragraph(
                "La question de recherche est : dans quelle mesure des rôles spécialisés, des outils, une mémoire et une boucle de feedback améliorent-ils la fiabilité d’une migration par rapport à un appel LLM seul ? Il s’agit d’une hypothèse à mesurer, pas d’une conclusion fournie par l’architecture."
            ),
            table(
                ["Configuration", "Comparaison recherchée"],
                [
                    ["A", "Un appel de transformation LLM, sans collaboration des quatre rôles."],
                    ["B", "Rôles spécialisés avec correction automatique désactivée."],
                    ["C", "Architecture avec outils, mémoire, feedback et corrections."],
                    ["D", "Ablation de Tree-sitter pour examiner son apport."],
                ],
            ),
            paragraph(
                "Ces configurations sont présentes dans le code, mais le protocole complet reste à vérifier et à exécuter. Une comparaison exige les mêmes projets, objectifs, modèle et budgets, des répétitions quand possible et la conservation des échecs et blocages."
            ),
            paragraph(
                "Les métriques envisagées comprennent les régressions, les tâches réussies, les corrections, les tentatives, le temps actif et les tokens. La couverture des tests de dépôts n’est pas encore mesurée dans la sandbox. Un coût monétaire ne doit être annoncé qu’avec des tarifs et consommations vérifiés."
            ),
            paragraph(
                "Les observations statiques actuelles ne suffisent pas à évaluer ces configurations. La condition AST-only ne possède pas un détecteur de patterns legacy équivalent à celui du parcours Tree-sitter. Un nombre différent de problèmes signalés peut donc venir de cette différence d’implémentation, en plus de la compatibilité syntaxique. On ne peut pas en déduire une supériorité générale du parseur."
            ),
            paragraph(
                "ReAct étudie l’articulation entre décisions et actions [R3]. Reflexion étudie l’utilisation de feedback et de mémoire textuelle [R4]. SWE-agent examine l’importance des interfaces d’outils pour des tâches de génie logiciel [R5]. Ces travaux donnent un contexte scientifique ; leurs résultats ne sont pas des résultats de LegacyPilot."
            ),
        ),
        section(
            "Les limites et les prochaines validations",
            paragraph(
                "Le périmètre réellement implémenté concerne Python. Le projet ne revendique pas un support testé de JavaScript, Java, PHP ou C#. Les refactorisations générales, la déduplication et l’ajout automatique de types restent à développer."
            ),
            paragraph(
                "La priorité est de disposer de Docker, construire les images de tests, créer une nouvelle migration et obtenir une baseline avant transformation. Il faut ensuite exécuter le scénario semantics avec un modèle réel, observer ses résultats et conserver les événements, tests et diffs."
            ),
            paragraph(
                "Une démonstration peut se terminer par une réparation réussie, un quota atteint, une demande humaine ou un rollback. L’issue doit être celle de l’exécution réelle. Avant la soutenance, répéter le scénario complet permet d’identifier les contraintes de modèle, d’images et de budget."
            ),
            paragraph(
                "Les étapes suivantes sont la vérification PostgreSQL/Compose, les expériences comparatives, l’enrichissement des runners et des tests de caractérisation, puis une meilleure isolation multi-utilisateur. L’application actuelle est prévue pour un opérateur local."
            ),
        ),
        section(
            "Le parcours pratique pour découvrir l’application",
            paragraph(
                "Les dépendances et la configuration Groq sont déjà présentes dans le dossier de travail. Ne pas remplacer le fichier .env existant. Depuis la racine %PROJECT_ROOT%, ouvrir trois terminaux PowerShell."
            ),
            code("""# Terminal 1 : API
Set-Location -LiteralPath '%PROJECT_ROOT%'
$env:PYTHONPATH = '%PROJECT_ROOT%\\backend'
.\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"""),
            code("""# Terminal 2 : worker
Set-Location -LiteralPath '%PROJECT_ROOT%'
$env:PYTHONPATH = '%PROJECT_ROOT%\\backend'
.\\.venv\\Scripts\\python.exe -m app.workers.worker"""),
            code("""# Terminal 3 : interface
Set-Location -LiteralPath '%PROJECT_ROOT%\\frontend'
npm.cmd run dev"""),
            paragraph(
                "Ouvrir http://127.0.0.1:5173. Importer deliverables/fixtures/calculator.zip et consulter successivement Analyse, Plan, Agents, Diff, Vérification et Rapport. Sans Docker, lire le statut bloqué comme une limitation d’exécution et non comme un succès."
            ),
            paragraph(
                "Après disponibilité de Docker, construire les images avec les commandes du README, redémarrer les services et créer une nouvelle migration. Le plan Groq déjà enregistré possède une baseline bloquée et ne constitue pas une nouvelle mesure de référence."
            ),
            code("""# Tests du produit, depuis la racine
.\\.venv\\Scripts\\python.exe -m pytest -q

# Tests de l’interface, depuis frontend
npm.cmd test -- --pool=threads"""),
        ),
        section(
            "Une présentation orale courte et honnête",
            paragraph(
                "Proposition d’introduction : « Notre projet accompagne la migration d’anciens programmes Python. Le risque principal est de changer un comportement métier sans s’en apercevoir. Nous organisons le travail en quatre rôles : analyser, planifier, transformer et vérifier. Le système conserve un état, demande une approbation du plan et utilise le feedback des tests pour guider les réparations. »"
            ),
            paragraph(
                "Poursuivre par l’exemple 5 / 2. Expliquer ensuite les rôles de Tree-sitter, de Fissix et de LangGraph. Montrer un plan et un journal réel dans l’interface. Lire les verdicts et les traces avant de présenter un résultat comme validé."
            ),
            paragraph(
                "Formulation des résultats : « La suite backend contient 103 tests réussis et l’interface possède six tests réussis. L’analyse et la planification ont été exécutées avec Groq. La migration complète dans Docker et l’étude comparative restent à valider. Les tests contrôlés du moteur et les mesures statiques sont des preuves distinctes. »"
            ),
            table(
                ["Temps", "Contenu"],
                [
                    ["0 à 1 minute", "Contexte, besoin métier et objectif."],
                    ["1 à 3 minutes", "Exemple de régression et quatre agents."],
                    ["3 à 5 minutes", "Architecture, outils, mémoire et orchestration."],
                    [
                        "5 à 8 minutes",
                        "Démonstration répétée à l’avance ou parcours partiel explicitement annoncé.",
                    ],
                    ["8 à 10 minutes", "Preuves, limites et prochaines validations."],
                ],
            ),
            paragraph(
                "Les deux membres doivent pouvoir expliquer le parcours entier. Une répartition possible donne le contexte, l’architecture et les premiers agents à Aymane, puis la vérification, la démonstration et l’évaluation à Oumaima. Les questions techniques ne suivent pas nécessairement cette répartition."
            ),
        ),
        section(
            "Les références et les fichiers à ouvrir",
            table(
                ["Référence", "Source vérifiable"],
                [
                    [
                        "R1",
                        "Tree-sitter, documentation officielle : https://tree-sitter.github.io/tree-sitter/",
                    ],
                    [
                        "R2",
                        "LangGraph, Interrupts : https://docs.langchain.com/oss/python/langgraph/interrupts",
                    ],
                    [
                        "R3",
                        "Yao et al., ReAct: Synergizing Reasoning and Acting in Language Models. https://arxiv.org/abs/2210.03629",
                    ],
                    [
                        "R4",
                        "Shinn et al., Reflexion: Language Agents with Verbal Reinforcement Learning. https://arxiv.org/abs/2303.11366",
                    ],
                    [
                        "R5",
                        "Yang et al., SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering. https://arxiv.org/abs/2405.15793",
                    ],
                ],
            ),
            paragraph(
                "Références consultées le 3 décembre 2026. Les descriptions des composants du projet proviennent du code et des preuves locales. Aucune valeur de benchmark publiée dans ces articles n’est attribuée à LegacyPilot."
            ),
            table(
                ["Fichier", "Ce qu’il permet de comprendre"],
                [
                    [
                        "backend/app/workflows/migration_graph.py",
                        "Nœuds, transitions, approbation, correction et rollback.",
                    ],
                    ["backend/app/agents/", "Rôles, outils autorisés et traitement des décisions."],
                    ["backend/app/tools/tree_sitter_tools.py", "Extraction syntaxique et risques détectés."],
                    [
                        "backend/app/tools/patch_tools.py",
                        "Conversions Fissix et validation des modifications.",
                    ],
                    [
                        "backend/app/tools/sandbox_tools.py",
                        "Politique de test Docker et comparaison à la baseline.",
                    ],
                    ["backend/tests/test_workflow.py", "Scénarios contrôlés de feedback et de restauration."],
                    [
                        "reports/groq-agent-smoke.json",
                        "Preuve du parcours réel d’analyse et de planification Groq.",
                    ],
                    ["reports/verification-summary.json", "Synthèse des vérifications enregistrées."],
                    ["QUESTIONS_SOUTENANCE.md", "Cinquante questions techniques avec réponses."],
                ],
            ),
        ),
    ]
    mastery = [
        (
            "Le problème métier",
            "Expliquer ce qu’un logiciel legacy apporte encore et pourquoi une migration peut changer ses résultats.",
            "Moderniser un programme ancien tout en contrôlant les comportements couverts.",
            "Présenter une fonction métier en deux phrases.",
        ),
        (
            "La régression",
            "Calculer 5 / 2 sous Python 2 et Python 3 dans le cas d’entiers.",
            "Un comportement attendu cesse d’être respecté après modification.",
            "Expliquer pourquoi // est adapté à la fixture, mais pas à tous les calculs.",
        ),
        (
            "Les quatre agents",
            "Nommer les quatre rôles et donner la sortie de chacun.",
            "L’analyste décrit, le planificateur organise, le transformateur modifie, le vérificateur contrôle.",
            "Dessiner leurs échanges sans regarder le rapport.",
        ),
        (
            "Le rôle du LLM",
            "Séparer propositions du modèle et règles exécutées par l’application.",
            "Le LLM propose ; les contrats, permissions, tests et transitions encadrent l’exécution.",
            "Dire que nous utilisons un modèle existant sans l’entraîner.",
        ),
        (
            "Tree-sitter AST et Fissix",
            "Expliquer pourquoi trois outils interviennent sur le même code.",
            "Tree-sitter extrait la structure, AST contrôle la syntaxe compatible et Fissix applique des conversions connues.",
            "Montrer une instruction print et une chaîne contenant le mot print.",
        ),
        (
            "LangGraph et le feedback",
            "Suivre le chemin après un test échoué et après une limite atteinte.",
            "Le graphe retourne vers une correction, un nouveau plan ou un rollback selon les conditions.",
            "Repérer add_conditional_edges et interrupt dans le code.",
        ),
        (
            "La baseline et les verdicts",
            "Distinguer référence avant modification, tests après et absence de preuve.",
            "Sans baseline exécutable, on ne conclut pas à une non-régression complète.",
            "Expliquer PASSED, FAILED, BLOCKED, INCONCLUSIVE et HUMAN_REVIEW_REQUIRED.",
        ),
        (
            "L’état et la mémoire",
            "Distinguer mémoire d’une migration et entraînement des poids du modèle.",
            "La mémoire conserve les décisions et échecs pour alimenter les prochains appels.",
            "Nommer cinq champs de MigrationState.",
        ),
        (
            "Le rollback",
            "Distinguer checkpoint du graphe et checkpoint des fichiers.",
            "Git restaure les fichiers de la copie ; le checkpoint LangGraph conserve la position du parcours.",
            "Retrouver le test qui restaure effectivement un fichier.",
        ),
        (
            "Le worker et la base",
            "Suivre un clic du navigateur jusqu’au worker et au retour des événements.",
            "L’API enregistre un job ; le worker traite la tâche longue ; les résultats restent en base.",
            "Expliquer que SQLite est utilisé localement et PostgreSQL reste à vérifier.",
        ),
        (
            "Les runners et la confiance",
            "Expliquer quels codes peuvent s’exécuter localement et pourquoi ce mode n’est pas une isolation.",
            "Le local n’exécute que des fixtures auditées. Les dépôts inconnus restent bloqués. subprocess et venv ne sont pas une isolation Docker ; le distant reste non opérationnel.",
            "Nommer les quatre runners, deux contrôles de confiance et une limite du mode local.",
        ),
        (
            "Les preuves scientifiques",
            "Séparer tests du produit, parcours réel Groq et expériences de migration.",
            f"{summary['backend']['passed']} tests du produit ne prouvent pas une supériorité scientifique. Le pilote a réussi ; les comparaisons A/B/C/D/E sont descriptives et gardent leurs blocages.",
            "Présenter les nombres vérifiés avec leur périmètre et les validations restantes.",
        ),
    ]
    memo = [
        section(
            "Les huit notions à maîtriser en premier",
            paragraph(
                "Commencer par les points 1 à 8 ci-dessous. Pour chaque point, produire une explication avec ses propres mots, puis réaliser l’exercice. Les points 9 à 12 complètent la préparation technique."
            ),
            *[
                paragraph(f"{i}. {title} : {goal}")
                for i, (title, goal, answer, exercise) in enumerate(mastery[:8], 1)
            ],
            callout(
                "La priorité est de comprendre le cas 5 / 2, les quatre rôles, la baseline et le retour de vérification. Ces éléments permettent de reconstruire le reste du projet."
            ),
        ),
        section(
            "Les réponses courtes et les exercices",
            *[
                block
                for i, (title, goal, answer, exercise) in enumerate(mastery, 1)
                for block in [
                    {"kind": "subheading", "text": f"{i}. {title}"},
                    paragraph("Réponse courte : " + answer),
                    paragraph("Je maîtrise ce point quand je peux : " + exercise),
                ]
            ],
        ),
        section(
            "Une progression de révision en quatre séances",
            bullets(
                "Séance 1 : lire les deux premiers chapitres du rapport, expliquer legacy, migration et régression, puis refaire l’exemple de division.",
                "Séance 2 : dessiner les quatre agents, la baseline et l’approbation ; expliquer Tree-sitter, Fissix et LangGraph.",
                "Séance 3 : parcourir l’interface, lancer les tests du produit et lire un scénario de feedback dans test_workflow.py.",
                "Séance 4 : présenter le projet en trois minutes sans notes, puis faire répondre l’autre membre aux questions de preuve, sécurité et limites.",
            ),
            paragraph(
                "À chaque séance, commencer par redire ce qui est déjà compris avant de lire. Lorsqu’un terme reste flou, revenir au glossaire et chercher un exemple dans la fixture. Apprendre les phrases d’une diapositive sans pouvoir expliquer leur lien ne suffit pas pour répondre aux questions."
            ),
        ),
        section(
            "Un discours de départ à reformuler",
            paragraph(
                "« LegacyPilot AI accompagne la migration de programmes Python anciens. Le problème est qu’un changement de version peut modifier les résultats métier. Notre architecture distingue quatre rôles : comprendre le projet, organiser les tâches, modifier le code et vérifier les résultats. LangGraph gère les étapes et les retours, Tree-sitter analyse la structure et les tests fournissent des preuves sur les comportements couverts. Le système conserve une mémoire de la migration et utilise des checkpoints Git. L’analyse et la planification avec Groq ont fonctionné ; la validation complète dans Docker et les expériences comparatives restent à terminer. »"
            ),
            paragraph(
                "Réécrire ce discours en utilisant son propre exemple. Pouvoir montrer un fichier, une tâche, un test et un verdict vaut davantage qu’une récitation de la liste des technologies."
            ),
        ),
        section(
            "Les affirmations à garder exactes devant le jury",
            table(
                ["Sujet", "Formulation exacte"],
                [
                    ["Modèle", "Nous utilisons un LLM existant ; nous ne l’avons pas entraîné."],
                    [
                        "Rôles",
                        "Quatre rôles spécialisés peuvent utiliser le même modèle et suivre le graphe séquentiellement.",
                    ],
                    [
                        "Tests",
                        "La suite du produit passe ; certains scénarios utilisent des doublures contrôlées.",
                    ],
                    [
                        "Couverture",
                        coverage
                        + " % des lignes du périmètre mesuré, hors workers ; pas un taux de réussite de migrations.",
                    ],
                    [
                        "Groq",
                        "Analyse et planification réellement exécutées ; deux tâches attendent une approbation.",
                    ],
                    ["Non-régression", "La baseline du parcours existant est bloquée sans Docker."],
                    [
                        "Recherche",
                        "Dix observations statiques ; aucune conclusion complète sur les configurations A/B/C/D.",
                    ],
                    [
                        "Périmètre",
                        "Python est implémenté ; les autres langages sont des extensions envisagées.",
                    ],
                ],
            ),
        ),
    ]
    return teaching_sections(report, memo, summary)


def setup_fonts():
    fonts = Path(matplotlib.get_data_path()) / "fonts/ttf"
    for name, filename in [
        ("LPBody", "DejaVuSans.ttf"),
        ("LPBold", "DejaVuSans-Bold.ttf"),
        ("LPMono", "DejaVuSansMono.ttf"),
    ]:
        pdfmetrics.registerFont(TTFont(name, str(fonts / filename)))
    pdfmetrics.registerFontFamily(
        "LPBody", normal="LPBody", bold="LPBold", italic="LPBody", boldItalic="LPBold"
    )


class ReportTemplate(BaseDocTemplate):
    def __init__(self, path, title):
        super().__init__(
            str(path),
            pagesize=(21 * cm, 29.7 * cm),
            leftMargin=1.9 * cm,
            rightMargin=1.9 * cm,
            topMargin=2 * cm,
            bottomMargin=1.8 * cm,
            title=title,
            author="Agentic Minds",
        )
        self.document_title = title
        self.page_count = 0
        frame = Frame(
            self.leftMargin,
            self.bottomMargin,
            self.width,
            self.height,
            id="normal",
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
        )
        self.addPageTemplates(PageTemplate(id="normal", frames=frame, onPage=self.decorate))

    def decorate(self, canvas, doc):
        self.page_count = max(self.page_count, doc.page)
        canvas.saveState()
        canvas.setFont("LPBody", 8)
        canvas.setFillColor(colors.HexColor("#666d82"))
        canvas.drawString(self.leftMargin, 1.05 * cm, "LegacyPilot AI  •  Agentic Minds")
        canvas.drawRightString(21 * cm - self.rightMargin, 1.05 * cm, str(doc.page))
        canvas.restoreState()

    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and flowable.style.name == "Chapter":
            name = flowable.getPlainText()
            key = "section-" + str(self.seq.nextf("chapter"))
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(name, key, level=0)
            self.notify("TOCEntry", (0, name, self.page, key))


def pdf_styles():
    styles = {}
    styles["body"] = ParagraphStyle(
        "Body",
        fontName="LPBody",
        fontSize=10.3,
        leading=15.6,
        spaceAfter=10,
        textColor=colors.HexColor("#22283b"),
        splitLongWords=True,
    )
    styles["title"] = ParagraphStyle(
        "CoverTitle",
        parent=styles["body"],
        fontName="LPBold",
        fontSize=29,
        leading=36,
        spaceAfter=21,
        textColor=colors.HexColor("#3f3380"),
    )
    styles["subtitle"] = ParagraphStyle(
        "CoverSubtitle", parent=styles["body"], fontSize=14, leading=21, spaceAfter=20
    )
    styles["chapter"] = ParagraphStyle(
        "Chapter", parent=styles["body"], fontName="LPBold", fontSize=19, leading=25, spaceAfter=18
    )
    styles["subheading"] = ParagraphStyle(
        "Subheading",
        parent=styles["body"],
        fontName="LPBold",
        fontSize=12,
        leading=17,
        spaceBefore=12,
        spaceAfter=7,
        keepWithNext=True,
    )
    styles["caption"] = ParagraphStyle(
        "Caption", parent=styles["body"], fontSize=8.5, leading=12, textColor=colors.HexColor("#666d82")
    )
    styles["cell"] = ParagraphStyle(
        "Cell", parent=styles["body"], fontSize=8.6, leading=11.8, spaceAfter=0, splitLongWords=False
    )
    styles["header"] = ParagraphStyle(
        "HeaderCell", parent=styles["cell"], fontName="LPBold", textColor=colors.white
    )
    styles["code"] = ParagraphStyle(
        "Code",
        fontName="LPMono",
        fontSize=8,
        leading=11,
        spaceBefore=6,
        spaceAfter=14,
        backColor=colors.HexColor("#f1f3f8"),
        borderPadding=9,
    )
    styles["callout"] = ParagraphStyle(
        "Callout",
        parent=styles["body"],
        fontName="LPBold",
        fontSize=10,
        leading=15,
        backColor=colors.HexColor("#eef0ff"),
        borderPadding=11,
        spaceBefore=7,
        spaceAfter=17,
    )
    styles["toc"] = ParagraphStyle(
        "TocItem",
        parent=styles["body"],
        fontSize=10,
        leading=15,
        spaceBefore=5,
        leftIndent=0,
        firstLineIndent=0,
    )
    return styles


def pdf_body(sections, styles, compact=False):
    blocks = []
    for index, chapter in enumerate(sections, 1):
        blocks.extend(
            [
                Spacer(1, 12) if compact else PageBreak(),
                Paragraph(
                    escape(f"{index}. {chapter['title']}"),
                    styles["subheading"] if compact else styles["chapter"],
                ),
            ]
        )
        for block in chapter["blocks"]:
            kind = block["kind"]
            if kind in {"paragraph", "callout", "subheading"}:
                blocks.append(Paragraph(escape(block["text"]), styles[{"paragraph": "body"}.get(kind, kind)]))
            elif kind == "code":
                lines = []
                for line in block["text"].splitlines():
                    lines.extend(
                        textwrap.wrap(line, width=88, replace_whitespace=False, drop_whitespace=False) or [""]
                    )
                blocks.append(Preformatted("\n".join(lines), styles["code"]))
            elif kind == "bullets":
                for number, item in enumerate(block["items"], 1):
                    blocks.append(Paragraph(escape(f"{number}. {item}"), styles["body"]))
            elif kind == "table":
                rows = [
                    [
                        Paragraph(escape(str(value)), styles["header"] if index == 0 else styles["cell"])
                        for value in row
                    ]
                    for index, row in enumerate([block["headers"], *block["rows"]])
                ]
                width = 17.2 * cm
                fractions = {2: [0.43, 0.57], 3: [0.29, 0.28, 0.43], 4: [0.28, 0.30, 0.18, 0.24]}.get(
                    len(block["headers"]), [1 / len(block["headers"])] * len(block["headers"])
                )
                grid = Table(rows, colWidths=[width * f for f in fractions], repeatRows=1, hAlign="LEFT")
                grid.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#51428c")),
                            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#f2f3f9"), colors.white]),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("LEFTPADDING", (0, 0), (-1, -1), 5),
                            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                            ("TOPPADDING", (0, 0), (-1, -1), 5),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                            ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#dce0ec")),
                        ]
                    )
                )
                blocks.extend([grid, Spacer(1, 13)])
            elif kind == "image":
                picture = Image(str(OUT / block["path"]))
                image_width = 17.2 * cm
                image_height = 7.2 * cm
                if block.get("preserve_aspect"):
                    image_height = min(19 * cm, image_width * picture.imageHeight / picture.imageWidth)
                    image_width = image_height * picture.imageWidth / picture.imageHeight
                blocks.extend(
                    [
                        Image(str(OUT / block["path"]), width=image_width, height=image_height),
                        Paragraph(escape(block["caption"]), styles["caption"]),
                        Spacer(1, 12),
                    ]
                )
    return blocks


def build_pdf(filename, title, subtitle, sections, compact=False):
    styles = pdf_styles()
    story = [
        Spacer(1, 3 * cm),
        Paragraph(escape(title), styles["title"]),
        Paragraph(escape(subtitle), styles["subtitle"]),
        Paragraph(
            "Master d’excellence en Intelligence Artificielle<br/>Université Hassan II de Casablanca<br/>Faculté des Sciences Ben M’Sik",
            styles["body"],
        ),
        Spacer(1, 0.7 * cm),
        Paragraph(
            "Aymane EL BADRY et Oumaima EL HABTI<br/>Équipe Agentic Minds<br/>Encadrante : Pr. CHEMLAL Yman",
            styles["body"],
        ),
        Spacer(1, 0.7 * cm),
        Paragraph(DATE, styles["body"]),
        Spacer(1, 0.7 * cm),
        Paragraph(
            "Édition révisée du 11 décembre 2026 : migration réelle sans Docker, analyse des causes et limites explicites. Le rapport académique final est fourni séparément.",
            styles["callout"],
        ),
        PageBreak(),
        Paragraph("Sommaire", styles["chapter"]),
    ]
    if compact:
        story = [
            Paragraph(escape(title), styles["chapter"]),
            Paragraph(escape(subtitle), styles["body"]),
            Paragraph(DATE + " — Agentic Minds", styles["caption"]),
        ]
    else:
        toc = TableOfContents()
        toc.levelStyles = [styles["toc"]]
        toc.dotsMinLevel = 0
        story.append(toc)
    story.extend(pdf_body(sections, styles, compact))
    doc = ReportTemplate(OUT / filename, title)
    doc.multiBuild(story)
    return doc.page_count


def shade_cell(cell, color):
    properties = cell._tc.get_or_add_tcPr()
    shade = OxmlElement("w:shd")
    shade.set(qn("w:fill"), color)
    properties.append(shade)


def build_docx(filename, title, subtitle, sections, compact=False):
    doc = Document()
    page = doc.sections[0]
    page.top_margin = page.bottom_margin = Cm(2)
    page.left_margin = page.right_margin = Cm(2)
    page.page_width, page.page_height = Cm(21), Cm(29.7)
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    normal.paragraph_format.line_spacing = 1.15
    normal.paragraph_format.space_after = Pt(8)
    for name, size in [("Title", 29), ("Heading 1", 20), ("Heading 2", 13)]:
        doc.styles[name].font.name = "Calibri"
        doc.styles[name].font.size = Pt(size)
        doc.styles[name].font.color.rgb = RGBColor.from_string("51428C")
    if not compact:
        for _ in range(3):
            doc.add_paragraph()
    doc.add_heading(title, 0)
    doc.add_paragraph(subtitle, "Subtitle")
    if not compact:
        doc.add_paragraph(
            "Master d’excellence en Intelligence Artificielle\nUniversité Hassan II de Casablanca\nFaculté des Sciences Ben M’Sik"
        )
        doc.add_paragraph(
            "Aymane EL BADRY et Oumaima EL HABTI\nÉquipe Agentic Minds\nEncadrante : Pr. CHEMLAL Yman"
        )
    doc.add_paragraph(DATE)
    if not compact:
        doc.add_paragraph(
            "Édition pédagogique : migration réelle sans Docker, fixtures auditées et résultats mesurés avec leurs limites."
        )
        doc.add_page_break()
        doc.add_heading("Sommaire", 1)
        for index, chapter in enumerate(sections, 1):
            doc.add_paragraph(f"{index}. {chapter['title']}")
    for index, chapter in enumerate(sections, 1):
        if not compact:
            doc.add_page_break()
        doc.add_heading(f"{index}. {chapter['title']}", 1)
        for block in chapter["blocks"]:
            kind = block["kind"]
            if kind == "paragraph":
                doc.add_paragraph(block["text"])
            elif kind == "subheading":
                doc.add_heading(block["text"], 2)
            elif kind == "callout":
                p = doc.add_paragraph()
                p.add_run(block["text"]).bold = True
            elif kind == "code":
                p = doc.add_paragraph()
                run = p.add_run(block["text"])
                run.font.name = "Consolas"
                run.font.size = Pt(9)
                p.paragraph_format.line_spacing = 1
            elif kind == "bullets":
                for item in block["items"]:
                    doc.add_paragraph(item, style="List Bullet")
            elif kind == "table":
                grid = doc.add_table(rows=1, cols=len(block["headers"]))
                grid.style = "Light Shading Accent 1"
                for cell, value in zip(grid.rows[0].cells, block["headers"]):
                    cell.text = value
                    shade_cell(cell, "51428C")
                    for run in cell.paragraphs[0].runs:
                        run.font.color.rgb = RGBColor(255, 255, 255)
                        run.bold = True
                for values in block["rows"]:
                    cells = grid.add_row().cells
                    for cell, value in zip(cells, values):
                        cell.text = str(value)
                for row in grid.rows:
                    props = row._tr.get_or_add_trPr()
                    flag = OxmlElement("w:cantSplit")
                    props.append(flag)
                doc.add_paragraph()
            elif kind == "image":
                doc.add_picture(str(OUT / block["path"]), width=Inches(6.6))
                doc.add_paragraph(block["caption"], "Caption")
    footer = page.footer.paragraphs[0]
    footer.text = "LegacyPilot AI — Agentic Minds   |   "
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)
    doc.core_properties.title = title
    doc.core_properties.author = "Agentic Minds"
    doc.save(OUT / filename)


def main():
    OUT.mkdir(exist_ok=True)
    setup_fonts()
    workflow_figure()
    report, memo = content(evidence())
    sources = {"date": DATE, "report": report, "mastery_sheet": memo}
    (OUT / "rapport_pedagogique_contenu.json").write_text(
        json.dumps(sources, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    report_title = "Comprendre et présenter LegacyPilot AI"
    memo_title = "Les points à maîtriser pour la soutenance"
    report_pages = build_pdf(
        "rapport_pedagogique.pdf",
        report_title,
        "Rapport explicatif avec un exemple suivi et les limites réelles",
        report,
    )
    build_docx(
        "rapport_pedagogique.docx",
        report_title,
        "Rapport explicatif avec un exemple suivi et les limites réelles",
        report,
    )
    memo_pages = build_pdf(
        "points_a_maitriser.pdf",
        memo_title,
        "Douze compétences, réponses courtes et exercices de vérification",
        memo,
        compact=True,
    )
    build_docx(
        "points_a_maitriser.docx",
        memo_title,
        "Douze compétences, réponses courtes et exercices de vérification",
        memo,
        compact=True,
    )
    words = len(re.findall(r"\b\w+\b", json.dumps(sources, ensure_ascii=False)))
    print(
        json.dumps(
            {
                "report_chapters": len(report),
                "report_pages": report_pages,
                "mastery_pages": memo_pages,
                "mastery_points": 12,
                "content_word_tokens": words,
                "output_directory": str(OUT),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
