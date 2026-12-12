# Fixtures contrôlées

Code et tests rédigés pour LegacyPilot AI, distribués sous la licence MIT du projet. Chaque dossier est un projet autonome à archiver/importer. Ne pas exécuter ces projets importés sur l’hôte : utiliser les images sandbox.

- calculator : print et xrange.
- products : API des dictionnaires.
- files : contrat liste de filter, qui nécessite une réparation après la transformation initiale.
- imports : bibliothèques renommées et méthode readfp retirée des Python récents.
- semantics : division entière et unicode ; la transformation initiale conserve / et les tests détectent la régression. La réparation attendue est ciblée sur split_bill : / devient // après approbation du risque.

Les tests de fixture sont compatibles Python 2.7 et Python 3. Ils ne sont jamais réécrits pour masquer une régression. Les transformations sémantiques ne sont pas automatiquement considérées sûres.
