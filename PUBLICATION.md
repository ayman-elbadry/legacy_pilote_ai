# Mise à jour du 22 décembre 2026

Cette version ajoute la migration statique des projets complets, la gestion du budget par migration, la comparaison avant/après et le générateur de rapports PDF. Deux exemples de PDF issus de migrations réelles sont disponibles dans `deliverables/rapports-migration/`.

Les bases SQLite, les traces brutes, les clés, les archives des projets importés et le banc Windows de validation externe restent sur le poste de développement. Les résultats des exemples PDF sont consultables hors ligne. Les actions de lancement sur l’hôte nécessitent les copies auditées et l’autorisation de l’opérateur.

## Publication du 12 décembre 2026

Ce dépôt publie un instantané assaini du projet existant. L'historique Git local, les bases d'exécution, le registre de confiance, les clés API, les environnements installés et les fichiers temporaires ne sont pas transférés.

Le code applicatif correspond aux sources locales auditées. Les copies des preuves remplacent les préfixes de chemins personnels par `%USERPROFILE%` et `%PROJECT_ROOT%`. Leurs checksums décrivent les copies expurgées. Les snapshots des moteurs expérimentaux conservent leurs octets et empreintes originaux. Les résultats fonctionnels, nombres de tests, tokens déclarés et durées ne sont pas inventés ou remplacés.

Les vidéos de démonstration et archives ZIP dupliquant des dossiers de preuves restent dans la livraison locale ; elles sont exclues du dépôt pour limiter les fichiers volumineux. Les quelques ZIP conservés sont les fixtures d'import, l'exemple de projet exporté et les snapshots nécessaires à la reproductibilité scientifique.

Le projet de test Legacy Inventory est indépendant et n'est pas inclus dans cette publication.

Les rapports d’audit décrivent leur état au 11 décembre. Le projet Inventory a ensuite été créé et vérifié indépendamment ; il reste hors de ce dépôt et aucune migration de ce projet par LegacyPilot n’est annoncée.
