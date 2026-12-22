# Budget de tokens par migration

Le plafond est désormais choisi et modifié dans LegacyPilot AI. Aucune modification de `.env` par Codex n’est nécessaire pour chaque projet.

## Créer une migration

Ouvrir <http://127.0.0.1:5173/new>, importer le projet, puis utiliser **Budget maximal de tokens** :

| Choix | Plafond local cumulé |
|---|---:|
| Petit projet | 30 000 |
| Projet moyen | 100 000 |
| Projet complexe | 200 000 |
| Grand projet | 500 000 |
| Personnalisé | Entier entre 1 000 et 1 000 000, avec confirmation |

Le budget personnalisé doit être confirmé explicitement. Changer sa valeur décoche la confirmation. La validation existe aussi dans l’API : nombres invalides, booléens, chaînes et budgets personnalisés non confirmés sont refusés. Pour LegacyStock, sélectionner **Projet moyen : 100 000**. Ce plafond ne garantit ni la disponibilité, ni les quotas, ni la fenêtre de contexte du modèle.

Le formulaire commence à 30 000. En API, sans valeur explicite, `MAX_TOKENS_PER_RUN` fournit le défaut. Le plafond initial est figé dans SQLite à la création ; il ne change pas si le défaut serveur change ensuite.

## Augmenter et reprendre

Sur la page de la migration, le panneau **Budget de cette migration** affiche le plafond initial, le plafond courant, les tokens déclarés par le fournisseur, le solde comptabilisé et la réservation du prochain appel lorsqu’elle est disponible.

1. Si le blocage vient du budget local, cliquer sur **Augmenter le budget**.
2. Choisir un plafond supérieur et suffisant pour la réservation annoncée.
3. Cliquer sur **Enregistrer le nouveau budget**.
4. Cliquer sur **Reprendre la migration**.

L’augmentation ne relance rien automatiquement. Elle est réservée aux migrations arrêtées ; mettre d’abord en pause une migration en cours. Le serveur refuse les diminutions et les mises à jour concurrentes. Il préserve les compteurs, checkpoints, plans, modifications, événements et autorisations. Une hausse sur une migration ne change pas les autres.

Si le budget reste insuffisant, **Reprendre la migration** est désactivé dans le panneau et l’API refuse la reprise avant de créer un job ou un appel fournisseur. Répéter trois clics ne crée donc pas trois appels Groq inutiles.

![Blocage réel, avant augmentation](../deliverables/screenshots/token-budget-20261217/01-blocked-budget.png)

![100 000 tokens, consommation préservée avant reprise](../deliverables/screenshots/token-budget-20261217/02-budget-increased.png)

## Comprendre la réservation

La réservation utilise une **borne supérieure prudente en octets UTF-8**, calculée à partir des messages structurés et du schéma effectivement envoyés, avec une marge de protocole et au moins 256 tokens de réponse. Ce n’est pas une tokenisation exacte ni une mesure de consommation. Un appel réellement moins coûteux peut donc être refusé si sa borne ne tient pas dans le solde.

Les tokens déclarés restent distincts des réservations comptabilisées. Si une requête expire sans usage connu, le compteur fournisseur n’est pas inventé : une charge locale prudente reste réservée, puisque le fournisseur peut avoir traité la requête. Les consommations des réponses invalides restent comptées. Chaque reprise interne de format/réseau est soumise à un nouveau contrôle du budget, y compris ce qui a été consommé pendant l’appel précédent.

Les lectures de source et analyses syntaxiques partagent un cache indexé par empreinte ; une modification invalide les données correspondantes. Les souvenirs statiques sont résumés, les modules et contrats transmis sont bornés et les fichiers de division sont prioritaires. Fissix reste chargé des conversions déterministes. Une tâche syntaxique sans changement est contrôlée avec AST sans nouvelle revue LLM ; elle ne valide pas le comportement. L’intégration sémantique continue d’utiliser les agents et Groq.

## Distinguer les causes

| Cause | Action adaptée |
|---|---|
| Budget local insuffisant | Augmenter ce plafond, puis reprendre sans remettre les compteurs à zéro. |
| Groq RPM | Attendre le délai fournisseur et réduire la fréquence des appels. |
| Groq TPM | Attendre le délai fournisseur et réduire le volume envoyé. |
| Groq TPD | Attendre le renouvellement quotidien et le délai annoncé ; pas de reprise quotidienne automatique. |
| Contexte maximal du modèle | Réduire le contexte ou subdiviser la tâche ; une hausse du plafond local ne change pas cette fenêtre. |
| Erreur réseau | Vérifier la connexion et reprendre depuis le checkpoint ; l’usage inconnu reste distingué de l’usage déclaré. |
| Réponse structurée invalide | Consulter les traces et le schéma ; les reprises sont bornées et facturées dans le budget. |
| Durée maximale | Examiner `MAX_RUN_SECONDS` séparément : augmenter les tokens ne change pas la durée autorisée. |

