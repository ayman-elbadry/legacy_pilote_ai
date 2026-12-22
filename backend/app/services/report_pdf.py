"""Paginated, local-only migration publication built from recorded evidence."""
import io
import logging
import re
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from xml.sax.saxutils import escape

import reportlab
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.services.report_evidence import ROLES, STATUS, VERDICTS, collect, prose, test_counts

INK, MUTED, INDIGO, TEAL = "#20243C", "#525B70", "#504694", "#137462"
PALE, RULE = "#F3F2F9", "#DEDFEA"
WIDTH = A4[0] - 104
FONT_DIR = Path(reportlab.__file__).parent / "fonts"
for font, filename in [("PilotText", "Vera.ttf"), ("PilotBold", "VeraBd.ttf")]:
    pdfmetrics.registerFont(TTFont(font, str(FONT_DIR / filename)))


def fmt(value):
    if value is None or isinstance(value, (dict, list, tuple, set)):
        return "n. d."
    if isinstance(value, int):
        return f"{value:,}".replace(",", " ")
    return str(value)


def duration(value):
    if not isinstance(value, (int, float)):
        return "n. d."
    if value < 60:
        return f"{value:.1f} s".replace(".", ",")
    minutes, seconds = divmod(round(value), 60)
    return f"{minutes} min {seconds:02d} s"


def p(text, size=10, *, color=INK, font="PilotText", after=5, before=0, keep=False, indent=0):
    style = ParagraphStyle("text", fontName=font, fontSize=size, leading=size*1.42, textColor=color,
                           spaceAfter=after, spaceBefore=before, keepWithNext=keep, leftIndent=indent,
                           splitLongWords=True, allowWidows=0, allowOrphans=0)
    clean = re.sub(r"[\x00-\x08\x0b-\x1f]", "", fmt(text))
    return Paragraph(escape(clean), style)


def table(headers, rows, fractions):
    data = [[p(label, 8, color="#FFFFFF", font="PilotBold", after=0) for label in headers]]
    data += [[p(value, 8.6, after=0) for value in row] for row in rows]
    result = Table(data, colWidths=[WIDTH*n for n in fractions], repeatRows=1, hAlign="LEFT", splitInRow=1)
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(INDIGO)),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(PALE)]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7), ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    return result


def bars(rows):
    """Known values only; all bars share a zero baseline and a common scale."""
    maximum = max((v for _, v in rows), default=0) or 1
    art = Drawing(WIDTH, 24*len(rows)+6)
    for index, (label, value) in enumerate(rows):
        y = art.height-18-index*24
        art.add(String(0, y, label, fontName="PilotText", fontSize=9, fillColor=colors.HexColor(INK)))
        art.add(Rect(155, y, WIDTH-220, 8, fillColor=colors.HexColor(PALE), strokeColor=None))
        if value:
            art.add(Rect(155, y, (WIDTH-220)*value/maximum, 8,
                         fillColor=colors.HexColor(TEAL if index%2 else INDIGO), strokeColor=None))
        art.add(String(WIDTH-4, y, fmt(value), textAnchor="end", fontName="PilotBold", fontSize=9))
    return art


def section(number, title):
    return p(f"{number:02d}    {title}", 18, font="PilotBold", color=INDIGO, before=10, after=9, keep=True)


def label(text):
    return p(text, 11, font="PilotBold", before=8, keep=True)


def note(text):
    return p(text, 8.5, color=MUTED, before=4)


def correction_type(lines):
    value = "\n".join(lines)
    if re.search(r"^\+.*//", value, re.M):
        return "Division entière"
    if re.search(r"^[+-].*(?:csv\.|utf-8|\.decode\(|\.encode\()", value, re.M):
        return "Texte et encodage"
    if re.search(r"^[+-]\s*(?:from|import) ", value, re.M):
        return "Imports et modules"
    if re.search(r"^[+-].*(?:iteritems|basestring|xrange|unicode\(|\blong\b|\.values\()", value, re.M):
        return "Compatibilité des API"
    return "Adaptation du code"


