# API REST

Documentation OpenAPI interactive : http://127.0.0.1:8000/docs. Préfixe `/api/v1`. Une installation locale est mono-opérateur ; si API_TOKEN est défini, envoyer `Authorization: Bearer <jeton-plateforme>`. Ce jeton n’est pas la clé Groq.

| Méthode | Chemin | Usage |
| --- | --- | --- |
| GET | /settings | Capacités et configuration publique, sans secrets |
| GET | /fixtures | Catalogue des cinq fixtures auditées et empreinte du manifeste |
| POST | /projects/import/fixture | JSON fixture_id : import explicite avec provenance de confiance |
| POST | /projects/import/zip | Multipart `file`, ZIP <= 20 Mo |
| POST | /projects/import/github | JSON `url`, `ref` optionnel |
| GET | /projects, /projects/{id} | Inventaire et détail |
| POST | /migrations | project_id, source_version, target_version=3, max_attempts, configuration |
| GET | /migrations, /migrations/{id} | Historique et état |
| POST | /migrations/{id}/start | Enfile l’analyse |
| POST | /migrations/{id}/approve | approved, excluded_tasks, acknowledge_risks |
| POST | /migrations/{id}/pause | Pause à la prochaine frontière de nœud |
| POST | /migrations/{id}/resume | Reprise après pause ou erreur résolue |
| POST | /migrations/{id}/cancel | Demande d’annulation |
| GET | /migrations/{id}/events | Événements ; after=<id>, stream=true pour SSE |
| GET | /migrations/{id}/analysis | Inventaire, risques, symboles, dépendances |
| GET | /migrations/{id}/plan | Tâches structurées |
| GET | /migrations/{id}/agents | Décisions synthétiques |
| GET | /migrations/{id}/diff | Historique des modifications par tentative |
| GET | /migrations/{id}/tests | Résultats des tentatives |
| GET | /migrations/{id}/metrics | Mesures disponibles, couverture null si absente |
| GET | /migrations/{id}/report | JSON ou `?format=pdf` |
| GET | /migrations/{id}/download | ZIP du workspace et preuves, sans .git |
| POST/GET | /experiments | Création/liste des comparaisons |
| GET | /experiments/{id} | Exécutions et états |

Les listes utilisent limit (1–200, défaut 50) et offset. Les réponses contiennent items, limit et offset. Les erreurs sont centralisées : 400 entrée dangereuse, 401 jeton invalide, 404 objet inconnu, 409 état/action incompatibles, 422 DTO invalide, 502 téléchargement distant indisponible.

`GET /migrations?summary=true` fournit les états et métriques nécessaires aux listes sans répéter analyses, diffs et preuves volumineuses. Le défaut conserve la réponse complète ; `GET /migrations/{id}` expose toujours toutes les preuves. Le tableau de bord utilise la réponse légère.

La file SQL et les événements sont persistants. L’interface utilise un polling périodique ; le transport SSE est également exposé mais n’est pas encore consommé par le frontend. Les événements représentent des actions réelles ; l’animation du graphe ne simule pas une exécution.

Les résultats TestResult incluent runner, python_version, trust_status, security_limitations et evidence. GET /settings expose runner et python_versions sans secret. Les configurations expérimentales sont A/B/C/D/E. Le runner remote est non opérationnel et ne transmet aucune donnée.
