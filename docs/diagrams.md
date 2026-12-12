# Diagrammes complémentaires

## Cas d’utilisation

```mermaid
flowchart LR
 U[Opérateur] --> I[Importer fixture approuvée, ZIP ou GitHub]
 U --> A[Consulter analyse et risques]
 U --> P[Approuver ou exclure des tâches]
 U --> C[Pause / reprise / annulation]
 U --> R[Consulter preuves et exporter]
 U --> E[Comparer expériences]
```

## Classes

```mermaid
classDiagram
 class BaseAgent {
   allowed
   tool(name, arguments)
   ask(state, payload, schema)
   decide(state, facts)
 }
 BaseAgent <|-- LegacyAnalyst
 BaseAgent <|-- MigrationPlanner
 BaseAgent <|-- CodeTransformer
 BaseAgent <|-- RegressionVerifier
 BaseAgent --> WorkflowContext
 WorkflowContext --> Store
 WorkflowContext --> LLMProvider
 WorkflowContext --> TestRunner
 TestRunner <|.. LocalPythonRunner
 TestRunner <|.. StaticAnalysisRunner
 TestRunner <|.. DockerRunner
 TestRunner <|.. RemoteRunner
 class LLMProvider {
   complete(system, payload, schema, max_tokens)
 }
 LLMProvider <|.. ChatProvider
 LLMProvider <|.. MockLLMProvider
 MigrationService --> Store
 MigrationService --> MigrationState
```

## Déploiement prévu

```mermaid
flowchart TB
 Browser[Navigateur local] --> Front[Nginx / React]
 Front --> API[Conteneur API]
 API --> DB[(PostgreSQL)]
 Worker[Worker de confiance] --> DB
 Worker --> Data[(Dossier DATA_DIR partagé)]
 API --> Data
 Worker --> Socket[Contrôle Docker]
 Socket --> Sandbox[Conteneur test non privilégié sans réseau]
 Worker --> Provider[Groq ou Ollama]
 Sandbox -. lecture seule .-> Project[Workspace du projet]
```

Le diagramme d’activité est le workflow dans architecture.md, qui décrit le runner configurable et la frontière locale de confiance. Toutes les sources Mermaid sont conservées en texte et ne représentent pas une preuve de déploiement exécuté.
