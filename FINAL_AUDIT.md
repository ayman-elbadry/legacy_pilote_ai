# FINAL AUDIT — 11 décembre 2026

Checkpoint avant modifications : tag `checkpoint-before-final-audit-20261211`, commit `302ff08`. Correctifs principaux : checkpoint local `88527d3`. L’architecture existante est conservée. L’audit couvre les modules backend/agents/outils/graphe, l’interface, les configurations, scripts, tests et preuves scientifiques ; le guide du code sert d’index fichier par fichier. Aucun problème CRITICAL exploitable n’a été établi dans ce périmètre ; cela ne prouve pas l’absence de vulnérabilités. Les problèmes HIGH sont traités en priorité.

## AUD-01 — HIGH — Mise en file non atomique

Description et cause racine : Le contrôle de statut, l’insertion du job et le statut queued utilisaient des transactions séparées : double soumission ou écrasement d’un état worker.

Fichiers concernés : repositories/store.py ; services/migration_service.py.

Solution proposée et correction appliquée : CAS du statut et insertion dans une seule transaction ; suppression du second changement de statut.

Validation : test_atomic_enqueue_prevents_concurrent_double_start : un seul job après deux soumissions synchronisées.

## AUD-02 — HIGH — Demandes de contrôle écrasables

Description et cause racine : Le worker pouvait remplacer pause_requested/cancel_requested par running ; une fin de nœud pouvait laisser une annulation tardive sans conclusion.

Fichiers concernés : repositories/store.py ; workers/worker.py.

Solution proposée et correction appliquée : Conserver les demandes de contrôle au démarrage ; conclure cancelled après le retour du graphe si nécessaire.

Validation : Tests existants de pause, reprise et annulation ; suite backend intégrale.

## AUD-03 — HIGH — ZIP sans chemin de revue

Description et cause racine : Le preflight arrêtait tout ZIP avant un inventaire exploitable, et aucune autorité ne pouvait approuver une version externe précise.

Fichiers concernés : testing/developer_review.py ; testing/trust.py ; testing/runners.py ; scripts/review_local_project.py.

Solution proposée et correction appliquée : Inventaire statique ; revue interactive distincte du plan ; registre HMAC hors workspace ; variantes exactes revues ; refus des motifs nécessitant isolation.

Validation : Tests de signature, refus d’opérations dangereuses et cycle réel Python 2/3 à 30 modules ; la revue réelle du projet indépendant reste non validée.

## AUD-04 — HIGH — Variante non revue détruite par rollback

Description et cause racine : Le rollback immédiat empêchait une revue de la variante refusée.

Fichiers concernés : workflows/migration_graph.py ; workers/worker.py ; services/migration_service.py.

Solution proposée et correction appliquée : Attente awaiting_code_review pour les projets revus, sans exécuter la variante ; reprise au vérificateur seulement après nouvelle autorisation.

Validation : test_real_thirty_module_execution_review_resume_and_export : tentative de reprise refusée avant la revue, puis reprise sans retransformation.

## AUD-05 — HIGH — Credentials importables ou exportables

Description et cause racine : Les limites de chemins ne refusaient pas .env, clés privées et signatures de clés Groq ; l’export vérifiait insuffisamment les liens.

Fichiers concernés : core/security.py ; tools/repository_tools.py ; tools/tree_sitter_tools.py ; services/migration_service.py.

Solution proposée et correction appliquée : Refus de noms sensibles et motifs de credentials à l’import, à la lecture d’agent et à l’export ; rejet des jonctions et liens.

Validation : test_private_imports_are_refused_without_echo ; tests Zip Slip, limites, doublons et liens existants. Le détecteur n’est pas un détecteur universel de secrets.

## AUD-06 — HIGH — Package vide impossible à transformer

Description et cause racine : Fissix ajoutait une ligne à __init__.py vide, puis SourceEdit rejetait le contexte old vide.

Fichiers concernés : tools/patch_tools.py.

Solution proposée et correction appliquée : Préserver les sources vides ou composées uniquement d’espaces.

Validation : Migration réelle du test à 30 modules/classes avec __init__.py vide : baseline 30 tests, attente revue, cible et global 30 tests réussis.

## AUD-07 — HIGH — Écriture partielle en cas d’encodage invalide

Description et cause racine : Les fichiers étaient encodés pendant leur écriture : l’erreur du second pouvait laisser le premier modifié.

Fichiers concernés : tools/patch_tools.py ; agents/code_transformer.py.

Solution proposée et correction appliquée : Parser et encoder tous les fichiers avant la première écriture ; regrouper la réapplication mécanique multifichier.

Validation : test_multifile_encoding_error_does_not_write_first_file ; tests des patches et rollback. Une panne disque n’est pas une transaction distribuée.

