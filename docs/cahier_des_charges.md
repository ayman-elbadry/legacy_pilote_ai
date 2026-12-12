# Cahier des charges fonctionnel et technique

## Besoin

Moderniser progressivement du Python legacy en préservant les comportements couverts, avec validation humaine et preuves exportables. Le périmètre réellement implémenté est Python ; aucun support JavaScript, Java, PHP ou C# n’est revendiqué.

## Fonctionnalités

Import ZIP/GitHub public, workspace isolé, analyse Tree-sitter/AST, inventaire, risques, dépendances déclarées, plan LLM structuré, approbation, transformation mécanique puis réparation LLM, tests unittest via TestRunner configurable, checkpoints/rollback, mémoire, limites, pause/reprise/annulation, événements, interface et exports.

Les changements de comportement doivent être signalés au plan. Le moteur protège les fichiers de tests. Les tests d’un dépôt inconnu ne sont jamais exécutés sur l’hôte. Une exception explicite concerne uniquement les fixtures de développeur auditées et leurs variantes approuvées en mode local, sans prétendre à une isolation Docker et l’absence de baseline n’est jamais assimilée à un succès.

## Contraintes

FastAPI, Pydantic, SQLAlchemy, LangGraph, Tree-sitter, React/TypeScript/Vite, Tailwind, TanStack Query, Monaco, React Flow et Recharts. PostgreSQL prévu en Compose et SQLite local. Pas de clés côté client. Mono-opérateur local avec jeton API optionnel. Git local seulement, aucun push automatique.

## Acceptation

La validation finale exige une exécution réelle Groq/Ollama avec baseline et tests, via un runner approprié : fixtures approuvées en local sans Docker, conteneur ou service isolé pour les dépôts externes, des tests concordants et un scénario de feedback observé. Les tests de composants contrôlés, le build et les analyses statiques sont des preuves distinctes. Les critères non vérifiables doivent rester ouverts dans PROJECT_STATUS.md.

## Hors validation actuelle

Refactorisations générales de complexité, déduplication automatique, inférence de types, mise à niveau arbitraire des dépendances, génération complète de tests de caractérisation, comparaison de couverture de sandbox, multi-utilisateur, orchestration distribuée et déploiement Docker éprouvé.
