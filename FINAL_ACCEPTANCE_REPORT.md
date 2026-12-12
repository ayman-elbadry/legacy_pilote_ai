# FINAL ACCEPTANCE REPORT — 11 décembre 2026

Ce rapport distingue produit, migrations Groq réelles, doublures de tests et étude historique. Un blocage ne vaut jamais succès.

| Fonctionnalité | Statut | Preuve et portée |
|---|---|---|
| Quatre agents, Groq et boucle de correction semantics | IMPLEMENTED_AND_TESTED | Groq réel fbed1196-31e8-4681-8032-d64f7940731c : baseline 3, deux régressions, correction et global PASSED ; 6328 tokens déclarés. |
| LangGraph, approbation, limites, reprise, rollback | IMPLEMENTED_AND_TESTED | Tests réels/doublures identifiés dans la suite ; interruption et limites testées. Atomicité distribuée non garantie. |
| Runner local et provenance des fixtures | IMPLEMENTED_AND_TESTED | Interpréteurs réels Python 2.7.18/3.14 ; empreintes et variantes contrôlées, code inconnu refusé. |
| Revue humaine d’un nouveau ZIP | PARTIAL | CLI interactive, registre signé et parcours d’attente testés sur sources développeur ; aucune vraie revue humaine du projet indépendant absent. |
| Projet moyen : mécanique et tests | IMPLEMENTED_AND_TESTED | Test développeur à 30 modules/classes et 30 tests, vraie baseline/cible, Fissix, attente/reprise/export ; aucun LLM dans ce test. |
| Projet moyen indépendant avec quatre agents Groq | BLOCKED | legacy_inventory_python2.zip absent ; aucune réussite garantie ni correction précalculée. |
| Imports ZIP, Tree-sitter, sécurité et lecture de code | IMPLEMENTED_AND_TESTED | Imports réels et refus malveillants automatisés ; inventaire et code consultables sans exécution inconnue. |
| Import GitHub public | IMPLEMENTED_AND_TESTED | Import réseau réel du commit historique Bottle, inventaire sans exécution ; aucun processus de test externe lancé. |
| Dashboard, six onglets et Research Lab | IMPLEMENTED_AND_TESTED | Parcours Chromium réels avec données enregistrées, dénominateurs et essais non exécutés. |
| Exports ZIP, JSON, PDF et dépôt original | IMPLEMENTED_AND_TESTED | Téléchargements navigateur et vérification du contenu ZIP ; originaux préservés. |
| SQLite, jobs et redémarrage | IMPLEMENTED_AND_TESTED | Concurrence contrôlée sur SQLite ; arrêt/redémarrage réel avec conservation d’un projet importé. |
| Installateur et démarrage dans un nouveau dossier | IMPLEMENTED_AND_TESTED | Dépendances indépendantes, build et trois services testés ; mêmes prérequis système et même PC. |
| Installation sur un autre PC physique | IMPLEMENTED_NOT_TESTED | Procédure portable fournie ; Python 3.14, Node, Git, interpréteur Python 2 et clé Groq à fournir par le professeur. |
| Campagne répétée de 75 observations | PARTIAL | 44 réalisées, 31 absentes, quota TPD ; moteur historique conservé ; aucun résultat fabriqué. |
| Ollama réel | BLOCKED | Service localhost indisponible et aucun modèle installé ; alternative implémentée, intégration réelle non validée. |
| RemoteRunner / dépôts externes en isolation | BLOCKED | Infrastructure distante non connectée et non testée ; aucune publication ni transmission de secret. |
| Docker optionnel / PostgreSQL | IMPLEMENTED_NOT_TESTED | Conservés, sans priorité ni validation sur cette machine. |
| Java, JavaScript, PHP, C# | NOT_IMPLEMENTED | Périmètre livré : Python 2.7 vers Python 3, ZIP et GitHub public ; bibliothèque standard et unittest. |

## Validations exécutées

Backend : 151 réussis, 0 échecs ; couverture mesurée 88.54 % hors worker et processus fils. Frontend : 11 tests réussis. Chromium : 7 parcours réussis. Build et Ruff réussis. Les tests du produit utilisent des doublures quand indiqué ; la migration live Groq est documentée séparément. Les avertissements LangSmith et de taille du module Monaco restent présents.

