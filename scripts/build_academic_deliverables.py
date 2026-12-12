"""Generate French academic artifacts from source documents and recorded evidence."""

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape

from docx import Document
from docx.shared import Inches, Pt
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches as SlideInches, Pt as SlidePt
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import inch
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from scripts.local_evidence import academic_sections, academic_slides

out = root / "deliverables"
out.mkdir(exist_ok=True)
suite = ET.parse(root / "reports/backend-tests.xml").getroot()
tests = sum(int(item.get("tests", 0)) for item in suite.findall("testsuite"))
failures = sum(
    int(item.get("failures", 0)) + int(item.get("errors", 0)) for item in suite.findall("testsuite")
)
coverage = json.loads((root / "reports/coverage.json").read_text())["totals"]["percent_covered"]
measurements = json.loads((root / "experiments/static_results.json").read_text())
figures = out / "figures"
screenshots = out / "screenshots"


def read_doc(name):
    return (root / name).read_text(encoding="utf-8").strip()


sections = [
    (
        "Remerciements",
        "Nous remercions Pr. CHEMLAL Yman pour l’encadrement de ce projet et l’équipe pédagogique du Master d’excellence en Intelligence Artificielle. Ce rapport distingue explicitement les fonctionnalités implémentées, les tests contrôlés et les validations impossibles dans l’environnement disponible.",
    ),
    (
        "Résumé et abstract",
        "LegacyPilot AI est une plateforme de migration Python fondée sur quatre rôles, un graphe LangGraph persistant et des outils syntaxiques Tree-sitter. Elle privilégie les transformations incrémentales, les tests de non-régression et le contrôle humain. Le logiciel et les scénarios de contrôle sont testés ; les expériences fonctionnelles complètes restent bloquées par l’absence de Docker et de fournisseur LLM configuré.\n\nAbstract: LegacyPilot AI coordinates four specialized roles for incremental Python migration. Persistent graph state, restricted tools, human approval and executable evidence support traceability. Controlled software tests and static measurements are available; real sandboxed migration experiments remain pending. No functional equivalence or comparative superiority is claimed.",
    ),
    (
        "Introduction générale",
        "Le maintien de logiciels anciens combine une valeur métier importante et des contraintes de technologies obsolètes. Une migration automatique peut réduire l’effort mécanique mais aussi introduire des changements silencieux. Ce projet étudie une architecture capable de transformer, vérifier et revenir en arrière. La contribution livrée est un moteur instrumenté et une application locale ; la validation scientifique de son efficacité est distincte de sa réalisation logicielle.",
    ),
    (
        "Contexte et problématique",
        "Sujet n°26, module Intelligence Artificielle Agentique, Master d’excellence en Intelligence Artificielle, Université Hassan II de Casablanca — Faculté des Sciences Ben M’Sik. Équipe Agentic Minds : Aymane EL BADRY et Oumaima EL HABTI. Encadrante : Pr. CHEMLAL Yman.\n\nLa question de recherche est la suivante : dans quelle mesure l’orchestration de rôles spécialisés avec mémoire et feedback améliore-t-elle la fiabilité d’une migration de code par rapport à un appel LLM unique ? La préservation d’un contrat comme la division entière illustre pourquoi la syntaxe seule ne suffit pas.",
    ),
    (
        "État de l’art du code legacy",
        "La migration Python 2 vers Python 3 comprend des changements syntaxiques mais aussi des différences d’itérateurs, d’encodage et de division. Les outils de réécriture mécanique peuvent traiter des patterns connus ; leurs garanties ne couvrent pas l’ensemble du comportement applicatif. Les tests existants fournissent un oracle partiel, souvent incomplet. La documentation Python rappelle la fin du support de Python 2 ; l’interpréteur source ne doit être exécuté que pour la caractérisation isolée [4].",
    ),
    (
        "Fondements de l’IA agentique",
        "ReAct [1] examine l’interaction entre décisions et actions via des outils. Reflexion [2] étudie l’utilisation du feedback et d’une mémoire textuelle dans les essais successifs. SWE-agent [3] souligne l’importance des interfaces d’outils pour les tâches de génie logiciel. Ces travaux motivent la séparation des responsabilités et la boucle de correction, sans fournir une preuve directe pour LegacyPilot. Le projet enregistre des décisions synthétiques et des observations, sans exposer de raisonnement interne privé.",
    ),
    (
        "LangGraph et Tree-sitter",
        "LangGraph fournit des checkpoints et interruptions permettant de reprendre un thread [5]. Tree-sitter construit des arbres syntaxiques et associe les éléments à des positions dans le source [6]. Le premier orchestre le contrôle ; le second alimente l’analyse des outils. Aucun des deux ne prouve une équivalence fonctionnelle. Les bibliothèques réellement installées et leurs versions figurent dans les fichiers de dépendances épinglés.",
    ),
    ("Analyse des besoins", read_doc("docs/cahier_des_charges.md")),
    ("Conception du système", read_doc("docs/architecture.md")),
    ("Architecture multi-agents", read_doc("docs/agent_design.md")),
    (
        "Gestion des outils et de la mémoire",
        "Les outils sont autorisés par rôle. Les entrées et sorties LLM sont validées par Pydantic. Une décision contenant un outil non autorisé échoue plutôt que d’élargir les capacités du rôle. La mémoire SQL conserve les erreurs et patches échoués ; le transformateur les reçoit au prochain essai. Le state de graphe porte les résultats, budgets, checkpoints et décisions. Les limites évitent qu’une réparation non convergente se poursuive indéfiniment.",
    ),
    (
        "Implémentation",
        "Le backend sépare API, service, repository, modèles, agents, outils et workflows. La file SQL est consommée par un worker distinct. L’interface React utilise TanStack Query, React Router, Monaco, React Flow et Recharts. Les règles déterministes gèrent les verdicts, l’approbation et les chemins de fichiers. Groq et Ollama implémentent une interface de provider commune ; le provider mock est réservé aux tests. Les recettes Docker et PostgreSQL sont fournies mais ne sont pas exécutées sur cet hôte.",
    ),
    (
        "Sécurité",
        "Les ZIP sont limités en taille compressée, décompressée et nombre d’entrées. Les chemins, liens et métadonnées Git sont filtrés. Les patches sont limités aux fichiers approuvés et les tests protégés. Les commandes Git et Docker utilisent des listes d’arguments sans shell. Le code importé n’est jamais exécuté sur l’hôte. La sandbox prévoit réseau coupé, utilisateur non privilégié, montages en lecture seule et limites de ressources. Le worker Compose possède un accès de contrôle Docker et reste un composant privilégié. Les signalements Bandit sont conservés dans reports/bandit.json, avec revue documentée.",
    ),
    ("Présentation de l’application", read_doc("docs/user_guide.md")),
    ("Protocole expérimental", read_doc("docs/evaluation.md")),
    (
        "Résultats",
        f"La dernière suite backend enregistrée contient {tests} tests, {failures} échec/erreur et une couverture globale de {coverage:.2f} %. Les rapports bruts sont fournis. Ces tests utilisent des doublures de provider et de sandbox pour vérifier le contrôle du graphe ; ils ne prouvent pas les performances d’un LLM réel.\n\nLes mesures statiques comportent {len(measurements)} observations sur cinq fixtures et deux conditions de parsing. Trois dépôts publics ont été récupérés à des commits précis avec leurs licences. Aucune exécution fonctionnelle complète A/B/C/D n’a été enregistrée ; les taux de migration réussie, de régression et les coûts de LLM restent inconnus. Les résultats frontend et navigateur sont consignés séparément dans reports/.",
    ),
    (
        "Analyse comparative",
        "Les observations statiques montrent uniquement les effets des règles d’extraction disponibles. L’AST Python 3 échoue sur certaines syntaxes Python 2 alors que Tree-sitter peut les inventorier. Le contraste dépend du corpus et ne mesure pas la précision sans annotation de référence. H1, H2 et H4 restent non évaluées ; H3 ne dispose que d’observations syntaxiques partielles. Aucun test statistique sur l’efficacité des architectures ne serait justifié avec ces données.",
    ),
    (
        "Limites",
        "Absence de Docker, de PostgreSQL et de modèle LLM configuré sur la machine de développement. Le runner actuel couvre unittest, sans installation automatique des dépendances, ni comparaison de couverture. La génération de tests de caractérisation, la modernisation générale des dépendances et le support multi-utilisateur ne sont pas terminés. Les checkpoints de graphe utilisent SQLite ; Git et la base ne constituent pas une transaction distribuée. La pause est coopérative. Les fixtures ne remplacent pas les projets réels.",
    ),
    (
        "Perspectives",
        "Valider Docker et PostgreSQL sur un hôte dédié, exécuter Groq et Ollama avec les mêmes contrats, répéter les expériences A/B/C/D sur les trois sources réelles et élargir le corpus. Ajouter un runner de tests de caractérisation, la couverture en sandbox et une validation des dépendances approuvées. Normaliser davantage la base et remplacer le contrôle Docker local pour une architecture multi-utilisateur. Ajouter un langage seulement après ses fixtures, transformations et baselines vérifiées.",
    ),
    (
        "Conclusion générale",
        "Le projet matérialise une architecture de migration contrôlable : analyse syntaxique, plans structurés, patches ciblés, vérification, mémoire et rollback. Les tests du produit et les mesures statiques sont disponibles et reproductibles. La conclusion scientifique demeure limitée : l’efficacité réelle de la boucle multi-agents doit être évaluée après levée des blocages d’exécution. Cette distinction entre réalisation et preuve évite de confondre une architecture plausible avec un résultat démontré.",
    ),
    (
        "Bibliographie",
        "[1] Yao et al. ReAct: Synergizing Reasoning and Acting in Language Models. ICLR 2023. https://arxiv.org/abs/2210.03629\n[2] Shinn et al. Reflexion: Language Agents with Verbal Reinforcement Learning. 2023. https://arxiv.org/abs/2303.11366\n[3] Yang et al. SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering. 2024. https://arxiv.org/abs/2405.15793\n[4] Python Software Foundation. How to port Python 2 Code to Python 3. https://docs.python.org/3.12/howto/pyporting.html\n[5] LangChain. LangGraph: Persistence et Interrupts. https://docs.langchain.com/oss/python/langgraph/persistence ; https://docs.langchain.com/oss/python/langgraph/interrupts\n[6] Tree-sitter. Python bindings documentation. https://tree-sitter.github.io/py-tree-sitter/\n[7] Groq. Structured Outputs. https://console.groq.com/docs/structured-outputs\n[8] Ollama. Chat API. https://docs.ollama.com/api/chat\nRéférences consultées le 27 novembre 2026 ; résultats des articles non transposés comme résultats de ce projet.",
    ),
    (
        "Annexes",
        "Sources de diagrammes : docs/architecture.md et docs/diagrams.md. API : docs/api.md. Installation : docs/installation.md. Notebook exécuté : notebooks/agentic_migration_evaluation.ipynb. Preuves brutes : reports/ et experiments/. Questions de soutenance : QUESTIONS_SOUTENANCE.md. Les captures intégrées ci-dessous proviennent de l’application réellement lancée et ne représentent pas une migration fonctionnellement validée.",
    ),
]

