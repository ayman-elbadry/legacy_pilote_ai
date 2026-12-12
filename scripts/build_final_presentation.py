"""Professional local PowerPoint from actual reports, figures and saved captures."""

import json
import sys
from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt
from pptx.enum.shapes import MSO_SHAPE

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "deliverables"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))


def langgraph_diagram():
    from app.workflows.migration_graph import build_graph
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

    # Compilation does not invoke nodes and needs no live provider or historical DB.
    mermaid = build_graph(None, None).get_graph().draw_mermaid()
    (OUT / "figures/langgraph_reel.mmd").write_text(mermaid, encoding="utf-8")
    fig, ax = plt.subplots(figsize=(11, 5.8))
    ax.axis("off")
    ax.set(xlim=(0, 1), ylim=(0, 1))
    nodes = [
        (0.03, 0.76, "analyze\nLegacy Analyst"),
        (0.27, 0.76, "baseline\nTests Python 2"),
        (0.51, 0.76, "plan\nMigration Planner"),
        (0.75, 0.76, "approval\ninterrupt / reprise"),
        (0.75, 0.40, "checkpoint\nGit avant tâche"),
        (0.51, 0.40, "transform\nFissix / Groq"),
        (0.27, 0.40, "verify\nTests / feedback"),
        (0.03, 0.40, "finalize\nTests globaux"),
    ]
    for x, y, label in nodes:
        ax.add_patch(
            FancyBboxPatch(
                (x, y), 0.20, 0.18, boxstyle="round,pad=.008", facecolor="#eeeaf8", edgecolor="#7362a5"
            )
        )
        ax.text(x + 0.1, y + 0.09, label, ha="center", va="center", fontsize=9.5)
    for a, b in [
        ((0.235, 0.85), (0.265, 0.85)),
        ((0.475, 0.85), (0.505, 0.85)),
        ((0.715, 0.85), (0.745, 0.85)),
        ((0.85, 0.75), (0.85, 0.59)),
        ((0.745, 0.49), (0.715, 0.49)),
        ((0.505, 0.49), (0.475, 0.49)),
        ((0.265, 0.49), (0.235, 0.49)),
    ]:
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="->", mutation_scale=13, color="#5d6275"))
    ax.add_patch(
        FancyArrowPatch(
            (0.37, 0.39),
            (0.61, 0.39),
            connectionstyle="arc3,rad=.45",
            arrowstyle="->",
            mutation_scale=13,
            color="#bd7955",
        )
    )
    ax.text(
        0.49, 0.20, "FAILED réparable : nouvelle tentative bornée", ha="center", fontsize=10, color="#8c543a"
    )
    ax.text(
        0.5,
        0.05,
        "Vue du trajet C. Le graphe LangGraph complet, incluant A/E, sélection, replanification et rollback, est joint en Mermaid.",
        ha="center",
        fontsize=8.2,
    )
    fig.tight_layout()
    fig.savefig(OUT / "figures/langgraph_reel.png", dpi=180)
    plt.close(fig)