def snippets(files):
    candidates = []
    for name, hunks in files.items():
        for lines in hunks:
            if any(x.startswith("-") for x in lines) and any(x.startswith("+") for x in lines):
                kind = correction_type(lines)
                candidates.append((kind, name, lines))
                if kind == "Division entière":
                    break
    selected = []
    priority = {"Division entière": 0, "Texte et encodage": 1, "Compatibilité des API": 2}
    for kind, name, lines in sorted(candidates, key=lambda row: priority.get(row[0], 3)):
        if all(row[0] != kind and row[1] != name for row in selected):
            selected.append((kind, name, lines))
        if len(selected) == 2:
            break
    return selected


def code_block(kind, name, lines):
    rows = []
    styles = []
    for sign, bg, fg in [("-", "#FCF0F0", "#883735"), ("+", "#E8F6F0", "#155C47")]:
        group = [line for line in lines if line.startswith(sign)]
        # Excerpts are intentionally bounded; the separate patch contains the entire hunk.
        for line in group[:2]:
            value = line[1:].expandtabs(4)
            value = value[:170] + (" …" if len(value)>170 else "")
            style = ParagraphStyle("code", fontName="Courier-Bold", fontSize=9, leading=12.8, splitLongWords=True)
            content = escape(sign+" "+value).replace(" ", "&#160;")
            styles.append(("BACKGROUND", (0, len(rows)), (0, len(rows)), colors.HexColor(bg)))
            style.textColor = colors.HexColor(fg)
            rows.append([Paragraph(content, style)])
    block = Table(rows, colWidths=[WIDTH], hAlign="LEFT")
    block.setStyle(TableStyle(styles+[("LEFTPADDING", (0, 0), (-1, -1), 9)]))
    return KeepTogether([label(f"{name}  ·  {kind}"), block, Spacer(1, 6)])


def inventory(story, analysis):
    metrics = analysis.get("metrics") or {}
    story.append(section(3, "Analyse du projet legacy"))
    if not analysis:
        story.append(p("L’inventaire du projet n’était pas enregistré à cette étape."))
        return
    story.append(p(f"{fmt(metrics.get('python_files'))} fichiers Python et {fmt(metrics.get('lines'))} lignes recensées. "
                   f"{fmt(metrics.get('legacy_issues'))} occurrences signalées par l’analyse."))
    paths = analysis.get("files") or [row["file"] for row in analysis.get("inventory", []) if "file" in row]
    groups = defaultdict(list)
    for path in sorted(paths):
        folder, sep, name = path.partition("/")
        groups[folder if sep else "."].append(name if sep else folder)
    if groups:
        story.append(label("Arborescence de l’original"))
        ordered = sorted(groups, key=lambda key: (key != ".", key))
        story.append(table(["Répertoire", "Fichiers", "Exemples"], [
            (folder, len(groups[folder]), ", ".join(groups[folder][:2])) for folder in ordered[:10]], [.27,.15,.58]))
        if len(ordered)>10:
            story.append(note(f"Extrait de 10 répertoires sur {len(ordered)}. L’inventaire complet figure dans le JSON."))
    dependencies = analysis.get("dependencies") or {}
    story.append(label("Dépendances et risques"))
    for path, contents in list(dependencies.items())[:4]:
        excerpt = " · ".join(line.strip().lstrip("# ").strip() for line in contents.splitlines() if line.strip()) if isinstance(contents,str) else ""
        story.append(p(path + (" — "+ prose(excerpt, 160) if prose(excerpt, 160) else ""), 9))
    if not dependencies:
        story.append(p("Aucun manifeste de dépendances recensé.", 9))
    issues = analysis.get("issues") or []
    risk_names = {"high":"élevé","medium":"modéré","low":"faible"}
    if issues:
        counts = Counter(row.get("risk") for row in issues)
        story.append(p("Niveaux de risque observés  ·  "+"    /    ".join(f"{risk_names.get(k,k)} : {v}" for k,v in counts.items()), 9))
        for row in sorted(issues, key=lambda r: r.get("risk")!="high")[:2]:
            story.append(p(f"{row.get('file')} (ligne {fmt(row.get('line'))}) — {row.get('kind')}.  {prose(row.get('evidence'), 95)}",9))


