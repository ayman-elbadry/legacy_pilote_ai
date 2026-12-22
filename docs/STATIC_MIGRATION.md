# Migration statique et validation dynamique

La migration statique est un mode du graphe existant, pas un runner local permissif. Le champ API `MigrationCreate.validation_mode` vaut `dynamic` par défaut ou `static` sur choix explicite. L’interface conserve les deux parcours. `POST /migrations/{id}/fork-static` crée une nouvelle copie liée au même original, puis la place dans la file persistante ; il ne change pas l’autorisation du run dynamique précédent.

```mermaid
flowchart TD
    I[Original ZIP et manifeste SHA-256] --> W[Workspace indépendant]
    W --> M{Mode explicite}
    M -->|statique| A[Tree-sitter + Legacy Analyst / Groq]
    A --> B[Baseline absente : événement tests_run = 0]
    B --> P[Migration Planner / Groq + restriction des fichiers protégés]
    P --> H[Interruption LangGraph : approbation humaine]
    H --> T[Fissix + Code Transformer / Groq]
    T --> V[AST + Regression Verifier / Groq]
    V -->|défaut concret| T
    V -->|tâches contrôlées| C[Candidat UNVALIDATED / verdict INCONCLUSIVE]
    M -->|dynamique| R[Runner et contrôle des empreintes autorisées]
    R --> O[Baseline Python 2 réelle]
    O --> D[Plan approuvé puis transformation]
    D --> E[Tests Python 3 + feedback + contrôle global]
```

## Garanties appliquées par le produit

- Le worker impose `StaticAnalysisRunner` pour le mode statique, même si un appelant lui fournit un autre runner. `WorkflowContext` retire `run_unit_tests` du catalogue ; l’outil d’analyse est remplacé par une inspection sans subprocess.
- `inspect_static` lit les fichiers, appelle Tree-sitter et `ast.parse` ; il n’importe pas les modules applicatifs. L’inventaire des méthodes unittest provient des symboles syntaxiques, sans découverte/import unittest.
- Les tâches restent limitées aux fichiers applicatifs existants. Pour un plan statique mixte, le moteur restreint le périmètre modifiable et enregistre les tâches avant/après avec les tests devenus références en lecture seule. Une tâche ne visant que des tests ou contenant un chemin inconnu est refusée ; le comportement dynamique de refus est inchangé.
- Le graphe interrompt toujours avant les transformations pour l’approbation humaine. Les contrôles de patch continuent d’interdire les modifications des tests originaux.
- Fissix prépare les adaptations des tests dans un dossier séparé avec manifeste. L’export conserve les originaux et n’accorde aucune autorisation d’exécuter leurs copies.
- `finalize_static` impose `INCONCLUSIVE`, `global_tests=null` et `functional_validation=not_performed`. Un candidat prêt n’est jamais un résultat fonctionnel PASSED.
- Le budget et les tokens sont cumulatifs à la reprise. Les observations et décisions obtenues dans un nœud interrompu sont conservées. La réutilisation d’un plan précédemment rejeté exige des empreintes sources identiques et l’absence de transformation ; elle produit un événement, sans simuler un nouvel appel.

## Contexte et limites

Les faits structurels, lectures d’outils, contrats de tests et sources transmis au fournisseur sont bornés et explicitement marqués lorsque tronqués. Les résultats complets restent dans les événements. Une revue LLM sur des extraits peut manquer un défaut : elle ne démontre ni l’équivalence, ni la résolution effective des imports, ni le bon comportement Tkinter, SQLite ou CSV. Les assertions et baselines historiques sont des documents de référence, pas des preuves d’exécution de cette migration.

Sur le run LegacyStock, les premières revues ont réellement commis deux types d’erreurs : affirmer que `/` conserve une division entière, puis confondre des extraits de classes et des lignes supprimées de diff avec le code actuel. Les prompts précisent désormais les règles de division et la provenance des extraits, les fichiers à division sont prioritaires dans le contexte, et les tests originaux sont explicitement désignés comme contrats Python 2 en lecture seule. Les cinq corrections de division ont ensuite été proposées par Groq. Ces améliorations ne rendent pas le jugement LLM infaillible. Le mode statique reste INCONCLUSIVE et conserve les rapports/tentatives précédents.

Le budget approuvé peut être enregistré par le champ `token_budget` de l’approbation humaine, dans `approved_token_budget`. `WorkflowContext` crée une configuration effective pour ce seul run ; le défaut global et les autres migrations restent inchangés. Ce plafond cumule les consommations et ne modifie aucun quota fournisseur. La commande Réessayer sur un candidat reprend l’intégration déjà approuvée et conserve l’ancien rapport, sans autoriser d’exécution.

Les opérations `ctypes`/`subprocess` de LegacyStock restent couvertes par la politique existante. La classification des méthodes ne permet pas d’autoriser automatiquement 53 méthodes en ignorant l’import sensible du module. Le GUI nécessite en plus une session Windows adaptée. Aucune solution isolée disponible n’a été validée sur ce poste ; le runner distant reste préparatoire. Aucun fichier n’a été publié et aucune installation n’a été effectuée pour cette évolution.

## Fichiers principaux

| Fichier | Responsabilité |
|---|---|
| `backend/app/workers/worker.py` | Choix forcé du runner statique |
| `backend/app/workflows/context.py` | Outils disponibles, intégrité, budgets |
| `backend/app/workflows/migration_graph.py` | Branches sans baseline/exécution, approbation, reprise |
| `backend/app/tools/static_migration.py` | Inspection, classification, contexte borné, finalisation |
| `backend/app/agents/migration_planner.py` | Périmètre des tâches et restriction des tests |
| `backend/app/agents/code_transformer.py` | Fissix et propositions Groq dans la copie |
| `backend/app/agents/regression_verifier.py` | Revue statique séparée des verdicts dynamiques |
| `backend/app/services/migration_service.py` | Fork lié, rapport et export explicitement non validé |
| `frontend/src/components/MigrationMode.tsx` | Choix de poursuite et avertissement du mode |
| `frontend/src/components/TestProfile.tsx` | Inventaire conservé et exigences d’isolation |

Parcours reproductible et captures : [TEST_LEGACYSTOCK.md](../TEST_LEGACYSTOCK.md). Les résultats réels sont datés dans `runtime/static-migration-20261217/`, distincts des tests unitaires avec fournisseur de test.