sections = academic_sections(sections, tests, coverage)
source = "# LegacyPilot AI — Rapport académique\n\nAgentic Minds · Master d’excellence en IA · 10 décembre 2026\n\n"
source += "\n\n".join(f"## {i}. {title}\n\n{body}" for i, (title, body) in enumerate(sections, 1))
(out / "rapport_academique_source.md").write_text(source, encoding="utf-8")

doc = Document()
normal = doc.styles["Normal"]
normal.font.name = "Calibri"
normal.font.size = Pt(11)
doc.add_heading("LegacyPilot AI", 0)
doc.add_paragraph("Agent de migration et modernisation de code legacy", "Subtitle")
doc.add_paragraph(
    "Master d’excellence en Intelligence Artificielle\nUniversité Hassan II de Casablanca\nFaculté des Sciences Ben M’Sik\nModule : Intelligence Artificielle Agentique\nSujet n°26"
)
doc.add_paragraph(
    "Équipe Agentic Minds\nAymane EL BADRY · Oumaima EL HABTI\nEncadrante : Pr. CHEMLAL Yman\n10 décembre 2026"
)
doc.add_paragraph("Édition sans Docker — migration réelle et évaluation descriptive sur fixtures approuvées")
doc.add_page_break()
doc.add_heading("Sommaire", 1)
for index, (title, _) in enumerate(sections, 1):
    doc.add_paragraph(f"{index}. {title}")