def render(data):
    s, final, agents = data["state"], data["final"], data["agents"]
    mode = s.get("validation_mode") or ("statique" if s.get("runner_name")=="static" else "dynamic")
    static = mode in {"static","statique"}
    mode_label = "Statique" if static else "Dynamique"
    status = STATUS.get(data["status"], data["status"])
    verdict = final.get("verdict")
    verdict_text = VERDICTS.get(verdict, verdict) or "Verdict final en attente"
    source, target = s.get("source_version") or "n. d.", s.get("target_version") or "n. d."
    tasks, checks = s.get("migration_plan") or [], s.get("static_checks") or []
    files = data["files"]
    ext, attested = data["external"], data["external_event"]
    tests, baseline, global_tests = s.get("test_results") or [], s.get("baseline_results"), final.get("global_tests")
    output = io.BytesIO()
    doc = SimpleDocTemplate(output, pagesize=A4, rightMargin=46, leftMargin=46, topMargin=58, bottomMargin=54,
                            title=f"Rapport de migration — {data['name']}", author="LegacyPilot AI")
    cover = Table([[[p("01   /   DOSSIER TECHNIQUE", 10, color="#AAEAD7", font="PilotBold"),
                     Spacer(1,26), p("Rapport de migration", 29, font="PilotBold", color="#FFFFFF"),
                     p(data["name"], 21, font="PilotBold", color="#FFFFFF"), Spacer(1,15),
                     p(f"De Python {source} à Python {target}", 13, color="#DAE4FF")]]], colWidths=[WIDTH])
    cover.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),colors.HexColor("#272443")),
                               ("LEFTPADDING",(0,0),(-1,-1),21),("RIGHTPADDING",(0,0),(-1,-1),21),
                               ("TOPPADDING",(0,0),(-1,-1),24),("BOTTOMPADDING",(0,0),(-1,-1),22)]))
    story = [Spacer(1,28), cover, Spacer(1,22),
             table(["Dossier", "Valeur enregistrée"], [
                 ("Identifiant", data["id"]), ("Création (UTC)",data["date"].strftime("%d/%m/%Y à %H h %M")),
                 ("Validation du pipeline", mode_label), ("Statut de la migration", status),
                 ("Verdict du pipeline", f"{verdict_text} ({verdict})" if verdict else verdict_text)], [.38,.62]),
             Spacer(1,24), label("Périmètre de lecture"),
             p("Ce rapport suit l’original, le plan approuvé lorsqu’il existe, les transformations et leurs preuves. "
               "Les mesures se rapportent à la migration identifiée ci-dessus."),
             note("Le JSON technique conserve les observations détaillées. Le fichier migration.patch contient le diff Git."),
             PageBreak(), section(2,"Résumé exécutif")]
    intro = f"La migration vers Python {target} a produit un candidat." if final.get("candidate_ready") else f"État de la migration vers Python {target} : {status.lower()}."
    if static:
        intro += " Le pipeline examine les sources sans exécuter l’application. Sa revue seule ne démontre pas la conservation des comportements métier."
    elif global_tests:
        intro += " Une exécution globale de la suite cible est consignée dans les preuves de validation."
    else:
        intro += " Le dossier ne contient pas de résultat global de la suite cible."
    if attested:
        passed = attested.get("business_tests_passed")
        gui = attested.get("gui_checks_passed")
        measures = []
        if isinstance(passed, int):
            measures.append(f"{passed} tests métier réussis")
        if isinstance(gui, int):
            measures.append(f"{gui} contrôles graphiques réussis")
        intro += " La recette externe est consignée en section 07" + (" : "+", ".join(measures) if measures else "") + "."
    story.extend([p(intro), table(["Tâches au plan", "Fichiers modifiés¹", "Tokens déclarés", "Durée active"],
        [[len(tasks) if tasks else "Aucun plan" ,len(files) if data["net_diff"] or files else None,
          fmt(s.get("token_usage")), duration(s.get("execution_time"))]], [.23,.25,.26,.26]),
        note("¹ Diff net entre l’original et le candidat." if data["net_diff"] else "¹ Fichiers avec changement enregistré hors rollback ; diff net indisponible.")])
    inventory(story, s.get("analysis_report") or {})
    substantial = len(tasks) >= 4 or len(files) >= 8 or len(checks) + len(tests) >= 8
    def next_page():
        if substantial:
            story.append(PageBreak())

    next_page()
    story.append(section(4,"Plan de migration"))
    story.append(p("Objectif du projet : "+(prose(s.get("objectives")) or "non consigné.")))
    story.append(p("Approbation humaine enregistrée." if s.get("human_approval") else "Aucune approbation humaine enregistrée.", color=TEAL))
    if tasks:
        story.append(note("Les objectifs et critères ci-dessous reprennent le plan enregistré, dans sa langue d’origine."))
        for index, task in enumerate(tasks, 1):
            acceptance = [prose(x, 100) for x in task.get("acceptance", []) if prose(x)]
            story.append(KeepTogether([label(f"{index}. {task.get('id', 'Étape')}  ·  {STATUS.get(task.get('status'),task.get('status','n. d.'))}"),
                p(prose(task.get("description"), 260) or "Objectif non consigné."),
                note(f"{len(task.get('files',[]))} fichiers ciblés   /   Critères : "+(" ; ".join(acceptance[:3]) or "non consignés"))]))
    else:
        story.append(p("Aucune étape de migration enregistrée."))
    next_page()
    story.append(section(5,"Activité des quatre agents"))
    story.append(p("Les appels comptés ci-dessous sont les échanges consignés par chaque agent, y compris les échecs comptabilisés. Les reprises HTTP du fournisseur sont distinctes."))
    rows = []
    for key,(name,_) in ROLES.items():
        a = agents[key]
        rows.append([name, a["calls"] if a["logged"] else None, a["tokens"] if a["known"] else None,
                     sum(a["tools"].values()) if a["logged"] else None, duration(a["stage_time"])])
    story += [table(["Agent","Appels LLM","Tokens connus","Appels outils","Durée des étapes"], rows,[.29,.15,.18,.16,.22]),
              note("Durée entre début et fin des étapes instrumentées du graphe, attentes incluses. Les étapes interrompues sans fin enregistrée sont exclues. « n. d. » indique une mesure indisponible.")]
    for key,(name,role) in ROLES.items():
        a=agents[key]
        detail = [label(name),p(role,9,color=TEAL),p(a["decision"] or "Aucune décision consignée.",9)]
        if a["tools"]:
            detail.append(note("Outils observés : "+", ".join(sorted(a["tools"]))+"."))
        story.append(KeepTogether(detail))
    next_page()
    story += [section(6,"Synthèse des transformations")]
    if files:
        grouped = defaultdict(list)
        for name, hunks in sorted(files.items()):
            grouped[correction_type([line for group in hunks for line in group])].append(name)
        story.append(table(["Correction repérée dans le diff", "Fichiers concernés"], [
            (kind if i==0 else kind+" (suite)", " · ".join(names[i:i+4]))
            for kind,names in grouped.items() for i in range(0,len(names),4)], [.33,.67]))
        story.append(label("Extraits avant / après"))
        story.append(note("Rouge (−) : code retiré. Vert (+) : code introduit. Chaque paire présente un extrait du même bloc du diff."))
        for kind,name,lines in snippets(files):
            story.append(code_block(kind,name,lines))
    else:
        story.append(p("Aucun changement de fichier établi par les données disponibles."))
    next_page()
    story += [section(7,"Validation et non-régression"),label(f"Pipeline {mode_label.lower()}")]
    rows = []
    for name,result in [("Baseline source",baseline),("Suite cible globale",global_tests)]:
        result_status = VERDICTS.get((result or {}).get("verdict"),"Non exécutée" if static else "Sans résultat")
        counts = test_counts(result)
        if static and result is None:
            counts[0] = 0
        rows.append([name, result_status, *counts])
    headers = ["Suite","Conclusion","Exécutés","Réussis","Échecs","Erreurs","Ignorés"]
    widths = [.22,.22,.115,.115,.11,.11,.11]
    story.append(table(headers, rows, widths))
    if checks:
        last = checks[-1]
        evidence = last.get("evidence") or {}
        story.append(p(f"{len(checks)} revues statiques enregistrées. Dernière revue : {len(evidence['files_checked'])} fichiers examinés." if isinstance(evidence.get('files_checked'),list) else f"{len(checks)} revues statiques enregistrées.",9,before=6))
        if isinstance(evidence.get("syntax_errors"),list):
            story.append(p(f"Erreurs de syntaxe relevées lors de cette revue : {len(evidence['syntax_errors'])}.",9))
        if not attested:
            story.append(label("Vérifications réalisées sur les sources"))
            for task_id in dict.fromkeys(row.get("task") for row in checks):
                last_task = next(row for row in reversed(checks) if row.get("task")==task_id)
                story.append(KeepTogether([p(task_id or "Revue",9,font="PilotBold",before=4),
                                           p(prose(last_task.get("reason"),170) or "Revue enregistrée.",9)]))
    test_chart = []
    if attested:
        story.append(label("Recette externe"))
        story.append(p("Attestation externe enregistrée le "+attested["date"]+". Les résultats concernent la copie examinée par l’opérateur.",9))
        if ext:
            ext_rows = []
            for key,name in [("business_before","Métier • original"),("business_initial_candidate","Métier • premier candidat"),
                             ("business_final","Métier • corrigé"),("gui_before","Interface • original"),("gui_final","Interface • corrigé")]:
                if isinstance(ext.get(key),dict):
                    counts=test_counts(ext[key])
                    ext_rows.append([name,*counts])
                    if key.startswith("business") and counts[1] is not None:
                        test_chart.append((name,counts[1]))
            if ext_rows:
                story.append(table(["Suite externe",*headers[2:]],ext_rows,[.32,.14,.14,.13,.13,.14]))
        else:
            story.append(p(f"Réussites déclarées dans l’événement : métier {fmt(attested.get('business_tests_passed'))}, interface {fmt(attested.get('gui_checks_passed'))}. Le détail du rapport associé n’a pas pu être vérifié.",9))
    else:
        story.append(p("Aucune attestation finale de recette externe enregistrée.",9,before=6))
    if not test_chart:
        for name,result in [("Original",baseline),("Cible globale",global_tests)]:
            counts=test_counts(result)
            if counts[1] is not None:
                test_chart.append((name,counts[1]))
    if len(test_chart)>1:
        story += [label("Comparaison des tests réussis"),bars(test_chart)]
    story.append(note("Les essais intermédiaires sont détaillés en section 08. Une mesure absente porte la mention « n. d. »."))
    next_page()
    story += [section(8,"Boucles de correction")]
    observations = s.get("external_validation_observations") or []
    story.append(p(f"{len(data['rollbacks'])} retours à un checkpoint consignés et {len(observations)} observations externes transmises."))
    failed_checks = [r for r in checks if r.get("verdict")=="FAILED"]
    if failed_checks:
        failed = failed_checks[-1]
        story.append(label(f"Dernière revue statique en échec · tentative {fmt(failed.get('attempt'))}"))
        story.append(p(prose(failed.get("reason"), 260) or "Motif non consigné.",9))
        following = [r for r in checks[checks.index(failed)+1:] if r.get("task")==failed.get("task")]
        if following:
            story.append(p(f"Revue suivante de la même tâche : tentative {fmt(following[0].get('attempt'))}, "
                           f"verdict {following[0].get('verdict')}.",9))
            treated = [r["file"] for r in data["changes"] if r.get("task")==failed.get("task") and r.get("attempt")==following[0].get("attempt")]
            if treated:
                story.append(p("Fichiers corrigés lors de cet essai : "+", ".join(dict.fromkeys(treated))+".",9))
    if tests:
        story.append(table(["Tâche", "Essai", "Résultat", "Exécutés", "Échecs", "Erreurs"],[
            [r.get("task") or "Vérification", r.get("attempt"), VERDICTS.get(r.get("verdict"),r.get("verdict")),r.get("tests_run"),r.get("failures"),r.get("errors")] for r in tests],
                           [.28,.11,.25,.14,.11,.11]))
        first_failure = next((r for r in tests if r.get("failures") or r.get("errors")), {})
        names = first_failure.get("failed_test_ids", []) + first_failure.get("error_test_ids", [])
        if names:
            story.append(note("Cas signalés lors du premier échec : "+", ".join(names[:4])))
    feedback = [prose(v,175) for v in s.get("static_feedback",[]) if prose(v)]
    if feedback:
        story += [label("Dernier retour du vérificateur"),p(feedback[-1],9)]
    elif not failed_checks and not tests:
        story.append(p("Aucune séquence erreur–correction documentée dans le dossier.",9))
    story += [section(9,"Statistiques"),table(["Durée active cumulée","Tokens déclarés","Plafond local","Budget restant"],
        [[duration(s.get("execution_time")),fmt(s.get("token_usage")),fmt(data["budget"]),fmt(data["remaining"])]],[.28,.24,.24,.24])]
    token_rows = [(name,agents[key]["tokens"]) for key,(name,_) in ROLES.items() if agents[key]["known"]]
    if token_rows:
        story += [label("Tokens déclarés par agent"),bars(token_rows)]
    if (s.get("token_budget_used") or 0)>(s.get("token_usage") or 0):
        story.append(note(f"Le calcul du solde inclut les réservations conservatrices : {fmt(s['token_budget_used'])} tokens comptabilisés."))
    story += [section(10,"Limites et verdict"),p(verdict_text + ("  /  "+verdict if verdict else ""),13,color=TEAL,font="PilotBold")]
    reason = prose((s.get("blocked_reason") or {}).get("message"))
    if reason:
        story.append(p("Motif d’arrêt : "+reason,9))
    kind = (s.get("blocked_reason") or {}).get("kind")
    advice = {"local_budget":"Examiner le coût du prochain appel et le plafond de cette migration avant de reprendre.",
              "quota":"Attendre le délai indiqué par le fournisseur avant la reprise.",
              "connection":"Vérifier la connexion au fournisseur avant de reprendre le traitement.",
              "worker_interruption":"Vérifier le worker et le dernier checkpoint enregistré avant la reprise."}
    if kind in advice:
        story.append(p(advice[kind],9))
    if static:
        story.append(p("La syntaxe, les imports et les changements peuvent être examinés sur les sources. "
                       "Pour conclure sur le comportement, comparer une baseline et une suite cible identiques dans un environnement autorisé.",9))
    elif verdict=="PASSED":
        story.append(p("Le verdict vaut pour les tests enregistrés. Examiner séparément les parcours non couverts avant la mise en service.",9))
    elif not verdict:
        story.append(p("Le processus ne dispose pas encore d’un verdict final. Examiner le dernier événement et le plan avant de reprendre au checkpoint.",9))
    else:
        story.append(p(prose(final.get("reason")) or "Preuves insuffisantes pour confirmer une équivalence fonctionnelle.",9))
        story.append(p("Vérifier l’identité des tests avant et après, examiner les cas en erreur et rejouer la suite complète sur la version corrigée.",9))
    if attested:
        story.append(p("La recette externe apporte des preuves sur son propre périmètre. Le verdict ci-dessus reste celui du pipeline.",9))
    if ext and ext.get("limitations"):
        story.append(note("Limite consignée par l’opérateur : "+prose(ext["limitations"][0],170)))

    def decorate(canvas, document):
        w,h=A4
        canvas.saveState()
        canvas.setFillColor(colors.HexColor(INDIGO))
        canvas.rect(0,h-7,w,7,stroke=0,fill=1)
        canvas.setFont("PilotBold",8)
        canvas.drawString(52,h-35,"LEGACYPILOT AI")
        canvas.setFillColor(colors.HexColor(MUTED))
        canvas.setFont("PilotText",8)
        canvas.drawRightString(w-52,h-35,"RAPPORT DE MIGRATION")
        canvas.setStrokeColor(colors.HexColor(RULE))
        canvas.line(52,40,w-52,40)
        canvas.drawString(52,24,data["id"])
        canvas.drawRightString(w-52,24,f"Page {document.page}")
        canvas.restoreState()
    doc.build(story,onFirstPage=decorate,onLaterPages=decorate)
    return output.getvalue()


def write_artifact(path, content):
    folder = path.parent
    with tempfile.NamedTemporaryFile(dir=folder, suffix=".tmp", delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(content)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def generate_artifacts(settings, store, run_id):
    data = collect(settings, store, run_id)
    content = render(data)
    folder = settings.data_dir / "migrations" / data["id"] / "report"
    folder.mkdir(parents=True, exist_ok=True)
    write_artifact(folder / "migration.pdf", content)
    patch = data["patch"].encode("utf-8") if data["patch"] is not None else None
    if patch is not None:
        write_artifact(folder / "migration.patch", patch)
    return content, patch


def generate(settings, store, run_id):
    pdf, _ = generate_artifacts(settings, store, run_id)
    return pdf


def publish_at_boundary(settings, store, run_id):
    # A filesystem or layout failure must never undo a finished migration or replay its agents.
    try:
        generate(settings, store, run_id)
    except Exception:
        logging.getLogger(__name__).exception("Could not publish migration PDF for %s", run_id)
