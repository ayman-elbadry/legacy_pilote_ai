# Migration de projets complets — interface et fonctionnement

Cette évolution du 17 décembre 2026 réutilise le moteur existant : quatre agents, LangGraph, Tree-sitter, Fissix, Groq, FastAPI, React/Monaco, SQLite, mémoire, worker et checkpoints Git. Elle ne constitue pas une migration manuelle de LegacyStock.

## Ouvrir la plateforme

Depuis la racine du projet :

```powershell
.\Start-LegacyPilot.ps1
```

Interface : [http://127.0.0.1:5173](http://127.0.0.1:5173). API : [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). Arrêt des seuls processus enregistrés par le lanceur : `Start-LegacyPilot.ps1 -Stop`. Les données et journaux sont conservés. Le lanceur gère les processus enfants transitoires de Vite sans supposer qu'ils existent encore après leur énumération.

La configuration des interpréteurs se trouve dans `.env`, via `PYTHON2_PATH` et `PYTHON3_PATH`. Aucun chemin propre à LegacyStock n'est codé dans le moteur. Sur le PC préparé, Python 2 a été configuré vers la copie portable vérifiée contenant Tkinter ; Python 3 et le PATH système n'ont pas été modifiés.

## Importer sans modifier l'original

1. Ouvrir **Nouvelle migration**.
2. Sélectionner ou déposer le ZIP. L'import public GitHub conserve la révision exacte résolue ; il ne publie rien. Les fixtures approuvées restent disponibles.
3. Cliquer sur **Importer et inspecter**. Cette étape ne crée pas de job de migration et n'exécute aucun code du projet.
4. Examiner le nom, la taille réelle, le nombre de fichiers, le langage, l'état du runner, la confiance, l'arborescence et les fichiers sources. Les ressources binaires sont conservées et identifiées, sans tentative d'exécution.
5. Configurer la version source, la cible Python 3, les objectifs et le nombre maximal de tentatives. Renommer la migration si nécessaire.
6. Cliquer sur **Démarrer l'analyse**. Un job SQLite est créé et le navigateur reçoit immédiatement l'identifiant de la migration ; le worker traite le workflow.

L'identifiant d'un import en cours de préparation est conservé pour la session du navigateur. Une fois le job créé, son état et sa progression dépendent de SQLite, pas de la page ouverte.

```text
runtime/
  projects/<project_id>/
    source.zip                 archive retenue ou snapshot de fixture
    project.json               manifeste de référence SHA-256
    original/...               fichiers originaux en lecture seule
  migrations/<migration_id>/
    workspace/...              copies indépendantes, dépôt Git initialisé
    checkpoints/index.json     références des checkpoints Git
    logs/events.jsonl          événements également persistés dans SQLite
    test_results/...           baseline et observations réelles
    report/report.json         rapport final lorsqu'il existe
  developer-reviews/...        dossiers à examiner, hors des workspaces
  _review_authority/...        autorité/signatures, non accessibles aux outils des agents
```

Une nouvelle migration du même projet crée un nouveau workspace. Les fichiers sont copiés par écriture de leurs octets, sans lien physique ou symbolique. Les liens sont également refusés par les outils de fichiers. Le contrôle d'intégrité intervient à la création, aux frontières du workflow et avant une validation finale ou un export. Les fichiers originaux reçoivent un attribut de lecture seule. Ces protections réduisent les erreurs accidentelles ; elles ne sont pas une isolation contre du code arbitraire exécuté avec les droits du même utilisateur.

Les projets importés avant cette évolution peuvent ne pas posséder de manifeste historique. Leur statut est explicitement `not_recorded`, sans inventer une empreinte antérieure.

## Comprendre les deux approbations

**Approuver le plan** sélectionne des tâches et accepte leurs risques. Cela n'autorise pas l'exécution locale de code.

**Autoriser du code** demande une revue indépendante des fichiers exacts et de leurs effets de bord. En mode local, un ZIP/GitHub non autorisé reçoit un inventaire Tree-sitter sans exécution, puis s'arrête en `awaiting_code_review`. L'interface permet de préparer le dossier de revue, lire les opérations signalées et ouvrir les différences.

Depuis un terminal humain, les commandes sont :

```powershell
.\.venv\Scripts\python.exe scripts/review_local_project.py prepare --project-id ID_DU_PROJET
.\.venv\Scripts\python.exe scripts/review_local_project.py approve --project-id ID_DU_PROJET
```

La seconde commande exige un terminal interactif, une identité et la saisie de l'empreinte exacte. Les agents n'ont pas cet outil et aucun endpoint HTTP ne délivre d'autorisation. La commande refuse le code dont les opérations sont classées comme nécessitant une isolation. Une lecture humaine ne contourne donc pas automatiquement ce refus.

Pour une variante créée par les agents, utiliser `--migration-id ID_DE_LA_MIGRATION`, après l'autorisation de l'original. Examiner le diff et les nouveaux octets. Cliquer ensuite sur **Reprendre** seulement si l'autorisation a effectivement été enregistrée. Chaque nouvelle version non auditée s'arrête à nouveau avant les tests locaux.

## Copies mécaniques des tests

Les agents ne peuvent pas modifier les tests originaux, leurs assertions ou leurs attentes. Le dossier de revue peut contenir `tests-python3/` et `test-copies.json`, générés par les fixers Fissix génériques sur des copies distinctes. Ils ne sont pas injectés dans l'original ni dans ses tests protégés.

Après examen distinct, l'opérateur peut ajouter `--include-mechanical-tests` à la commande `approve`. Une confirmation supplémentaire est requise. Le registre signé lie les octets originaux, les octets adaptés et la version exacte du workspace. Le runner ne les utilise qu'après ces contrôles, dans son snapshot temporaire. L'export validé utilise ces mêmes copies et documente leurs empreintes.

Une adaptation Fissix traite la syntaxe et certains imports/API usuels ; elle ne garantit pas la compatibilité de tout le code d'infrastructure des tests. Par exemple, les contrats bytes/texte des lecteurs CSV doivent être examinés. Aucun échec de ce type n'est masqué ou remplacé par une assertion plus permissive. Si une adaptation requiert autre chose que les copies mécaniques prises en charge, elle reste à traiter explicitement et à valider séparément.

## Tâches multifichiers et corrections

- Tree-sitter construit l'inventaire global, les symboles, les risques et le graphe des imports. L'analyste et le planificateur reçoivent un résumé borné et peuvent demander les modules pertinents.
- Les tâches peuvent avoir une phase `syntax`, `imports`, `semantics` ou `integration` et une validation `syntax`, `targeted` ou `global`.
- Une étape de conversion syntaxique peut être acceptée comme `converted` si les fichiers se parsènt. Elle n'est pas déclarée fonctionnellement réussie et n'exécute pas une application encore partiellement incompatible.
- Si un plan ne comporte aucun contrôle global, le moteur ajoute une porte d'intégration explicite, présentée dans le plan à approuver.
- Les tests ciblés doivent nommer de vrais fichiers de tests revus. Ils ne remplacent jamais la validation globale obligatoire.
- Fissix utilise le contexte du fichier pour les imports de packages et les correspondances Tkinter usuelles. Les décisions sémantiques comme la division, l'encodage ou SQLite restent vérifiées par les tests et, si nécessaire, corrigées par le LLM.
- Le feedback, les patches précédents et la mémoire sont conservés. Les requêtes de correction sélectionnent un contexte borné, en privilégiant les fichiers du traceback ; elles n'envoient pas systématiquement toute l'application.
- Un rollback est enregistré avec son checkpoint. Les différences historiques restent consultables et sont marquées comme annulées. Une vérification globale réellement réussie reste nécessaire pour le statut `completed`.

## Suivre, interrompre et reprendre

Le workspace affiche le projet, les versions, les fichiers, les tâches traitées, les quatre rôles, les tentatives, les tokens mesurés, les appels LLM enregistrés et le temps actif. La barre utilise les tâches effectivement terminées ; elle n'est pas une animation ou une durée estimée.

Le journal est chargé progressivement par identifiant d'événement. Il conserve les outils, tests, erreurs, corrections et rollbacks. Les champs de credentials, tokens connus et raisonnements privés ne sont pas des informations à afficher.

**Pause** prend effet à une frontière sûre. **Reprendre** utilise les checkpoints après une pause, un blocage fournisseur ou une revue enregistrée. **Annuler** conserve les originaux et les journaux. **Réessayer la tâche**, après un échec ou un résultat incomplet, conserve la baseline et le plan, puis reprend la tâche concernée avec une nouvelle limite bornée de tentatives ; il ne relance pas automatiquement toute l'analyse.

Un quota fournisseur est enregistré avec sa cause et son éventuel délai. Aucune rotation de clé ni contournement n'est utilisé. Le worker conserve les états après interruption et signale l'expiration d'un heartbeat. Avant une reprise, il vérifie les commits Git sauvegardés ; une transformation interrompue est restaurée à sa frontière avant rejeu. Si aucun checkpoint LangGraph n'avait encore été créé, le précontrôle reprend depuis l'état SQLite. Un workspace incohérent ou un checkpoint absent provoque un arrêt explicite ; un échec de rollback est consigné sans annoncer une restauration réussie. Une nouvelle requête reste soumise aux budgets et aux contrôles de confiance.

## Résultats et téléchargements

La page Diff contient les arbres original/courant, Monaco et les tentatives historiques avec tâche, agent, explication, lignes modifiées et vérification disponible. Les détails plus anciens sans ces métadonnées ne sont pas reconstitués artificiellement.

Les téléchargements comprennent l'archive originale, le projet complet de travail, les rapports JSON/PDF, les résultats de tests, les traces expurgées et le diff Git. Les modules, données et ressources sont exportés avec le projet entier.

Un résultat non validé demande une confirmation dans l'interface et utilise un nom terminé par **PARTIAL-UNVALIDATED.zip**, ainsi qu'un fichier `VALIDATION_STATUS.txt` explicite. Un tel ZIP peut encore contenir du Python 2 ; il ne représente pas une application Python 3 fonctionnelle.

Le succès de la découverte unittest n'atteste pas à lui seul du bon fonctionnement des fenêtres. Les contrôles graphiques et la recette manuelle restent identifiés séparément comme non exécutés lorsqu'ils n'ont pas été réalisés.

## Cas LegacyStock réellement observé

L'archive indépendante a été importée dans la vraie interface Chromium : 48 fichiers, 24 fichiers Python. Son archive, ses sources et les empreintes incluses dans sa baseline ont été vérifiées. Le projet a été confié au vrai worker, puis arrêté à la revue de confiance. La page reste utilisable après actualisation et l'original se télécharge à l'identique.

**La migration Python 3 de LegacyStock n'a pas été exécutée.** Le dossier de revue signale 19 opérations nécessitant une isolation selon la politique conservée, notamment dans les pilotes de tests utilisant `subprocess` et `ctypes`. Aucun appel Groq, baseline de plateforme ou test cible n'a été lancé pour ce projet. Les 54 tests présents dans sa baseline fournie décrivent l'exécution antérieure de l'application indépendante, pas une nouvelle validation du moteur.

Le runner distant reste préparé et **non opérationnel/non validé**. Aucune publication ni transmission du projet à un service distant n'a été faite. Tant que ce blocage n'est pas résolu par un environnement approprié ou une décision de politique distincte et explicite, aucun `LegacyStock-Python3.zip` validé ne peut être livré honnêtement.

Preuve d'import : `reports/legacystock-platform-validation.json`. Captures réelles : `deliverables/screenshots/platform-20261217/`. Résultats des tests du produit : `runtime/platform-upgrade-20261217/`. Les études scientifiques et le moteur figé antérieurs ne sont pas remplacés par ces tests de produit.
