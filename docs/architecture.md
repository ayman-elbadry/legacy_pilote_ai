# Architecture technique

## Évolution projets complets — 17 décembre 2026

Le stockage ajoute `projects/<id>/source.zip`, `project.json` et `original/`, séparés de `migrations/<id>/workspace`. Les empreintes et copies indépendantes sont gérées par `services/project_storage.py`. Le contrôle des chemins refuse les liens physiques et symboliques. La vérification de l'original ne constitue pas une sandbox.

`MigrationService` conserve les jobs SQLite ; le worker poursuit le graphe existant. Les groupes peuvent être vérifiés syntaxiquement avant les tests ciblés ou globaux ; une porte d'intégration et la validation globale restent obligatoires. Les tests protégés ne sont jamais modifiables par un agent : `testing/test_adaptation.py` propose des copies Fissix séparées, autorisées uniquement par le registre signé de revue humaine. Le runner vérifie l'original, le workspace et les octets de son snapshot d'exécution.

Le frontend réutilise React Query, le polling, Monaco et React Flow. Les nouveaux composants séparent inspection d'import, arbres de fichiers, progression, différences et téléchargements. Les événements, checkpoints, tests et rapports ont aussi des preuves sur disque hors workspace. Les décisions de confiance restent hors des outils LLM et hors des endpoints d'autorisation HTTP.

Le parcours réel et ses limites sont détaillés dans [COMPLETE_PROJECT_MIGRATION.md](COMPLETE_PROJECT_MIGRATION.md). LegacyStock reste à la première revue de confiance ; aucune migration Groq de ce projet n'est revendiquée. Les sections suivantes décrivent l'architecture et les mesures historiques conservées.

Le [graphe Mermaid actuel](complete-project-workflow.mmd) est produit directement par `build_graph(...).get_graph().draw_mermaid()` ; sa génération n'exécute pas le projet importé. L'[empreinte des sources du produit](../reports/platform-source-sha256.json) distingue cette évolution du moteur figé des expériences antérieures.

Édition de fiabilité du 11 décembre : le schéma d’observation des analyste/vérificateur est séparé des tâches du planificateur ; les requêtes Groq JSON sont validées et reprises de façon bornée. Les petits sources sont fournis d’avance et seules les lectures sont mises en cache, jamais les processus de tests. La détection des risques tokenize est commune à C/D ; D retire l’arbre et l’outil Tree-sitter. Les protections locales et le manifeste de variantes restent inchangés. Les détails, paramètres figés et limites de la répétition sont dans le rapport académique final et experiments/reliability-v2/.

Le projet existant conserve FastAPI, React, SQLAlchemy/SQLite, quatre agents, LangGraph, Tree-sitter, Fissix et Groq. L’adaptation introduit `TestRunner` avec `run(root, version)` et `describe()`. Le choix provient de TEST_RUNNER dans .env.

```mermaid
flowchart TD
    UI[React : imports, plan, diffs, preuves] --> API[FastAPI et MigrationService]
    API --> Store[SQLite : états, événements, mémoire et jobs]
    Store --> Worker[Worker distinct]
    Worker --> Graph[LangGraph et checkpoints SQLite]
    Graph --> Analyst[Legacy Analyst : Tree-sitter et Groq]
    Analyst --> Baseline[Baseline Python 2]
    Baseline --> Planner[Migration Planner : Groq]
    Planner --> Approval[Interruption : approbation du plan]
    Approval --> Git[Checkpoint Git]
    Git --> Transformer[Code Transformer : Fissix puis LLM si correction]
    Transformer --> Verifier[Regression Verifier : tests Python 3]
    Verifier -->|feedback et mémoire| Transformer
    Verifier -->|échec répété| Rollback[Rollback Git et revue humaine]
    Verifier -->|succès| Final[Tests globaux et rapport]
    Baseline --> Runner[TestRunner configurable]
    Verifier --> Runner
    Final --> Runner
    Runner --> Local[LocalPythonRunner : versions auditées]
    Runner --> Docker[DockerRunner : option conservée]
    Runner --> Static[StaticAnalysisRunner : sans exécution]
    Runner --> Remote[RemoteRunner : non opérationnel]
```

