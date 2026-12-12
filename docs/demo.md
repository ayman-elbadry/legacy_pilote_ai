# Démonstration devant le jury — sans Docker

Édition finale du 11 décembre : une nouvelle exécution réelle a reproduit le scénario avec les quatre agents. Ses preuves sont dans `deliverables/defense/semantics_reproduced/`. Ouvrir `deliverables/defense/demonstration-hors-ligne.html` pour la vidéo et les liens vers les JSON. Elle montre une exécution déjà terminée, sans simuler de nouveaux appels Groq. L’exécution pilote ci-dessous reste conservée comme historique distinct.

## Résultat déjà observé

Migration réelle b4d512be-15c9-4478-8578-f8c880063201, fixture semantics, configuration C, Groq qwen/qwen3.8-27b, runner local. Le JSON complet est dans experiments/local-runs/. Ce parcours pilote a rencontré des limites Groq et une erreur de connexion avant reprise ; les événements les conservent. Il est distinct de la matrice comparative.

1. Tree-sitter inventorie le source, unicode et le risque de division.
2. La baseline exécute les 3 tests sous Python 2.7.18 : PASSED.
3. Groq propose le plan ; l’approbation du périmètre et des risques est enregistrée.
4. Fissix remplace unicode par str mais laisse /.
5. Les mêmes tests sous Python 3.14 détectent deux échecs : 2.5 != 2 et -2.5 != -3.
6. Le vérificateur conserve les traces et les transmet au transformateur par feedback et mémoire.
7. Le LLM corrige le code. Les 3 tests repassent ; le contrat de texte est conservé.
8. Les tests globaux passent : PASSED, 2 tentatives, 21 365 tokens déclarés, reprises comprises.

Le correctif emploie //, et non int(total / people). Pour -5 et 2, le contrat Python 2 est -3 ; la troncature vers zéro donnerait -2. Il faut expliquer pourquoi le test négatif compte.

## Parcours de 8 à 10 minutes

Pour la livraison du 11 décembre, l’exécution reproduite à présenter est `342c4add-9690-4de0-a105-0d0e12ee8885` : mêmes étapes 3 tests → 2 régressions → 3 tests, quatre agents et 5 868 tokens déclarés. Le pilote initial ci-dessus reste conservé avec ses 21 365 tokens ; ne pas mélanger leurs journaux.

Lancement unique depuis la racine : `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-LegacyPilot.ps1`. Ouvrir ensuite `http://127.0.0.1:5173/migrations/342c4add-9690-4de0-a105-0d0e12ee8885`.

Secours sans réseau : ouvrir `deliverables/defense/demonstration-hors-ligne.html`. La vidéo réelle navigue dans les preuves sauvegardées ; elle ne représente pas une nouvelle migration en direct. Les captures, le diff et chaque étape sont disponibles dans `deliverables/defense/semantics_reproduced/`. La livraison historique comptait 38/75 ; la campagne compte désormais 44/75, avec 31 essais non exécutés pour quota ; voir le bordereau de livraison pour reprendre uniquement ceux-ci.

Avant la séance, lancer API, worker et React selon le README. Vérifier les versions Python à l’écran Nouvelle migration. Préparer le JSON et les captures comme secours si Groq est indisponible ; annoncer qu’il s’agit d’une exécution enregistrée.

- Expliquer le problème métier : un code qui compile peut calculer un résultat différent.
- Ouvrir Nouvelle migration > Fixture approuvée > semantics. Montrer la distinction avec ZIP/GitHub non autorisés en local.
- Expliquer les quatre agents. Tree-sitter comprend la structure ; Fissix traite les motifs ; Groq participe aux décisions et corrections.
- Ouvrir l’exécution pilote, Analyse puis Plan : montrer baseline et approbation enregistrées.
- Dans Vérification, montrer 3 tests avant, 2 échecs après conversion, puis 3 tests réussis après réparation.
- Dans Diff et Agents, montrer les deux tentatives, les erreurs réelles et la correction, puis le Rapport.
- Montrer Research Lab et les résultats comparatifs réels, blocages compris, sans prétendre à une supériorité statistique.
- Rappeler la portée : fixtures approuvées, pas exécution locale de tout dépôt inconnu.

## Relancer

L’interface exige l’approbation du plan. Le développeur peut aussi utiliser la commande suivante après arrêt du worker habituel, car le script traite lui-même ses jobs :

```powershell
.\.venv\Scripts\python.exe -m scripts.run_trusted_migration --fixture semantics --configuration C --approve-reviewed-plan
```

Le résultat peut différer selon le modèle et les quotas. Ne jamais présenter un échec comme un succès. Le mode statique ne réalise pas de tests passants. Le runner distant reste non opérationnel.

## Explication à retenir

« Nous comparons le comportement avant et après migration avec les mêmes tests. Les agents ne décident pas seuls du succès : le moteur exige une baseline réussie et des tests concordants. Le feedback explique l’échec au transformateur ; Git permet de revenir à un état connu. Sans Docker, seules nos fixtures auditées peuvent s’exécuter localement, et ce mode n’est pas une isolation de sécurité. »


## Parcours du produit audité

Exécution réelle du 11 décembre : fbed1196-31e8-4681-8032-d64f7940731c, 6 328 tokens déclarés, les quatre agents Groq, 3 tests avant, 2 échecs puis 3 tests après correction. Utiliser cette migration pour montrer le produit corrigé. Les exécutions b4d512be et 342c4add restent des preuves historiques distinctes. Le dossier defense/production-audit contient la nouvelle vidéo réellement enregistrée et son lecteur hors ligne. Les captures audit-*.png consultent cette nouvelle migration.

Pour le projet moyen indépendant : importer legacy_inventory_python2.zip lorsqu’il est disponible, consulter l’inventaire sans exécution et suivre DEVELOPER_REVIEW.md pour l’original et chaque variante. Il est absent lors de cette livraison et aucune réussite Groq n’est annoncée à son sujet. Le test développeur à 30 modules valide séparément les mécanismes Fissix, tests, revue et export.