for index, (title, body) in enumerate(sections, 1):
    doc.add_heading(f"{index}. {title}", 1)
    in_code = False
    for paragraph in body.split("\n\n"):
        if "```" in paragraph:
            doc.add_paragraph(
                "Source de diagramme Mermaid conservée dans docs/ ; rendu non intégré dans cette édition."
            )
            continue
        doc.add_paragraph(paragraph.replace("# ", "").replace("**", ""))
    if title == "Résultats" and (figures / "static_patterns.png").exists():
        doc.add_picture(str(figures / "static_patterns.png"), width=Inches(6))
    if title == "Résultats" and (figures / "local_outcomes.png").exists():
        doc.add_picture(str(figures / "local_outcomes.png"), width=Inches(6))
for filename in ["dashboard.png", "migration.png", "analysis.png"]:
    if (screenshots / filename).exists():
        doc.add_page_break()
        doc.add_heading("Capture réelle de l’application", 2)
        doc.add_picture(str(screenshots / filename), width=Inches(6))
doc.save(out / "rapport_academique.docx")

styles = getSampleStyleSheet()
from matplotlib import get_data_path

font_directory = Path(get_data_path()) / "fonts/ttf"
pdfmetrics.registerFont(TTFont("LegacySans", str(font_directory / "DejaVuSans.ttf")))
for style in styles.byName.values():
    style.fontName = "LegacySans"