## AUD-08 — MEDIUM — Cache de source obsolète

Description et cause racine : Le cache utilisait seulement le nom et les arguments, sans empreinte du contenu.

Fichiers concernés : agents/base_agent.py.

Solution proposée et correction appliquée : Inclure le SHA du fichier et invalider les lectures après application de patch ; ne jamais cacher les tests.

Validation : test_source_cache_invalidates_after_change et tests existants de cache sans cache de tests.

## AUD-09 — MEDIUM — Contexte incomplet ou excessif

Description et cause racine : L’analyste perdait l’index des fichiers pour les projets dépassant six fichiers ; le planificateur ne recevait pas de structure bornée des dépendances.

Fichiers concernés : agents/prompt_context.py ; agents/legacy_analyst.py ; agents/migration_planner.py ; tools/tree_sitter_tools.py.

Solution proposée et correction appliquée : Index et aperçu structuré explicitement borné, conservation intégrale des faits en base, lecture progressive et résolution des imports locaux/relatifs.

Validation : Analyse de tous les modules du test moyen ; tests Tree-sitter et ablation. Une migration Groq d’un projet moyen indépendant reste à réaliser.

## AUD-10 — MEDIUM — Ordre des tâches fragile

Description et cause racine : Un DAG valide présenté dans le désordre était rejeté ; des conversions syntaxiques séparées pouvaient casser l’import de la suite entière.

Fichiers concernés : agents/migration_planner.py ; schemas/domain.py.

Solution proposée et correction appliquée : Tri topologique, rejet des cycles/IDs dupliqués/fichiers invalides et contrainte de regroupement atomique des syntaxes Python 2.

Validation : test_planner_sorts_valid_dependencies et tests de plans invalides ; critères de regroupement dans le prompt.

## AUD-11 — MEDIUM — Journal UI limité à 200 événements

Description et cause racine : Le navigateur ne chargeait que la première page ; les dernières erreurs et corrections pouvaient disparaître.

Fichiers concernés : frontend/src/services/api.ts ; frontend/src/App.tsx.

Solution proposée et correction appliquée : Pagination par curseur des événements, pagination des listes et activité visuelle limitée aux statuts réellement actifs.

Validation : Sept parcours Chromium réels, dont six onglets, source, Monaco, téléchargements et preuves de correction.

## AUD-12 — MEDIUM — Research Lab sans résultats historiques

Description et cause racine : La page listait les expériences UI sans la matrice réellement enregistrée ni les essais non exécutés.

Fichiers concernés : api/routes.py ; frontend/src/components/RecordedCampaigns.tsx.

Solution proposée et correction appliquée : Endpoint de lecture des deux jeux historiques ; effectifs, taux et essais non lancés séparés.

Validation : Parcours Chromium Research Lab et vérification des fichiers summary.json/CSV.

## AUD-13 — MEDIUM — Mémoire arrêtée aux 30 premières entrées

Description et cause racine : La requête limitait les entrées avant de prendre les observations récentes.

Fichiers concernés : repositories/store.py.

Solution proposée et correction appliquée : Lire les 30 dernières, puis restaurer leur ordre chronologique pour le contexte.

Validation : Suite backend et vérification de requête ; aucune promesse d’apprentissage des poids du LLM.

## AUD-14 — MEDIUM — Compteurs estimés présentés comme réels

Description et cause racine : L’absence de usage fournisseur entraînait l’ajout d’une estimation au compteur token_usage.

Fichiers concernés : agents/base_agent.py ; workflows/state.py ; workflows/context.py ; llm/reliable_chat.py.

Solution proposée et correction appliquée : Séparer les tokens déclarés du budget conservateur ; gérer les métriques absentes/mal typées et vérifier les gardes avant chaque retry.

Validation : Suite providers/budgets ; migration Groq actuelle avec tokens déclarés ; compteurs inconnus explicités.

## AUD-15 — MEDIUM — Secrets et origines HTTP locales

Description et cause racine : CORS seul ne rejetait pas toutes les mutations venant d’un navigateur tiers ; Host arbitraire restait accepté.

Fichiers concernés : main.py.

Solution proposée et correction appliquée : Refus des origines POST étrangères, liste d’hôtes locaux et message JSON générique pour erreurs inattendues.

Validation : Tests API ; navigation Chromium locale. La plateforme reste mono-opérateur, non validée comme service public.

## AUD-16 — MEDIUM — Installation non reproductible ailleurs

Description et cause racine : Le script initial ne vérifiait pas clairement les prérequis ; pypdfium2 manquait et les dépendances transitives variaient.

Fichiers concernés : Install-LegacyPilot.ps1 ; backend/requirements-dev.txt ; backend/requirements-lock.txt ; docs/INSTALLATION_FINALE.md.