Sources : reports/backend-tests.xml, coverage.json, vitest-results.json, playwright-results.json, clean-install-validation.json, product-live-validation.json et FINAL_AUDIT.md.

## Les vingt scénarios d’acceptation

| N° | Scénario | Preuve et méthode |
|---:|---|---|
| 1 | Démarrage complet | reports/launcher-validation.json ; clean-install-validation.json |
| 2 | Import fixture | tests API/runners ; import réel dans installation propre |
| 3 | Import ZIP valide | parcours Chromium workspace et final-audit |
| 4 | Refus ZIP dangereux | tests security et final_audit : liens, traversal, taille, doublons, caractères et conflits |
| 5 | Analyse multifichier | 30 modules du test développeur ; 34 fichiers Bottle analysés sans exécution |
| 6 | Plan valide | tests du planificateur et plan Groq réel conservé |
| 7 | Approbation et reprise | tests LangGraph ; approbation de plan réelle semantics ; revue de variante contrôlée dans test moyen |
| 8 | Migration réussie | reports/product-live-validation.json : vrai Groq |
| 9 | Régression réelle | deux divisions échouées dans semantics et test runner réel |
| 10 | Correction Groq | code et événements de semantics_product_audited |
| 11 | Vérification finale | mêmes trois IDs de tests, PASSED global réel |
| 12 | Échec et rollback | tests workflow/tools avec fournisseur et runner contrôlés ; Git réellement restauré |
| 13 | Quota atteint | journaux réels TPD de la campagne, état de reprise conservé |
| 14 | LLM invalide | tests providers/reliability avec réponses HTTP/JSON contrôlées |
| 15 | Reprise interruption | tests workflow ; restauration des compteurs et des tests observés |
| 16 | Annulation | tests API/workflow, contrôle coopératif ; pas de promesse de coupure immédiate d’un appel en cours |
| 17 | Variante non auditée | tests runner et attente du vrai snapshot à 30 modules |
| 18 | Téléchargement | trois téléchargements Chromium et contenu ZIP vérifié |
| 19 | Original préservé | comparaison du projet développeur original avant/après et workspace séparé |
| 20 | Redémarrage sans perte | arrêt/redémarrage réels du dossier propre et lecture de la migration live après redémarrage |

## Installation, démarrage et reprise

Depuis le dossier extrait des sources :

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Install-LegacyPilot.ps1
# Renseigner la clé et le modèle Groq dans le .env privé.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-LegacyPilot.ps1
# Interface : http://127.0.0.1:5173
# Arrêt :
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-LegacyPilot.ps1 -Stop
# Campagne historique seulement, après arrêt des services :
.\.venv\Scripts\python.exe scripts/resume_frozen_campaign.py --approve-reviewed-plans
```

## Actions manuelles et limites ouvertes

Fournir les prérequis système et sa propre clé Groq. Effectuer la vraie revue du projet indépendant dès qu’il est disponible, puis des variantes exactes avant toute exécution. Reprendre les essais absents quand le fournisseur le permet, sans modifier le moteur figé. Valider une infrastructure distante avant tout dépôt nécessitant isolation. Lire docs/DEVELOPER_REVIEW.md et docs/INSTALLATION_FINALE.md. La sécurité locale n’est pas une sandbox et les tests ne prouvent pas une équivalence complète. Aucun fichier ni dépôt n’a été publié ou envoyé au professeur.

## Chemins absolus des livrables

- `%PROJECT_ROOT%\FINAL_DELIVERY`
- `%PROJECT_ROOT%\FINAL_DELIVERY\LegacyPilot-AI-source.zip`
- `%PROJECT_ROOT%\deliverables\rapport_academique_final.pdf`
- `%PROJECT_ROOT%\deliverables\rapport_academique_final.docx`
- `%PROJECT_ROOT%\deliverables\presentation_soutenance_finale.pptx`
- `%PROJECT_ROOT%\deliverables\presentation_soutenance_finale.pdf`
- `%PROJECT_ROOT%\deliverables\rapport_pedagogique.pdf`
- `%PROJECT_ROOT%\deliverables\guide_code_fichier_par_fichier.pdf`
- `%PROJECT_ROOT%\deliverables\defense\demonstration-hors-ligne.html`
- `%PROJECT_ROOT%\docs\INSTALLATION_FINALE.md`
- `%PROJECT_ROOT%\FINAL_AUDIT.md`