story = [
    Paragraph("LegacyPilot AI", styles["Title"]),
    Spacer(1, 25),
    Paragraph("Agentic Minds — Université Hassan II de Casablanca", styles["Heading2"]),
    Paragraph(
        "Aymane EL BADRY · Oumaima EL HABTI<br/>Encadrante : Pr. CHEMLAL Yman<br/>10 décembre 2026",
        styles["BodyText"],
    ),
    Spacer(1, 30),
    Paragraph(
        "Rapport académique — migration réelle sans Docker, évaluation descriptive et limites explicites",
        styles["BodyText"],
    ),
    PageBreak(),
]
for index, (title, body) in enumerate(sections, 1):
    story.append(Paragraph(escape(f"{index}. {title}"), styles["Heading1"]))
    for paragraph in body.split("\n\n"):
        if "```" in paragraph:
            paragraph = "Diagramme Mermaid : source conservée dans docs/architecture.md."
        # Avoid very long source lines and keep report text distinct from executable diagrams.
        story.extend([Paragraph(escape(paragraph).replace("\n", "<br/>"), styles["BodyText"]), Spacer(1, 8)])
    if title == "Résultats" and (figures / "static_patterns.png").exists():
        story.append(Image(str(figures / "static_patterns.png"), width=6.3 * inch, height=3.15 * inch))
    if title == "Résultats" and (figures / "local_outcomes.png").exists():
        story.append(Image(str(figures / "local_outcomes.png"), width=6.3 * inch, height=3.36 * inch))
for filename in ["dashboard.png", "migration.png", "analysis.png"]:
    if (screenshots / filename).exists():
        from PIL import Image as PILImage

        picture = PILImage.open(screenshots / filename)
        width, height = picture.size
        ratio = min(6.3 * inch / width, 8 * inch / height)
        story.extend(
            [
                PageBreak(),
                Paragraph("Capture réelle — application locale", styles["Heading2"]),
                Image(str(screenshots / filename), width=width * ratio, height=height * ratio),
            ]
        )
SimpleDocTemplate(str(out / "rapport_academique.pdf"), title="LegacyPilot AI", author="Agentic Minds").build(
    story
)

