# Installation actuelle

Pour la livraison auditée sans Docker, suivre [INSTALLATION_FINALE.md](INSTALLATION_FINALE.md). Les notes ci-dessous conservent les possibilités de l’architecture et ne remplacent pas les validations de la livraison.

# Installation, exploitation et reprise

Le README donne les commandes Windows et Linux. Les dépendances directes Python sont épinglées dans requirements.txt et requirements-dev.txt ; requirements.lock.txt conserve l’environnement Python exact de validation Windows. Le frontend utilise package-lock.json avec npm ci. Les images Docker sont des recettes à valider sur un hôte Docker ; aucune image n’a été construite sur cette machine.

## Windows sans Docker

Suivre [le guide détaillé sans Docker](no_docker.md) : installation Python 2.7 dédiée, variables .env, confiance et choix des runners. Docker est optionnel pour les fixtures approuvées. Les versions et capacités sont visibles dans Nouvelle migration.

## Stockage

DATA_DIR contient projects (imports originaux), workspaces (copies migrées), graph_checkpoints.sqlite et la base locale. Ne pas partager ces dossiers avec des utilisateurs non autorisés. Les imports originaux sont conservés. Une suppression de l’espace de données détruirait également les preuves et les possibilités de reprise ; aucune suppression automatique n’est proposée.

La base métier accepte `postgresql+psycopg://user:password@host/database`. Pour la créer via Alembic : `python -m alembic -c backend/alembic.ini upgrade head`. Le démarrage local crée aussi les tables manquantes pour faciliter la démonstration. Les futures évolutions de schéma devront utiliser des migrations explicites, plutôt qu’attendre de create_all une mise à jour du schéma.

## Reprise

Une approbation reprend le thread LangGraph existant par Command(resume=...). Une erreur de provider est enregistrée ; configurer le fournisseur, redémarrer le worker et cliquer Reprendre. Un job dont le heartbeat n’a pas été renouvelé depuis 60 secondes devient interrupted et sa migration blocked. Le bouton de reprise réexécute le dernier nœud non validé du graphe. Les opérations de transformation doivent donc être traitées comme potentiellement réexécutées ; les checkpoints Git restaurent la tâche en cas d’échec contrôlé.

La pause et l’annulation sont coopératives aux frontières des nœuds ; un conteneur déjà lancé est limité à 45 secondes, et un appel LLM à 60 secondes, avec au plus trois reprises 429 et des attentes de 60 secondes chacune par défaut. Le timeout local est configurable entre 1 et 120 secondes. Une extinction brutale au milieu d’un outil n’est pas une transaction distribuée : inspecter le workspace et le checkpoint avant une reprise critique.

## Compose

Définir POSTGRES_PASSWORD et DATA_HOST_PATH dans .env. Le chemin hôte doit désigner exclusivement les données LegacyPilot et être writable par uid 10001 du serveur API. Sous Linux : créer ce dossier et en attribuer les droits à l’utilisateur du conteneur selon votre politique. Ne pas utiliser un répertoire personnel entier. Le socket Docker est monté uniquement dans le worker de confiance ; aucun programme testé n’y accède.

Les images de test doivent être construites sur le même démon Docker que celui utilisé par le worker. SANDBOX_HOST_DATA_DIR traduit les chemins /data du worker vers le chemin hôte, pour les montages des conteneurs enfants. Pour une installation distante ou mutualisée, remplacer le contrôle par socket par un service d’exécution dédié et authentifié.

## Dépendances des projets importés

Le mode local utilise seulement les variantes de fixtures auditées et la bibliothèque standard. Le moteur ne fait pas de pip install arbitraire et ne lance jamais setup.py hors sandbox. Les dépendances doivent être fournies dans une image sandbox approuvée, construite avant l’exécution. Les images fournies ne contiennent que la bibliothèque standard. Un projet nécessitant pytest ou des dépendances externes peut donc être BLOCKED/FAILED plutôt que présenté comme compatible.