## Responsabilités et persistance

L’API accepte les imports et met les demandes dans une file SQL durable. Le service crée une copie de travail et initialise Git. Le worker traite les jobs avec heartbeat. Le store conserve états JSON, décisions synthétiques, erreurs, observations et mémoire. Les checkpoints LangGraph SQLite reprennent le thread, dont l’interruption d’approbation via Command(resume=...). Git restaure les fichiers. Les deux stockages ne constituent pas une transaction distribuée.

L’analyste inventorie les fichiers et risques. Le planificateur crée des tâches et marque les modifications sémantiques à approuver. Le transformateur utilise d’abord Fissix, puis le LLM pour réparer à partir du feedback. Le vérificateur compare les mêmes identifiants de tests à une baseline réussie. Le verdict déterministe prévaut sur le texte du LLM. Son feedback inclut stderr et stdout. Les tests et fichiers hors périmètre restent protégés.

Chaque rôle a des outils autorisés avec contrats Pydantic. Les sorties LLM sont structurées ; le contenu du projet reste une donnée non fiable dans les prompts. Groq utilise par défaut JSON Object Mode, puis une validation Pydantic ; la soumission structurée forcée reste une option de compatibilité. Le provider mock est réservé aux tests du logiciel, jamais sélectionné dans .env.

## Frontière locale

L’import explicite d’une fixture vérifie son audit et attribue une provenance trusted-fixture:<id>. L’autorisation est liée au projet original, au workspace et au manifeste. Le worker confirme la provenance. Le runner vérifie l’inventaire exact, les tests inchangés et l’empreinte source originale ou l’AST d’une variante déjà auditée. Il copie ces fichiers dans un dossier temporaire, les vérifie à nouveau et lance l’interpréteur détecté.

Les commandes ont shell=False, timeout, capture des résultats et environnement minimal sans clé LLM. Cela n’isole pas le processus du système. Le mode local suppose un développeur et une machine de confiance. Les projets GitHub/ZIP inconnus sont bloqués avant exécution et ne deviennent pas fiables par leur nom ou leurs octets. Voir docs/no_docker.md pour les limites précises.

StaticAnalysisRunner ne lance pas le projet et retourne INCONCLUSIVE. DockerRunner conserve la politique conteneur, non vérifiée ici faute de Docker. RemoteRunner est préparé et explicitement non opérationnel ; aucun fichier n’a été envoyé.

## Configurations expérimentales

A : transformation LLM unique et comparaison déterministe. B : quatre rôles, une tentative sans réparation. C : quatre rôles avec feedback, mémoire, correction et replanification bornées. D : C avec Tree-sitter retiré de l’analyse et du catalogue d’outils. E : Fissix seul sans LLM. Les configurations utilisent les mêmes fixtures, tests et politiques de confiance.

## Limites

Mono-opérateur, API_TOKEN optionnel, service lié à localhost. PostgreSQL/Compose conservés comme options non validées ici. Pas d’installation automatique des dépendances des projets ; unittest uniquement. Pas de preuve d’équivalence hors tests ni de couverture mesurée pour les fixtures. Une erreur provider conserve le patch pour reprendre sa vérification ; un échec contrôlé de tâche restaure le checkpoint. Pause et annulation coopératives aux frontières des nœuds.


## Autorité de revue du produit audité

Un ZIP inconnu reçoit un inventaire statique sans exécution ni appel fournisseur avant autorisation. Une revue humaine interactive peut lier la provenance et les fichiers exacts à un registre HMAC privé hors workspace. Le plan de migration reste une approbation distincte. Une variante inconnue suspend le graphe à code_review, puis reprend au vérificateur après nouvelle autorisation. Les agents ne peuvent pas accorder cette autorisation. Le Mermaid complet réellement construit est deliverables/figures/langgraph_reel.mmd.

Les changements du produit ne modifient pas le moteur expérimental historique : scripts/resume_frozen_campaign.py vérifie son archive et reprend uniquement les essais absents. La migration Groq réelle du produit est conservée séparément sous experiments/product-audit.
