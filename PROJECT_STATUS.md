# Validation finale et fiabilité — 11 décembre 2026

## Résultat et limite de la mission

Le projet existant est conservé. Le scénario semantics a été reproduit avec les quatre agents et Groq : baseline réelle de trois tests sous Python 2.7.18, deux régressions de division sous Python 3.14, feedback, correction et trois tests finaux réussis. La vérification du produit audité a réellement réussi avec 6 328 tokens déclarés ; sa preuve est distincte dans experiments/product-audit et deliverables/defense/semantics_product_audited. Le mode local reste réservé aux fixtures et aux versions de projets explicitement revues par un développeur, sans isolation OS. L’approbation du plan ne donne jamais une autorisation d’exécution.

L’étude répétée prévoit 75 essais (3 × 5 fixtures × A/B/C/D/E). 44 observations ont été réalisées ; 31 essais restent non exécutés. Une réponse réelle Groq TPD a arrêté les appels LLM. Les deux répétitions restantes de Fissix seul ont ensuite été exécutées sans LLM. **Les trois répétitions de A/B/C/D ne sont donc pas validées.** Aucune donnée absente n’est remplacée par un résultat simulé.

| Configuration | N observé | Succès | Global | Blocage | Parmi essais exécutés |
|---|---:|---:|---:|---:|---:|
| A | 7 | 6 | 85.7 % | 0.0 % | 6/7 = 85.7 % |
| B | 8 | 4 | 50.0 % | 12.5 % | 4/7 = 57.1 % |
| C | 5 | 5 | 100.0 % | 0.0 % | 5/5 = 100.0 % |
| D | 9 | 4 | 44.4 % | 55.6 % | 4/8 = 50.0 % |
| E | 15 | 6 | 40.0 % | 0.0 % | 6/15 = 40.0 % |


Le taux global utilise toutes les observations, y compris les blocages. Le taux de blocage regroupe sécurité, technique et fournisseur. Le taux conditionnel ci-dessus inclut tout essai avec baseline réussie et au moins un vrai processus cible, même s’il a ensuite été bloqué. Les taux parmi issues entièrement évaluables sont aussi fournis dans le JSON, avec leurs dénominateurs : ils peuvent masquer l’incertitude si les blocages sont exclus.

Les effectifs sont inégaux (A : 7, B : 8, C : 5, D : 9, E : 15). Seule la première répétition des configurations LLM est complète ; aucune conclusion de supériorité générale ne découle de C à 5/5. Les 25 résultats initiaux (A 3/5, B 2/5, C 1/5, D 2/5, E 2/5) restent inchangés dans experiments/local_matrix.json, local-runs/, local_results.csv et local_summary.json. Le nouveau jeu et son moteur figé sont dans experiments/reliability-v2/.

## Causes racines et corrections

Les quatre blocages C initiaux : files et imports sont des variantes hors audit après des régressions réelles ; semantics épuise sa boucle de vérificateur en relisant les mêmes fichiers ; products reçoit HTTP 400 avant baseline, détail historique inconnu. L’inventaire des 25 cas est dans docs/ROOT_CAUSE_ANALYSIS.md et reports/root_causes_original.json.

Corrections : contexte source utile dès le premier appel, cache de lectures sans cache de tests, historique d’observations cumulatif, instruction de finalisation, schémas Pydantic plus compacts et champs supplémentaires rejetés, JSON validé avec reprises bornées, télémétrie fournisseur sans secret, correction minimale après reconstruction Fissix. Les règles de risques sont désormais identiques avec et sans Tree-sitter et vérifiées sur les cinq fixtures. Aucune variante n’a été ajoutée au manifeste pour améliorer les scores.

## Tests et livrables

- Backend : 151 tests réussis, 0 échec, 0 ignoré ; couverture du périmètre mesuré 88.54 %.
- Frontend : 11 tests réussis ; navigateur : 7 parcours réussis.
- Build et Ruff vérifiés ; avertissement de taille du module Monaco conservé.
- Rapport pédagogique conservé et corrigé : chapitre 11 sans images Docker en local, titre des expériences réalisées, tableaux lisibles et dernière page réintégrée. Version précédente PDF/Word préservée dans deliverables/archive/.
- Rapport académique final distinct : deliverables/rapport_academique_final.pdf, .docx et .md ; les rapports académiques antérieurs sont conservés.
- Démonstration enregistrée : deliverables/defense/demonstration-hors-ligne.html et demonstration-enregistree.webm, avec index des scènes et captures réelles.
- Preuves : code initial, baseline, approbation, premier patch, deux erreurs, feedback, correction, tests finaux, diff Git, événements et empreintes. Les deux paquets de preuve sont séparés.

## Limites ouvertes et continuation

Quota quotidien : reprendre seulement après rétablissement du quota, avec le moteur et les paramètres figés. Arrêter le worker habituel avant le script séquentiel :

```powershell
.\.venv\Scripts\python.exe scripts/resume_frozen_campaign.py --approve-reviewed-plans
.\.venv\Scripts\python.exe scripts/summarize_reliability.py
```

La livraison précédente comptait 38 observations ; la reprise récente en a ajouté 6. Les 31 essais absents restent en attente après un nouveau TPD. Les corrections du produit ne sont pas mélangées à cette étude : le wrapper vérifie et utilise le moteur historique archivé. Le fichier resume_state.json mémorise l’état, le délai fournisseur et l’identifiant d’un essai en cours. Une sonde de quota, séparée des observations, précède toute nouvelle exécution.

## Démarrage et soutenance

Depuis %PROJECT_ROOT% : powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-LegacyPilot.ps1 lance backend, worker et frontend ; ajouter -Stop pour arrêter uniquement leurs processus enregistrés. Application : http://127.0.0.1:5173.

Livraison : FINAL_DELIVERY ; audit : FINAL_AUDIT.md ; acceptation : FINAL_ACCEPTANCE_REPORT.md. Installation portable : Install-LegacyPilot.ps1 et docs/INSTALLATION_FINALE.md ; revue humaine des ZIP : docs/DEVELOPER_REVIEW.md. Le projet indépendant legacy_inventory_python2.zip est absent et sa migration reste non validée. Une installation dans un nouveau dossier avec dépendances indépendantes a été vérifiée, mais pas un second ordinateur physique. Présentation : deliverables/presentation_soutenance_finale.pptx et .pdf ; guide du code réel : deliverables/guide_code_fichier_par_fichier.pdf et .docx ; script oral : deliverables/SCRIPT_SOUTENANCE.md.

Bottle, Click et Requests ont été étudiés statiquement dans docs/EXTERNAL_REPOSITORIES_STUDY.md : dépendances et lanceurs demandent une infrastructure distante isolée, revue et autorisée. RemoteRunner reste non opérationnel et non testé ; aucun fichier ni secret n’a été envoyé à un runner distant ou publié. PostgreSQL/Compose et la couverture des projets restent non validés. Les tests ne démontrent pas l’équivalence fonctionnelle complète.