Les catégories RPM/TPM/TPD et les délais sont issus des réponses du fournisseur. Le serveur interdit une reprise avant l’échéance enregistrée d’un blocage de quota. Aucun changement de clé, de compte ou de fournisseur n’est utilisé pour contourner les limites. La fenêtre du modèle peut être déclarée avec `LLM_CONTEXT_WINDOW_TOKENS` si sa valeur est connue ; sinon les erreurs de contexte reçues du fournisseur sont classées comme telles.

## Migration réelle réparée

Migration : **a365e4dc-cf83-4287-bb10-aba200052337**. Son plafond hérité était 30 000 ; elle avait consommé 21 519 tokens et disposait de 8 481 tokens. Aucun budget propre à ce run n’avait été enregistré.

Lors de la reprise avec le moteur corrigé, la première réservation a été mesurée à **14 279 + 256 = 14 535 tokens**, donc au-delà des 8 481 disponibles. Cette valeur est une borne reconstruite avec le moteur corrigé, pas une consommation historique ni une ancienne métrique qui n’avait pas été enregistrée. Son minimum total était 36 054 ; le plafond de 100 000 a été explicitement autorisé par l’utilisateur.

Le défaut ancien provoquait aussi un rollback Git lors d’une simple insuffisance de ressources, alors que LangGraph avait déjà enregistré la transformation et attendait `verify`. Les 13 fichiers modifiés étaient revenus à leur version précédente. La correction empêche désormais ce rollback et restaure, pour les anciens runs concernés, les sorties exactes des agents enregistrées dans l’état. Les empreintes et contextes sont contrôlés avant toute écriture ; les fichiers protégés restent interdits. Une divergence avec une modification utilisateur bloque la reprise sans écraser le workspace.

Le budget a été porté à 100 000 avec les vrais boutons de l’interface. Les 21 519 tokens, le plan, les deux références Git et les modifications enregistrées ont été conservés. **Aucune nouvelle migration n’a été créée.** La reprise a réellement abouti à `candidate_ready` avec **38 774 tokens cumulés**, soit **17 255 supplémentaires** et **61 226 restants**. Les quatre agents ont continué le traitement ; Groq a proposé les corrections de division. Aucune conversion LegacyStock n’a été écrite manuellement.

![Résultat réel après reprise](../deliverables/screenshots/token-budget-20261217/05-completed-budget-and-unvalidated-report.png)

Le candidat est [LegacyStock-Python3-UNVALIDATED-a365e4dc.zip](../deliverables/LegacyStock-Python3-UNVALIDATED-a365e4dc.zip). L’archive précédente reste conservée. **Aucune baseline ni aucun test dynamique LegacyStock n’a été exécuté** ; le verdict est INCONCLUSIVE. Le budget n’accorde aucune confiance d’exécution, ne retire aucun test et ne change pas la politique du mode local.

## API et preuves

```text
POST /api/v1/migrations
{"project_id":"…","validation_mode":"static","token_budget":100000}

GET /api/v1/migrations/{id}/budget

POST /api/v1/migrations/{id}/budget
{"token_budget":200000}

POST /api/v1/migrations/{id}/budget
{"token_budget":75000,"confirm_custom_budget":true}

POST /api/v1/migrations/{id}/resume
```

Les routes conservent l’authentification existante. L’augmentation utilise une mise à jour conditionnelle SQLite et enregistre `user.budget_updated` dans la même transaction. Le nouveau plafond et le plafond initial rejoignent le checkpoint LangGraph sans réduire les compteurs.

Preuves : `runtime/budget-fix-20261217/before-state.json`, `after-budget-before-resume.json`, `ui-resume.json`, `after-state.json`, `before-events.json`, `after-events.json`, `ui-export.json` et résultats des tests dans le même dossier. Les tests unitaires utilisant un fournisseur de test sont distincts de ces appels Groq réels. Les essais Chromium importent aussi un ZIP réel, sélectionnent un plafond, vérifient la confirmation personnalisée, augmentent le plafond et constatent que le refus de confiance d’exécution reste effectif.

Recette finale : **205 tests backend, 23 tests frontend et 12 parcours Chromium réussis**, avec build TypeScript/Vite et Ruff contrôlés. [Bilan de reprise](../reports/token-budget-finalization.json) ; [contrôle sans exécution de l’archive](../reports/budget-resumed-candidate-archive.json). Le passage réel après reprise comprend huit requêtes fournisseur et un groupe syntaxique contrôlé sans appel LLM. Ces observations ne constituent pas une comparaison scientifique contrôlée avec la migration précédente.
