# Installation Windows vérifiée, sans Docker obligatoire

Extraire l’archive des sources dans le dossier de son choix. Aucun emplacement `%PROJECT_ROOT%` n’est requis par les scripts de lancement ou d’installation. Les chemins personnels présents dans les anciennes preuves locales décrivent l’environnement de mesure ; ils ne sont pas une configuration à recopier.

Prérequis à installer séparément : Python **3.14** (syntaxe du backend réellement testée), Node.js **20 ou supérieur** avec npm, et Git. L’environnement validé utilise Python 3.14.0 et Node 23.11.1 sous Windows. Le script vérifie leur disponibilité ; il n’installe pas de logiciel système et ne modifie pas le PATH. PowerPoint est utile pour éditer les slides, mais n’est pas nécessaire à l’application.

Dans PowerShell, depuis le dossier extrait :

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Install-LegacyPilot.ps1 -ValidateOnly
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Install-LegacyPilot.ps1
```

L’installation crée `.venv`, installe les versions du backend et de ses outils sous contraintes de `backend/requirements-lock.txt`, exécute `npm ci --legacy-peer-deps` à partir du lockfile, construit le frontend et initialise les répertoires et SQLite. Un `.env` existant est préservé. Un nouveau `.env` est créé depuis `.env.example`, sans clé.

Renseigner manuellement **GROQ_API_KEY** et un **LLM_MODEL** disponible pour son compte Groq. Une absence de clé, un modèle inaccessible ou un quota épuisé produisent un blocage explicite. Aucun mock ne remplace automatiquement le fournisseur. Les dépendances se téléchargent depuis les registres ; les caches de téléchargement peuvent accélérer l’installation, mais ni le venv ni node_modules du développeur ne sont livrés.

Pour une baseline Python 2, installer séparément Python **2.7.18** si absent, après décision de l’opérateur, depuis [la publication officielle Python](https://www.python.org/downloads/release/python-2718/). Configurer `PYTHON2_PATH` et `PYTHON3_PATH` dans `.env`. Le script détecte le dossier utilisateur dédié `LegacyPilot Python27` lorsqu’il existe. Il ne modifie pas Python 3, n’installe pas Python 2 silencieusement et ne prétend pas sécuriser Python 2, obsolète. Sans interpréteur adapté, la baseline reste BLOCKED.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-LegacyPilot.ps1
```

Interface : http://127.0.0.1:5173 ; API : http://127.0.0.1:8000/docs. Le backend, le worker et Vite démarrent ensemble, liés à l’interface locale. Les journaux sont sous `runtime\launch-logs`. L’application est destinée à un opérateur local ; elle n’est pas un service public multiutilisateur.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-LegacyPilot.ps1 -Stop
```

Un port occupé provoque un message et aucun processus étranger n’est arrêté. Seuls les processus enregistrés avec leurs dates de création sont arrêtés. Ne pas lancer deux copies du worker sur la même base pendant une campagne séquentielle. La pause est coopérative aux frontières des nœuds : un appel ou test en cours doit terminer ou atteindre son délai.

## Portée réelle de l’installation propre

Une installation a été effectuée dans `runtime/clean-install-audit` sans copier le `.env` privé, le venv ou node_modules de l’original. Les dépendances ont été installées à nouveau et alignées avec les contraintes exactes, le build a réussi, les trois services ont démarré et un projet importé a persisté après arrêt/redémarrage réel. Preuve : `reports/clean-install-validation.json`. Les dépendances système existantes et le cache de téléchargement du même PC sont utilisés ; un second ordinateur physique n’a pas été testé. Le test propre n’a transmis aucune clé Groq.

## Reprendre la campagne historique sans changer son moteur

Les corrections du produit ont changé le moteur. La campagne historique conserve ses sources et conditions dans `experiments/reliability-v2/engine_snapshot.zip`. Après arrêt des services, utiliser **le wrapper du moteur figé**, qui vérifie les empreintes et reprend uniquement les essais absents :

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-LegacyPilot.ps1 -Stop
.\.venv\Scripts\python.exe scripts/resume_frozen_campaign.py --approve-reviewed-plans
.\.venv\Scripts\python.exe scripts/summarize_reliability.py
```

`--prepare-only` vérifie le moteur historique sans appel fournisseur. Ne pas modifier son manifeste ou ses paramètres, ni remplacer les résultats par ceux du moteur corrigé. Le fichier de reprise conserve le délai de quota et les observations ; il ne crée pas une tâche planifiée automatique.
