"""Audit every original observation; never infer unrecorded provider error details."""

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def classify(report):
    events = report.get("events", [])
    final = report.get("final") or {}
    errors = [e for e in events if e["kind"] == "error"]
    flags = []
    if "not audited" in final.get("reason", ""):
        flags.append("security_variant_not_audited")
    for e in errors:
        msg = e["payload"].get("message", "")
        provider_kind = e["payload"].get("provider_kind")
        if provider_kind == "format":
            flags.append("provider_structured_output")
        elif "429" in msg or "quota" in msg:
            flags.append("provider_quota")
        elif "ConnectError" in msg:
            flags.append("provider_connection")
        elif "HTTP 400" in msg:
            flags.append("provider_http400_detail_unknown")
        elif "structured output" in msg:
            flags.append("provider_structured_output")
        elif "tool-selection loop" in msg:
            flags.append("tool_selection_exhausted")
        else:
            flags.append("technical_error")
    tests = report.get("tests", [])
    if any(t["verdict"] == "FAILED" and t.get("tests_run", 0) > 0 for t in tests):
        flags.append("functional_regression_observed")
    if any(
        e["kind"] == "tool"
        and e["payload"].get("name") == "apply_patch"
        and e["payload"].get("status") == "error"
        for e in events
    ):
        flags.append("transformation_error")
    if final.get("verdict") == "PASSED":
        outcome = "success"
    elif "security_variant_not_audited" in flags:
        outcome = "security_block"
    elif any(f.startswith("provider_") for f in flags) and report["status"] == "blocked":
        outcome = "provider_error"
    elif "tool_selection_exhausted" in flags:
        outcome = "technical_block"
    elif "functional_regression_observed" in flags:
        outcome = "functional_failure"
    else:
        outcome = "technical_block"
    return outcome, sorted(set(flags))


def main():
    m = json.loads((ROOT / "experiments/local_matrix.json").read_text(encoding="utf-8"))
    rows = []
    for key, item in m["runs"].items():
        r = json.loads((ROOT / "experiments" / item["report"]).read_text(encoding="utf-8"))
        outcome, flags = classify(r)
        reads = [
            e["payload"].get("arguments")
            for e in r["events"]
            if e["agent"] == "regression_verifier"
            and e["kind"] == "tool"
            and e["payload"].get("name") == "read_source_file"
        ]
        rows.append(
            {
                "case": key,
                "migration_id": r["migration_id"],
                "outcome": outcome,
                "causes": flags,
                "status": r["status"],
                "verdict": (r.get("final") or {}).get("verdict"),
                "tokens_reported": r["tokens"],
                "final_reason": (r.get("final") or {}).get("reason"),
                "workflow_errors": [e["payload"] for e in r["events"] if e["kind"] == "error"],
                "verifier_reads": reads,
                "patches": r.get("changes", []),
                "target_tests": [
                    {
                        "verdict": t["verdict"],
                        "tests": t.get("tests_run", 0),
                        "failures": t.get("failures", 0),
                        "errors": t.get("errors", 0),
                    }
                    for t in r.get("tests", [])
                ],
            }
        )
    output = {
        "scope": "Original 25 observations, preserved unchanged",
        "counts": dict(Counter(r["outcome"] for r in rows)),
        "observations": rows,
        "uncertainties": [
            "HTTP 400 details were not retained; format/argument/model cause cannot be established retrospectively.",
            "No explicit 429 error event in a successful run does not establish absence of internal retries in the old provider.",
            "A plausible but unapproved repair was never executed locally; its correctness is not established.",
        ],
    }
    (ROOT / "reports/root_causes_original.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    lines = [
        "# Analyse des causes racines — résultats initiaux du 10 décembre 2026",
        "",
        "Les 25 observations et leur manifeste sont conservés. Les causes ci-dessous reposent sur les événements enregistrés ; elles ne requalifient pas les blocages en succès.",
        "",
        "## Les quatre blocages C",
        "",
        "- **files** : première exécution Python 3 = une assertion échouée et une erreur `len(filter)`. Le vérificateur recommande de préserver le contrat de liste. Le LLM réécrit la fonction en compréhension imbriquée, hors des AST audités. Le contrôle de contenu bloque cette variante ; aucune conclusion fonctionnelle sur ce correctif non exécuté.",
        "- **imports** : `readfp` n’existe plus dans Python 3.14. Le LLM choisit `read_string`, alors que la variante auditée conserve StringIO et emploie `read_file`. Le blocage est une restriction d’autorisation, distincte du premier échec réel de test.",
        "- **semantics** : deux assertions échouent (2.5 au lieu de 2 ; -2.5 au lieu de -3). Le vérificateur relit trois fois source et tests sans produire sa décision ; 8 521 tokens dans cette boucle (2 628 + 2 950 + 2 943). L’épuisement technique survient avant la correction. Les observations additionnelles remplacent les précédentes et aucun contrôle des doublons n’existe.",
        "- **products** : HTTP 400 au premier appel analyste, zéro token déclaré et aucune baseline de ce run. Le corps d’erreur n’ayant pas été conservé, sa cause précise est inconnue. Ce n’est ni une preuve de régression ni un blocage du manifeste.",
        "",
        "## Facteurs transversaux",
        "",
        "Le vérificateur ne reçoit pas initialement le texte des fichiers déjà lus ; il peut les redemander. La boucle autorise les mêmes requêtes et remplace son historique d’observations. Les prompts recopient des résultats de tests complets, dont limites, chemins et sorties déjà présentes. Les schémas incluent les tâches même pour les rôles qui n’en ont pas besoin. Les corrections repartent du checkpoint Python 2 : le LLM refait des conversions mécaniques et peut introduire une refactorisation inutile.",
        "",
        "Le provider historique utilise une fonction de soumission forcée. Les erreurs 400 ne distinguent pas génération de fonction invalide, schéma ou autre rejet. Les compteurs des échecs non documentés restent inconnus. Les quotas et connexions du pilote ne doivent pas être attribués aux 25 runs sans événement correspondant.",
        "",
        "## Inventaire des 25 observations",
        "",
        "| Cas | Issue terminale | Causes observées | Tokens déclarés |",
        "|---|---|---|---:|",
    ]
    for r in rows:
        lines.append(
            f"| {r['case']} | {r['outcome']} | {', '.join(r['causes']) or 'aucune erreur observée'} | {r['tokens_reported']} |"
        )
    for r in rows:
        lines += [
            "",
            "### " + r["case"] + " — " + r["migration_id"],
            "",
            f"État : {r['status']}. Catégorie : {r['outcome']}. Causes : {', '.join(r['causes']) or 'aucune'}. ",
            "Tests cibles : " + json.dumps(r["target_tests"], ensure_ascii=False),
            "Erreurs terminales : " + json.dumps(r["workflow_errors"], ensure_ascii=False),
        ]
        if r["final_reason"]:
            lines += ["Motif final : " + r["final_reason"]]
        if r["outcome"] == "security_block":
            lines += ["Dernière proposition non exécutée :", "```python", r["patches"][-1]["new"], "```"]
    lines += [
        "",
        "## Limites de l’attribution",
        "",
        *output["uncertainties"],
        "",
        "Analyse structurée complète : reports/root_causes_original.json. Les tokens correspondent aux compteurs disponibles, pas à un coût monétaire ni à une consommation inconnue reconstruite.",
    ]
    (ROOT / "docs/ROOT_CAUSE_ANALYSIS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(output["counts"]))


if __name__ == "__main__":
    main()