def main():
    langgraph_diagram()
    new = json.loads((ROOT / "experiments/reliability-v2/summary.json").read_text(encoding="utf-8"))
    check = json.loads((ROOT / "reports/verification-summary.json").read_text(encoding="utf-8"))
    proofs = json.loads((ROOT / "reports/defense-evidence.json").read_text(encoding="utf-8"))
    proof = next((p for p in proofs if p["label"] == "semantics_product_audited"), proofs[1])
    deck = Presentation()
    deck.slide_width = Inches(13.333)
    deck.slide_height = Inches(7.5)
    bg = "101522"
    ink = "EFF1FA"
    muted = "B9C1D5"
    accent = "B5A1F2"
    outline = []

    def text(slide, x, y, w, h, value, size=24, color=ink, bold=False):
        shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        frame = shape.text_frame
        frame.word_wrap = True
        frame.margin_left = frame.margin_right = Inches(0.03)
        for i, line in enumerate(value.split("\n")):
            p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
            p.text = line
            p.font.name = "Aptos"
            p.font.size = Pt(size)
            p.font.bold = bold
            p.font.color.rgb = RGBColor.from_string(color)
            p.space_after = Pt(12)
        return shape

    def slide(title, body="", notes="", picture=None):
        s = deck.slides.add_slide(deck.slide_layouts[6])
        s.background.fill.solid()
        s.background.fill.fore_color.rgb = RGBColor.from_string(bg)
        text(s, 0.65, 0.28, 11, 0.4, "LEGACYPILOT AI  /  AGENTIC MINDS", 11, accent, True)
        text(s, 0.65, 0.93, 12, 1.1, title, 32, ink, True)
        text(s, 0.65, 7.02, 11, 0.25, "Master IA · Sujet 26 · 11 décembre 2026", 10, muted)
        text(s, 12.05, 7.0, 0.6, 0.3, f"{len(deck.slides):02}", 11, accent)
        if picture:
            from PIL import Image

            p = OUT / picture
            w, h = Image.open(p).size
            scale = min(7.6 / w, 4.55 / h)
            s.shapes.add_picture(
                str(p),
                Inches(5.0 + (7.6 - w * scale) / 2),
                Inches(2.15),
                width=Inches(w * scale),
                height=Inches(h * scale),
            )
            text(s, 0.75, 2.25, 4.05, 4.3, body, 22, muted)
        elif body:
            text(s, 0.8, 2.35, 11.6, 4.25, body, 25, muted)
        s.notes_slide.notes_text_frame.text = notes
        outline.append({"number": len(deck.slides), "title": title, "notes": notes})
        return s

    def card(s, x, y, w, h, title, body, color="262238"):
        box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
        box.fill.solid()
        box.fill.fore_color.rgb = RGBColor.from_string(color)
        box.line.fill.background()
        text(s, x + 0.18, y + 0.15, w - 0.36, 0.6, title, 19, accent, True)
        text(s, x + 0.18, y + 0.87, w - 0.36, h - 1, body, 19, ink)

    slide(
        "LegacyPilot AI",
        "Migrer du Python legacy avec des preuves\nQuatre rôles, des tests réels et un contrôle humain",
        "Présenter Aymane EL BADRY, Oumaima EL HABTI, Pr. CHEMLAL Yman et le sujet 26. Distinguer réalisation, preuve et généralisation.",
    )
    s = slide(
        "Le danger : compiler sans préserver le calcul",
        notes="Montrer le cas négatif. int(-2.5) donne -2, alors que le contrat Python 2 exige -3. // dépend du besoin métier, pas d’une règle universelle.",
    )
    card(s, 0.8, 2.5, 3.7, 3.4, "Python 2.7", "5 / 2 = 2\n-5 / 2 = -3", "203431")
    card(s, 4.8, 2.5, 3.7, 3.4, "Python 3 : /", "5 / 2 = 2.5\n-5 / 2 = -2.5", "422A32")
    card(s, 8.8, 2.5, 3.7, 3.4, "Contrat de semantics", "Utiliser //\nTester les deux signes", "292940")
    slide(
        "Un périmètre conservé",
        "Python 2.7 → Python 3.14\nFastAPI, React, SQLite et LangGraph\nTree-sitter, Fissix et Groq\nMémoire, approbation, checkpoints et rollback",
        "Le projet n’a pas été recommencé. Le local concerne des fixtures auditées ; les dépôts inconnus restent exclus.",
    )
    slide(
        "Architecture réellement implémentée",
        "API et file durable\nWorker distinct\nGraphe persistant\nRunner configurable",
        "Expliquer le trajet d’un clic. Git conserve les fichiers ; SQLite conserve le contexte, événements et mémoire.",
        "figures/architecture_finale.png",
    )
    slide(
        "LangGraph contrôle les transitions",
        "Analyse → baseline → plan\nApprobation persistante\nTransformation et tests\nCorrection, replan ou rollback",
        "La figure résume C. Ouvrir langgraph_reel.mmd pour le graphe exact généré par LangGraph. Le succès est imposé par les tests, pas annoncé librement par le modèle.",
        "figures/langgraph_reel.png",
    )
    s = slide(
        "Quatre agents, quatre responsabilités",
        notes="Les rôles ne sont pas quatre modèles entraînés. Ils peuvent utiliser le même modèle, de façon séquentielle. Le vérificateur possède aussi un contrôle déterministe.",
    )
    for i, (a, b) in enumerate(
        [
            ("Legacy Analyst", "Comprendre le code\nRepérer les risques"),
            ("Migration Planner", "Définir les tâches\nFaire approuver"),
            ("Code Transformer", "Fissix puis LLM\nModifier au bon endroit"),
            ("Regression Verifier", "Exécuter les tests\nProduire un feedback"),
        ]
    ):
        card(s, 0.7 + i * 3.15, 2.6, 2.95, 3.5, a, b)
    slide(
        "Confiance et sécurité du mode local",
        "Provenance et empreintes exactes vérifiées\nZIP : revue humaine distincte du plan\nChaque variante inconnue attend sa revue\nAucune isolation OS équivalente à Docker",
        "Le CLI développeur exige la lecture réelle du code et une validation interactive. Aucun agent ni endpoint ne peut accorder la confiance. Les opérations nécessitant isolation sont refusées. Le test à 30 modules valide la mécanique sans LLM ; le projet indépendant absent reste non validé.",
    )
    slide(
        "Mémoire, checkpoints et reprise",
        "État partagé : où en est la migration ?\nMémoire SQL : quelles observations réutiliser ?\nCheckpoint LangGraph : quel nœud reprendre ?\nCheckpoint Git : quels fichiers restaurer ?",
        "Faire expliquer les quatre notions avec un exemple. La mémoire ne réentraîne pas les poids du modèle.",
    )
    s = slide(
        "semantics : une migration réellement reproduite",
        notes="Migration enregistrée : "
        + proof["migration_id"]
        + ". Montrer les JSON et les traces des quatre agents. Les assertions originales restent inchangées.",
    )
    card(s, 0.85, 2.55, 3.7, 3.3, "Avant", "3 tests réussis\nPython 2.7.18", "203431")
    card(s, 4.82, 2.55, 3.7, 3.3, "Après Fissix", "2 régressions\nDivision positive/négative", "422A32")
    card(s, 8.78, 2.55, 3.7, 3.3, "Après correction Groq", "3 tests réussis\nPython 3.14", "203431")
    slide(
        "Les régressions sont observables",
        "5 / 2 donne 2.5\n-5 / 2 donne -2.5\nLes tests attendent 2 et -3",
        "Capture réelle. Une erreur historique reste consultable après validation. Ne pas laisser croire que la capture seule prouve les assertions : les JSON contiennent les résultats.",
        "defense/production-audit/regressions-reelles.png",
    )
    slide(
        "Un correctif minimal et vérifié",
        "unicode → str avec Fissix\n/ → // avec le correctif\nMême inventaire de tests\nValidation globale et diff Git",
        "Le transformateur répare un contrat couvert ; il ne faut pas généraliser // à tous les calculs.",
        "defense/production-audit/correction-reelle.png",
    )
    slide(
        "Pourquoi C ne réussissait que 1/5 ?",
        "files / imports : variantes hors audit\nsemantics : relectures répétées du vérificateur\nproducts : HTTP 400, détail historique inconnu",
        "Les 25 journaux ont été analysés individuellement. Ne pas assimiler un blocage de sécurité, une panne et une régression. Le corps du HTTP 400 ancien n’existe pas : la cause ne peut pas être inventée.",
    )
    slide(
        "Améliorations ciblées, protections conservées",
        "Sources utiles dès le premier appel\nCache de lectures, jamais des tests\nSchémas Pydantic et réponses JSON validées\nReprises bornées et correction minimale",
        "Les AST autorisés n’ont pas été élargis. Plusieurs composants ont changé ensemble : aucun effet causal isolé ne peut être attribué à un seul prompt.",
    )
    slide(
        "Les cinq conditions expérimentales",
        "A · LLM seul\nB · Rôles sans réparation\nC · Feedback et mémoire\nD · C sans Tree-sitter\nE · Fissix seul, zéro appel LLM",
        "Mêmes fixtures, tests, budgets et paramètres pour la nouvelle étude. Les résultats initiaux restent séparés.",
    )
    slide(
        "Résultats initiaux : 25 observations",
        "A 3/5 · B 2/5 · C 1/5\nD 2/5 · E 2/5\nÉchecs et blocages conservés",
        "Le comparatif initial ne prouve aucune supériorité. Les causes sont dans ROOT_CAUSE_ANALYSIS.md.",
        "figures/local_outcomes.png",
    )
    body = "\n".join(
        f"{v['configuration']} : {v['successes']}/{v['observations']} réussites"
        for v in new["configurations"]
    )
    slide(
        "Nouvelle campagne : état réel",
        body,
        f"{new['observations']} observations sur 75 ; {new['unexecuted']} non exécutées. Les blocs A/B/C/D restent incomplets à cause du TPD. Ne pas présenter C comme une supériorité générale.",
        "figures/reliability_outcomes.png",
    )
    slide(
        "Les dénominateurs changent la lecture",
        "Global : succès / toutes les observations\nBlocage : sécurité + technique + fournisseur\nConditionnel : succès / essais exécutés\nToujours annoncer N et les cas non lancés",
        "Un essai ayant exécuté un premier test puis bloqué une correction est inclus dans le taux conditionnel à exécution. Le taux parmi issues évaluables exclut ces blocages et peut être trompeur à petit N.",
    )
    slide(
        "Ablation Tree-sitter et limites scientifiques",
        "Même détecteur de risques tokenize dans C/D\nD retire l’arbre et l’outil Tree-sitter\nPetit corpus, oracle de tests incomplet\nRépétitions LLM incomplètes : prudence",
        "Les sources complètes peuvent rendre la structure redondante sur ces petits programmes. Le provider, prompts et contexte changent ensemble. Aucune significativité ou généralisation annoncée.",
    )
    slide(
        "Coûts mesurés, sans prix inventé",
        "Tokens déclarés et reprises\nDurée de bout en bout\nEffectifs inégaux à rappeler\nCompteurs inconnus signalés",
        "Les sommes ne se comparent pas sans rappeler N. E comporte trois répétitions, les autres conditions moins. Les appels sans compteurs ne sont pas supposés gratuits.",
        "figures/reliability_costs.png",
    )
    slide(
        "Dépôt externe : une limite ouverte",
        "Bottle 0.12.8 étudié statiquement\nVM distante et conteneurs restreints envisagés\nAucun dépôt inconnu exécuté sur le PC\nAucune validation distante revendiquée",
        "Le poste Windows n’a pas besoin de Docker pour piloter une infrastructure distante. Mais cette infrastructure, ses dépendances et son isolation doivent être autorisées et testées. Aucun fichier ni secret n’a été transmis à un runner.",
    )
    s = slide(
        "Démonstration et livraison reproductibles",
        "Installation : Install-LegacyPilot.ps1\nDémarrage : Start-LegacyPilot.ps1\nVidéo et preuves utilisables hors ligne\nGuide du code et revue des projets ZIP",
        "Montrer la démonstration enregistrée si le réseau manque, en annonçant qu’il s’agit d’une exécution terminée. Ne pas lancer le worker pendant la campagne CLI. Le script -Stop arrête uniquement les processus qu’il a enregistrés.",
    )
    button = text(s, 0.85, 6.25, 10, 0.5, "OUVRIR LA DÉMONSTRATION ENREGISTRÉE", 17, accent, True)
    button.click_action.hyperlink.address = "defense/production-audit/demonstration-hors-ligne.html"
    slide(
        "Bilan honnête et questions",
        f"Produit : {check['backend']['passed']} tests backend, {check['frontend']['passed']} frontend, {check['browser']['passed']} navigateur\nMigration réelle reproduite et preuves préservées\nCampagne : {new['observations']}/75 ; {new['unexecuted']} en attente\nDistant et généralisation scientifique non validés",
        "Conclure sur ce qui est prouvé. Références : ReAct arxiv:2210.03629 ; Reflexion arxiv:2303.11366 ; documentation Groq, LangGraph, Tree-sitter et sécurité GitHub. Sources et limites détaillées dans le rapport final.",
    )
    path = OUT / "presentation_soutenance_finale.pptx"
    deck.save(path)
    (OUT / "SCRIPT_SOUTENANCE.md").write_text(
        "# Script oral — présentation finale\n\nDurée conseillée : 12 à 15 minutes, puis questions. Les preuves enregistrées servent de secours, sans prétendre à une nouvelle exécution en direct.\n\n"
        + "\n\n".join(f"## {v['number']}. {v['title']}\n\n{v['notes']}" for v in outline)
        + "\n",
        encoding="utf-8",
    )
    (ROOT / "reports/presentation-final-validation.json").write_text(
        json.dumps(
            {
                "slides": len(deck.slides),
                "source": str(path.relative_to(ROOT)),
                "observations": new["observations"],
                "unexecuted": new["unexecuted"],
                "speaker_notes": len(outline),
                "rendering": "pending PowerPoint export",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print("Created professional presentation:", len(deck.slides), "slides, with notes and evidence")


if __name__ == "__main__":
    main()
