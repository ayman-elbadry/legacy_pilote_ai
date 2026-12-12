# Exécution distante : proposition préparée, non opérationnelle

`TEST_RUNNER=remote` retourne **BLOCKED**. Aucun connecteur d’envoi, appel GitHub, publication ou résultat distant n’est prétendu fonctionnel. `remote_runner.workflow.example.yml` est une proposition dans docs, pas un workflow actif.

Pour les sources legacy publiques de `datasets/sources.json`, une VM jetable distante peut éviter d’exécuter du code inconnu sur Windows. GitHub Actions est envisageable avec des conteneurs restreints **sur la machine distante**, sans Docker sur le PC. Une revue et une autorisation distinctes sont requises avant toute transmission ou publication.

## Contrat envisagé

Requête : identifiant de migration, archive publique autorisée, SHA-256, URL/commit exact, Python source/cible, timeout et identifiants attendus de tests. Exclure `.env`, clés Groq, base SQLite et historique privé. Réponse `TestResult` : verdict, code de sortie, stdout/stderr bornés, versions, tests, durées et empreintes des entrées. Vérifier l’association demande/résultat ; un succès HTTP ne prouve pas des tests réussis.

## Isolation proposée

VM hébergée jetable, pas un runner personnel persistant. Le contrôle prépare des images depuis des Dockerfiles maîtrisés. Le projet testé s’exécute sans réseau, secrets ou socket Docker, en lecture seule et utilisateur non privilégié, avec limites mémoire/CPU/processus/temps. Les dépendances demandent une image revue et épinglée, jamais un `setup.py` exécuté par le job de contrôle. Séparer les identités de stockage du processus de test.

Les [runners compromis](https://docs.github.com/en/actions/concepts/security/compromised-runners) peuvent exposer les jetons accessibles au job. Suivre la [référence de sécurité Actions](https://docs.github.com/en/actions/reference/security/secure-use), réduire les permissions, éviter les secrets et les expressions non fiables dans les commandes. La proposition n’est pas une attestation de sécurité.

## Vérifications restant à réaliser

Autorisation et nettoyage des données ; images/actions épinglées à des empreintes revues ; tests Python 2/3 réels ; absence réseau/secrets ; timeout/sortie excessive ; archive malveillante ; intégrité des résultats ; interruption/reprise ; nettoyage et rétention. Les trois dépôts externes restent non exécutés tant que cette chaîne n’est pas validée et autorisée.
