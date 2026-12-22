# Guide utilisateur de la livraison auditée

Pour l'interface du 17 décembre, suivre d'abord [Migration de projets complets](COMPLETE_PROJECT_MIGRATION.md) : **Importer et inspecter**, consulter l'arborescence/source, puis **Démarrer l'analyse**. Le plan et les autorisations d'exécution restent distincts. L'import réel de LegacyStock est arrêté avant exécution par la revue de confiance ; les détails sont dans [le rapport actuel](PLATFORM_ACCEPTANCE_20261217.md). Les notes historiques ci-dessous restent disponibles.

Installer avec Install-LegacyPilot.ps1, configurer sa clé et son modèle dans .env, puis lancer Start-LegacyPilot.ps1. Ouvrir http://127.0.0.1:5173. Pour une démonstration rapide, choisir Fixture approuvée > semantics, suivre l’analyse, la baseline, le plan à approuver, les diffs et les preuves de tests. Une nouvelle exécution dépend du réseau et du quota Groq ; les preuves enregistrées restent consultables.

Un ZIP ou GitHub reçoit un inventaire mais ne s’exécute pas sans autorisation développeur. Suivre [DEVELOPER_REVIEW.md](DEVELOPER_REVIEW.md) pour préparer la revue, lire réellement tous les fichiers puis autoriser leurs empreintes exactes. Chaque variante inconnue demande une nouvelle revue. L’approbation du plan ne remplace pas cette autorisation. Le mode local n’est pas une sandbox.

Les configurations comparatives et leurs dénominateurs sont visibles dans Research Lab ; les essais non exécutés sont séparés. Le guide et le rapport d’acceptation détaillent les fonctionnalités bloquées. Les langages livrés sont Python 2.7 vers Python 3 ; les autres langages ne sont pas implémentés.

## Notes détaillées

# Guide utilisateur

1. Démarrer API, worker et frontend. Vérifier les capacités affichées dans Nouvelle migration.
2. Sans Docker, choisir Fixture approuvée puis semantics. Les imports ZIP ou GitHub restent non autorisés pour une exécution locale. Les liens et fichiers .git ne sont pas acceptés dans les archives.
3. Ouvrir Analyse pour consulter l’inventaire Tree-sitter et les risques. Un statut bloqué précise la ressource manquante.
4. Consulter le plan. Les tâches peuvent être exclues si aucune tâche retenue n’en dépend. Cocher l’acceptation des risques pour les modifications sémantiques sélectionnées.
5. Approuver. Le journal montre les appels d’outils et les verdicts réels. La pause prend effet au prochain nœud ; l’annulation conserve les preuves.
6. Consulter Diff : chaque entrée correspond à une tentative historique et peut avoir été restaurée. Le projet exporté représente l’état actuel.
7. Lire Vérification et Rapport. Sans baseline exécutable et tests concordants, le système ne conclut pas à une validation complète.
8. Télécharger le projet ZIP, le rapport JSON/PDF et les preuves. Le ZIP contient également plan.json, tests.json et migration.patch lorsqu’un rapport final a été produit.

Le Research Lab crée cinq exécutions (A/B/C/D/E) par projet et par répétition. Approuver les plans individuellement. Le succès de tests ne remplace pas une revue du comportement métier. Les changements de dépendances, de structure, de typage et de complexité restent des recommandations, sauf lorsqu’un patch explicitement planifié les traite.
