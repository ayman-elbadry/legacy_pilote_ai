# Agents, outils et mémoire

Chaque rôle hérite de BaseAgent : system prompt spécialisé, liste d’outils autorisés, validation Pydantic des décisions, limites d’itérations et de tokens. La sélection d’outils est une boucle bornée : le provider produit des ToolRequest structurées, les outils autorisés sont exécutés, leurs observations sont renvoyées au provider jusqu’à une décision finale.

L’analyste exécute scan_repository avant la première décision, puis peut demander un fichier, un parsing ou Ruff/Bandit. L’analyse statique est donc disponible même si le provider manque. Le planificateur reçoit l’inventaire, la baseline et les erreurs ; ses tâches sont vérifiées contre les fichiers autorisés et les dépendances topologiques. Les fichiers comportant des risques sémantiques détectés exigent un acquittement humain.

Le transformateur utilise d’abord Fissix pour les changements mécaniques. Après un échec, il reçoit le feedback et la mémoire des patches refusés ; il propose des modifications à contexte exact. Toutes les modifications sont validées avant le premier enregistrement. Les réécritures de tests sont interdites dans cette version ; la génération contrôlée de nouveaux tests de caractérisation reste à implémenter.

Le vérificateur exécute les tests uniquement en conteneur. Les verdicts sont imposés par les preuves déterministes. Son rôle LLM sert à demander des analyses complémentaires et proposer réparation ou replanification en cas d’échec. Il ne peut pas remplacer un échec par un succès sur simple déclaration.

## Mémoire et budgets

MigrationState conserve plan, tâches, baseline, erreurs, tokens, checkpoints, changements et verdicts. Les décisions d’agent sont aussi enregistrées dans agent_memories et relues lors des décisions suivantes. Le transformateur reçoit les patches échoués ; cette mémoire a donc un effet sur les entrées du prochain appel LLM. Elle n’assure pas qu’un modèle produira un patch différent ; une détection des erreurs répétées et des limites strictes arrêtent les boucles.

La taille UTF-8 des prompts donne une borne conservatrice du nombre de tokens d’entrée. La sortie est réservée avant l’appel ; la consommation déclarée par le provider est enregistrée. Les durées sont cumulées par segment de worker ; les temps d’attente d’approbation ne consomment pas le budget actif. Les limites d’appel réseau sont aussi des timeouts HTTP.

Les journaux exposent outils, décisions synthétiques, preuves et erreurs, sans raisonnement interne privé. README et commentaires sont explicitement qualifiés de données non fiables dans les prompts.

## Outils implémentés

| Rôle | Outils autorisés |
| --- | --- |
| Analyste | scan_repository, read_source_file, parse_with_tree_sitter, run_static_analysis |
| Planificateur | read_source_file, parse_with_tree_sitter |
| Transformateur | read_source_file, parse_with_tree_sitter, deterministic_migration, apply_patch |
| Vérificateur | run_unit_tests, read_source_file, run_static_analysis |

Git et la sandbox sont orchestrés par les nœuds de confiance du graphe. Il n’existe pas d’outil shell arbitraire. Les fonctions/classes/imports sont extraits par Tree-sitter dans les résultats de parsing ; ils ne disposent pas tous d’un endpoint d’outil indépendant.