Solution proposée et correction appliquée : Installateur relatif à son dossier, prérequis explicites, lock observé, aucun logiciel système installé silencieusement.

Validation : Installation réelle dans un nouveau dossier sans venv/node_modules/.env copiés ; build et persistance après arrêt/redémarrage. Un second PC physique n’est pas testé.

## AUD-17 — MEDIUM — Mélange possible des moteurs expérimentaux

Description et cause racine : Les corrections du produit invalident les empreintes de la campagne figée ; supprimer le contrôle aurait biaisé la reprise.

Fichiers concernés : scripts/resume_frozen_campaign.py ; scripts/resume_reliability_study.py.

Solution proposée et correction appliquée : Extraire et vérifier le moteur original ; reprendre uniquement les entrées absentes dans les mêmes fichiers, avec son manifeste.

Validation : Reprise réelle : 44 observations / 75 ; 31 non exécutées après nouveau TPD. Résultats du produit séparés.

## AUD-18 — LOW — Sources non couvertes et messages ambigus

Description et cause racine : Une suite partielle pouvait passer sans que tout le code Python du projet soit syntaxiquement validé ; la récupération d’un heartbeat ne donnait pas d’explication.

Fichiers concernés : workflows/migration_graph.py ; workers/worker.py ; api/routes.py.

Solution proposée et correction appliquée : Contrôle syntaxique global avant conclusion PASSED ; motif d’interruption enregistré ; prise en charge des valeurs de rapport absentes.

Validation : Suite backend, tests de reprises et exports réels ; seules les garanties couvertes sont annoncées.

## AUD-19 — HIGH — Noms ZIP invalides et conflits de chemins

Description et cause racine : Des composants point, caractères Windows interdits ou un fichier parent d’un autre fichier pouvaient produire une erreur serveur au lieu d’un refus exploitable.

Fichiers concernés : core/security.py ; services/migration_service.py.

Solution proposée et correction appliquée : Valider les composants et caractères avant extraction, conserver le nettoyage du dossier temporaire et retourner une erreur contrôlée de fichiers/stockage.

Validation : Cinq cas de noms invalides et un conflit parent/enfant refusés avec HTTP 400 ; suite backend complète.

## AUD-20 — MEDIUM — Chemins personnels dans les traces enregistrées

Description et cause racine : Les traces réelles pouvaient afficher le profil Windows dans une capture ou une vidéo destinée au jury.

Fichiers concernés : frontend/src/services/display.ts ; frontend/src/App.tsx ; scripts/build_final_delivery.py.

Solution proposée et correction appliquée : Masquer les préfixes personnels à l’affichage sans modifier les verdicts stockés ; nouvelles captures réelles ; copies de diffusion avec chemins expurgés et empreintes recalculées.

Validation : Tests frontend de traces simples et JSON ; nouvelle vidéo réellement enregistrée, lecture hors ligne et contrôle du contenu final. Les originaux locaux restent conservés.

## AUD-21 — LOW — Découverte incomplète des tests TypeScript

Description et cause racine : Le glob Vitest ne sélectionnait que les fichiers test.tsx, omettant les nouveaux tests test.ts.

Fichiers concernés : frontend/vite.config.ts.

Solution proposée et correction appliquée : Inclure explicitement les deux extensions et produire le JSON par invocation directe du CLI Node.

Validation : Suite Vitest complète incluant pagination et confidentialité, avec rapport JSON actuel.

## AUD-22 — MEDIUM — Démarrage partiel et génération de diagramme

Description et cause racine : Le lancement ne vérifiait pas qu’une session existante répondait ; une erreur intermédiaire pouvait laisser un service. Le diagramme de soutenance dépendait d’un ID de migration présent en base.

Fichiers concernés : Start-LegacyPilot.ps1 ; scripts/build_final_presentation.py.

Solution proposée et correction appliquée : Contrôle des deux services HTTP et du worker, nettoyage des processus créés en cas d’échec ; compilation du graphe sans invocation ni base historique.

Validation : Démarrage, second lancement sans duplication, arrêt et persistance réels ; génération du Mermaid et de la présentation sans appel LLM.

## Risques résiduels

Le mode local dépend d’un audit humain réel et de l’intégrité de l’application/du compte Windows. Il n’isole ni OS, disque, réseau, CPU ni mémoire. Le contrôle statique et les signatures ne prouvent pas la sécurité de tout code. Les interruptions brutales entre Git, SQLite et LangGraph ne sont pas une transaction distribuée. La pause/annulation est coopérative aux frontières des nœuds. Les suites passent pour les cas couverts, pas pour toutes les entrées possibles. RemoteRunner, Docker et PostgreSQL restent non validés ici. Le projet indépendant est absent ; aucune variante dédiée n’a été préparée.
