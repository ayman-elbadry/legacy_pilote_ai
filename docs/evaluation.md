# Évaluation scientifique sans Docker

> Cette page conserve le protocole de la première matrice de 25 observations. L’édition du 11 décembre, avec détection de risques commune à C/D, schémas et provider révisés, se trouve dans [les résultats de fiabilité](reliability_results.md), [l’analyse des causes](ROOT_CAUSE_ANALYSIS.md) et le rapport académique final distinct. Les limites historiques d’AST ci-dessous décrivent l’ancienne condition, pas la nouvelle détection tokenizer partagée. La nouvelle étude est partielle à cause du quota TPD.

Question : les outils, la mémoire et le feedback améliorent-ils la fiabilité par rapport au LLM seul ? H1 concerne les régressions, H2 les corrections, H3 Tree-sitter et H4 le coût en tokens/temps.

Le protocole fixe cinq fixtures auditées et cinq configurations A/B/C/D/E. Le modèle est qwen/qwen3.8-27b via Groq, température 0, maximum 30 000 tokens par run, 3 tentatives par tâche et 600 secondes par défaut. Les paramètres effectifs sont aussi enregistrés dans chaque rapport de la matrice. Ordre mélangé avec graine 26 ; une répétition. Les empreintes source et du manifeste sont conservées. Le pilote exploratoire est séparé de la matrice ; son provider a été ajusté en cours de reprise pour réduire les prompts répétés. Un formatage ultérieur du code ne change pas le comportement de la matrice chargée en mémoire.

A effectue un appel de transformation LLM et compare les tests ; B emploie les rôles sans réparation ni replanification ; C conserve feedback/mémoire/réparation ; D retire Tree-sitter et ses outils ; E utilise Fissix seul et aucun LLM. Tous suivent la même politique de provenance et les tests originaux. Les scripts ne fournissent pas les correctifs préaudités au modèle et n’auto-approuvent jamais ses nouvelles variantes. L’option explicite d’approbation développeur examine le périmètre du plan ; l’interface conserve sa validation humaine.

| Configuration | Observations | Succès | Bloqués | Régressions observées | Tentatives de correction | Tokens | Secondes* |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 5 | 3 | 1 | 1 | 0 | 4622 | 111.42 |
| B | 5 | 2 | 1 | 3 | 0 | 52188 | 520.53 |
| C | 5 | 1 | 4 | 3 | 2 | 42704 | 557.32 |
| D | 5 | 2 | 3 | 3 | 3 | 46715 | 504.28 |
| E | 5 | 2 | 0 | 3 | 0 | 0 | 38.01 |

Succès : verdict final PASSED avec baseline et tests concordants. Régression observée : vérification FAILED après baseline PASSED, sur les comportements testés. Blocage : outil, politique de confiance, provider ou budget empêchant de conclure. Tentatives de correction : essais après le premier, pas nécessairement réussis. Durées : horodatages réels de création et de mesure finale, attentes et frais de contrôle inclus ; tokens : compteurs réels et cumulés sur reprise. La couverture des fixtures et le coût monétaire restent inconnus.

Les variantes de code permises par l’audit peuvent bloquer des correctifs structurellement différents mais plausibles. Le LLM peut aussi ne pas converger dans la limite de sélection d’outils. Ne pas assimiler ces blocages à une régression ni ignorer leur fréquence dans le bilan. Le nombre de répétitions et le corpus ne justifient ni test de significativité ni généralisation. L’ablation AST-only possède un détecteur de patterns plus limité, ce qui confond une partie de H3.

Les dix observations statiques historiques sont conservées séparément dans static_results.csv. Les nouveaux résultats réels sont dans local_results.csv, local_summary.json et local-runs/. Le notebook exécute ces données séparément et illustre le pilote réel. Les tests du graphe avec doubles ne sont pas des observations scientifiques sur le LLM.

Bottle, Click et Requests restent disponibles à des commits précis avec licences/empreintes dans datasets/sources.json ; ils n’ont pas été exécutés localement. Leur validation exige une exécution distante isolée autorisée. RemoteRunner est préparé et non opérationnel ; aucun fichier n’a été transmis.

Le compteur moteur de cette version expérimentale perdait le temps avant approbation. Les données conservent cette valeur sous original_engine_recorded_seconds, mais les comparaisons utilisent les horodatages réels. La conservation du temps et des observations sur reprise a été corrigée et testée séparément après le démarrage de la matrice ; le processus de l’étude a conservé ses modules initiaux. Les requêtes échouées sans compteur ont une consommation de tokens inconnue.
