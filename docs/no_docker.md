# Exécution Windows sans Docker

État vérifié le 10 décembre 2026. Le projet existant est conservé : quatre agents, LangGraph, Tree-sitter, Fissix, Groq, FastAPI, React, SQLite, mémoire persistante, checkpoints et rollback Git.

## Interpréteurs

Python 3.14.0 et Python 3.10 existants n’ont pas été remplacés. Python 2.7.18 a été installé **après accord explicite de l’utilisateur**, pour cet utilisateur, dans `%LOCALAPPDATA%\LegacyPilot Python27\python.exe`. Le PATH et les associations de fichiers n’ont pas été changés.

L’installeur officiel `python-2.7.18.amd64.msi` a une signature Authenticode valide de Python Software Foundation. Le MD5 publié correspond à `a425c758d38f8e28b56f4724b499239a`. Cette somme contrôle le téléchargement ; la signature authentifie l’éditeur.

Sur une autre machine : ouvrir [la version officielle Python 2.7.18](https://www.python.org/downloads/release/python-2718/), choisir **Windows x86-64 MSI installer**, vérifier sa signature dans Propriétés > Signatures numériques, choisir une installation pour l’utilisateur et un dossier dédié. Désélectionner l’ajout au PATH et les associations. Ne pas désinstaller Python 3. Python 2 est en fin de vie : ce projet le réserve aux petites fixtures approuvées, sans installation de bibliothèques supplémentaires.

```powershell
& "$env:LOCALAPPDATA\LegacyPilot Python27\python.exe" --version
.\.venv\Scripts\python.exe --version
py -0p
```

## Configuration

Conserver le fichier `.env` existant. Ne pas remplacer sa clé Groq et ne pas l’insérer dans le frontend ou dans un rapport.

```dotenv
TEST_RUNNER=local
PYTHON2_PATH=%USERPROFILE%/AppData/Local/LegacyPilot Python27/python.exe
PYTHON3_PATH=%PROJECT_ROOT%/.venv/Scripts/python.exe
TEST_TIMEOUT_SECONDS=20
TRUSTED_FIXTURES_ONLY=true
LLM_MAX_OUTPUT_TOKENS=2048
LLM_RATE_LIMIT_RETRIES=3
```

Adapter les chemins sur un autre ordinateur. `/api/v1/settings` expose les versions réellement interrogées et les limites du runner, sans la clé. Relancer API et worker après un changement de configuration. Le défaut du code sans `.env` est `static`, sans exécution. `.env.example` propose `local` pour la démonstration. Mettre `TRUSTED_FIXTURES_ONLY=false` **bloque** le runner local ; cela n’autorise jamais tous les dépôts.

## Démarrage et essai

Suivre les trois terminaux du README : API, worker, React. Ouvrir `http://127.0.0.1:5173/new`, cliquer **Fixture approuvée**, sélectionner **semantics**, puis lancer l’analyse. Examiner l’analyse, la baseline et le plan, cocher l’acceptation des risques et approuver. Les onglets Agents, Diff et Vérification conservent les erreurs et corrections.

Pour le chemin CLI, arrêter d’abord le worker habituel : le script traite lui-même ses jobs avec le service, le worker et le graphe de production. L’API et React peuvent rester ouverts. Ne pas lancer ce script et le consommateur de file simultanément.

```powershell
.\.venv\Scripts\python.exe -m scripts.run_trusted_migration --fixture semantics --configuration C --approve-reviewed-plan
```

L’option d’approbation est explicite, réservée à un développeur qui a examiné l’audit et les fichiers du plan ; l’interface conserve son approbation humaine. Un import ZIP, même appelé `semantics.zip` et contenant les mêmes octets, ne reçoit pas cette autorisation.

## Politique de confiance

`datasets/trusted_fixtures.json` décrit cinq fixtures de développeur : calculator, products, files, imports, semantics. L’audit examine le contenu original et des variantes sources précises. Les tests doivent conserver leur empreinte exacte après normalisation UTF-8 et des fins de ligne. Les variantes permises sont énumérées dans `datasets/approved_variants/` et comparées par empreinte d’AST ; des commentaires ou espaces différents ne changent pas l’autorisation. Ce n’est **pas** une heuristique qui accepterait n’importe quel AST jugé « simple ».

Chaque exécution vérifie l’origine `trusted-fixture:…`, le projet original, le workspace, le manifeste, l’inventaire exact et le code. Une copie temporaire est vérifiée à nouveau immédiatement avant exécution. Tout fichier supplémentaire, test modifié, lien, jonction Windows ou variante non auditée entraîne `BLOCKED`. Les changements LLM ne sont jamais ajoutés automatiquement à l’audit. `scripts/audit_fixtures.py` est un outil de maintenance après revue du code, pas une API d’auto-approbation.

Les commandes utilisent une liste contrôlée, `shell=False`, un timeout, la capture stdout/stderr, des options Python qui désactivent le site utilisateur et un environnement minimal sans clé Groq. Aucune dépendance n’est installée automatiquement.

**subprocess, venv, les empreintes et un dossier temporaire ne constituent pas une isolation de sécurité équivalente à Docker.** Le processus conserve les droits de l’utilisateur Windows, sans isolation du disque, réseau, CPU ou RAM. Le manifeste et l’application supposent un développeur et une machine de confiance. Un attaquant disposant des mêmes droits peut modifier ce mécanisme. Ces protections limitent les entrées exécutables ; elles ne transforment pas Windows en sandbox.

## Choix du runner

| Valeur | Comportement réel | Limite |
|---|---|---|
| `local` | Tests réels Python 2/3, fixtures approuvées uniquement | Pas d’isolation OS ; dépôt externe bloqué |
| `static` | Parsing sans exécuter le projet | INCONCLUSIVE, aucun test fonctionnel |
| `docker` | Implémentation Docker conservée | Moteur et images requis ; pas testés ici |
| `remote` | Contrat et proposition distante | BLOCKED, non connecté/non testé, aucun envoi |

Pour un dépôt inconnu, utiliser l’analyse statique ou préparer une exécution distante isolée. Voir [la proposition GitHub Actions](remote_execution.md). Aucun fichier ni dépôt n’a été publié.

## Incidents Groq et reprise

Pour une réponse 429, le provider attend le délai annoncé, au plus 60 secondes par attente et trois nouvelles tentatives par défaut. Il ne contourne pas les quotas. Une erreur persistante produit `blocked`, avec événement et bouton Reprendre. Les tokens déjà facturés restent comptés et le dernier patch est conservé lorsqu’un appel provider échoue, pour reprendre sa vérification. Les échecs de tâche déclenchent le rollback Git habituel. Budgets, pause et annulation restent coopératifs aux frontières des nœuds.

Une preuve absente n’est jamais remplacée par un résultat simulé. PASSED prouve seulement les comportements couverts par les tests.

Les résultats réellement observés avant une erreur de provider restent dans l’historique lors de la reprise, même si le nœud LangGraph n’avait pas encore terminé. Le test de reprise vérifie aussi la conservation du patch et des tokens déjà déclarés.


La livraison auditée ajoute un parcours de revue humaine pour les projets indépendants : voir DEVELOPER_REVIEW.md. L’autorisation de plan et l’autorisation d’exécution sont distinctes.