slides = [
    (
        "LegacyPilot AI",
        "Migration Python, orchestrée et vérifiable",
        "Présenter le sujet 26, l’équipe et l’encadrante.",
        None,
    ),
    (
        "Un patrimoine logiciel à préserver",
        "Valeur métier existante\nTechnologies obsolètes et dette\nUn risque de régression à chaque changement",
        "Aymane : partir du problème métier, sans promettre une équivalence absolue.",
        None,
    ),
    (
        "La question de recherche",
        "Les outils, la mémoire et le feedback rendent-ils la migration plus fiable qu’un LLM seul ?",
        "Distinguer question et résultat : elle reste à évaluer sur exécutions réelles.",
        None,
    ),
    (
        "Un périmètre maîtrisé",
        "Python 2.7 → Python 3\nMigrations incrémentales\nApprobation des risques sémantiques",
        "Montrer le contrat de division entière.",
        None,
    ),
    (
        "Le legacy dépasse la syntaxe",
        "Division / et //\nUnicode et bytes\nItérateurs et API renommées",
        "Illustrer 5 / 2 et la nécessité de tests métier.",
        None,
    ),
    (
        "Générer ou agir avec des preuves",
        "Décision structurée\nOutil autorisé\nObservation et correction\nArrêt ou rollback si nécessaire",
        "Relier la démarche à ReAct, sans exposer de raisonnement privé.",
        None,
    ),
    (
        "Architecture de l’application",
        "React → FastAPI → File SQL → Worker\nLangGraph → Outils → Sandbox\nÉtat et événements persistants",
        "Expliquer la séparation API/worker et le stockage.",
        None,
    ),
    (
        "Legacy Analyst",
        "Tree-sitter, AST et inventaire\nRisques associés à des lignes\nAnalyses complémentaires à la demande",
        "Montrer une preuve syntaxique réelle.",
        None,
    ),
    (
        "Migration Planner",
        "Tâches ciblées et dépendances\nCritères d’acceptation\nApprobation humaine persistante",
        "Expliquer les risques et exclusions.",
        None,
    ),
    (
        "Code Transformer",
        "Fissix pour les cas mécaniques\nPatches LLM pour les réparations\nTests protégés et checkpoints Git",
        "Décrire le contexte exact et les écritures bornées.",
        None,
    ),
    (
        "Regression Verifier",
        "Baseline en Python source\nTests en Python cible\nPASSED / FAILED / BLOCKED / INCONCLUSIVE",
        "Oumaima : une compilation ne remplace pas la non-régression.",
        None,
    ),
    (
        "LangGraph : une boucle bornée",
        "Transformer → Vérifier → Corriger\nReplanifier avec validation\nRollback quand la limite est atteinte",
        "Montrer les transitions conditionnelles du code.",
        None,
    ),
    (
        "Tree-sitter : des structures, pas des mots",
        "Définitions, imports et positions\nPython 2 analysable\nComplément AST pour la cible",
        "Expliquer un faux positif évité dans une chaîne.",
        None,
    ),
    (
        "Mémoire et sécurité",
        "Erreurs et patches échoués réutilisés\nContenu du dépôt non fiable\nSandbox sans réseau ni secrets",
        "Le worker privilégié reste séparé des tests.",
        None,
    ),
    (
        "Une interface connectée",
        "Événements réels, plan, diffs et exports",
        "Présenter une capture réelle, sans laisser croire qu’elle prouve une migration réussie.",
        "dashboard.png",
    ),
    (
        "Démonstration reproductible",
        "Importer semantics.zip\nApprouver le risque / → //\nObserver échec, feedback et réparation\nExporter les preuves",
        "Ce scénario nécessite Docker et un modèle ; il reste non validé ici.",
        "migration.png",
    ),
    (
        "Protocole A / B / C / D",
        "A : LLM seul\nB : sans feedback\nC : feedback complet\nD : sans Tree-sitter",
        "Même modèle, corpus, budgets, répétitions et conservation des blocages.",
        None,
    ),
    (
        "Les résultats disponibles",
        f"{tests} tests backend · {coverage:.1f} % de couverture\n10 observations statiques réelles\nAucune expérience fonctionnelle A/B/C/D exécutée",
        "Ne pas confondre couverture du produit et couverture des dépôts migrés.",
        "static_patterns.png",
    ),
    (
        "Limites et étapes suivantes",
        "Docker, PostgreSQL et modèle réel à valider\nTests de caractérisation et couverture sandbox\nExpériences répétées sur dépôts publics",
        "Présenter les critères ouverts de PROJECT_STATUS.md.",
        None,
    ),
    (
        "Une architecture prête à être évaluée",
        "Contrôles implémentés et testés\nPreuves conservées\nEfficacité scientifique encore à mesurer",
        "Conclusion à deux voix ; citer ReAct, Reflexion et SWE-agent et accueillir les questions.",
        None,
    ),
]
slides = academic_slides(slides)
presentation = Presentation()
presentation.slide_width, presentation.slide_height = SlideInches(13.333), SlideInches(7.5)
for index, (title, body, notes, picture) in enumerate(slides):
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = RGBColor.from_string("0D1020")

    def textbox(x, y, w, h, text, size, color, bold=False):
        box = slide.shapes.add_textbox(SlideInches(x), SlideInches(y), SlideInches(w), SlideInches(h))
        frame = box.text_frame
        frame.word_wrap = True
        for number, line in enumerate(text.split("\n")):
            paragraph = frame.paragraphs[0] if number == 0 else frame.add_paragraph()
            paragraph.text = line
            paragraph.font.name = "Aptos"
            paragraph.font.size = SlidePt(size)
            paragraph.font.bold = bold
            paragraph.font.color.rgb = RGBColor.from_string(color)
            paragraph.space_after = SlidePt(17)
        return box

    textbox(0.7, 0.35, 11, 0.4, "LEGACYPILOT AI  /  AGENTIC MINDS", 11, "AA9AF4", True)
    textbox(0.7, 1.0, 11.9, 1.2, title, 34, "F0EDFF", True)
    image_path = (
        figures / picture
        if picture and picture.startswith("static")
        else screenshots / (picture or "missing")
    )
    if index in {6, 11}:
        textbox(0.85, 2.4, 11.4, 1.4, body, 19, "B7BDCF")
        for position, label in enumerate(
            ["Legacy Analyst", "Migration Planner", "Code Transformer", "Regression Verifier"]
        ):
            xpos = 0.75 + position * 3.15
            shape = slide.shapes.add_shape(
                MSO_SHAPE.ROUNDED_RECTANGLE,
                SlideInches(xpos),
                SlideInches(4.5),
                SlideInches(2.4),
                SlideInches(0.8),
            )
            shape.fill.solid()
            shape.fill.fore_color.rgb = RGBColor.from_string(
                ["1B3048", "352750", "193D37", "493622"][position]
            )
            shape.line.color.rgb = RGBColor.from_string("6F648F")
            paragraph = shape.text_frame.paragraphs[0]
            paragraph.text = label
            paragraph.font.name = "Aptos"
            paragraph.font.size = SlidePt(15)
            paragraph.font.color.rgb = RGBColor.from_string("F0EDFF")
            if position < 3:
                textbox(xpos + 2.55, 4.65, 0.5, 0.5, "→", 23, "AA9AF4")
        textbox(
            3.9,
            5.65,
            8.4,
            0.8,
            "Approbation du plan · Feedback vers transformation ou replanification",
            17,
            "AA9AF4",
        )
    elif picture and image_path.exists():
        textbox(0.7, 2.4, 4.6, 3.6, body, 21, "B7BDCF")
        from PIL import Image as PILImage

        width, height = PILImage.open(image_path).size
        maximum_w, maximum_h = 7.1, 4.6
        ratio = min(maximum_w / width, maximum_h / height)
        slide.shapes.add_picture(
            str(image_path),
            SlideInches(5.7),
            SlideInches(2.15),
            width=SlideInches(width * ratio),
            height=SlideInches(height * ratio),
        )
    else:
        textbox(0.85, 2.6, 11.4, 3.7, body, 25, "B7BDCF")
    textbox(0.7, 6.95, 10, 0.3, "Aymane EL BADRY" if index < 10 else "Oumaima EL HABTI", 11, "8B91AA")
    textbox(12, 6.95, 0.6, 0.3, f"{index + 1:02}", 11, "8B91AA")
    slide.notes_slide.notes_text_frame.text = (
        f"Intervenant : {'Aymane EL BADRY' if index < 10 else 'Oumaima EL HABTI'}\n{notes}"
    )
presentation.save(out / "presentation_soutenance.pptx")
print("Generated report PDF, DOCX and 20-slide PPTX:", out)
