# Revue humaine des projets ZIP et de leurs variantes

Ce parcours concerne Python 2.7 vers Python 3, avec unittest et dépendances standard. Il ne donne pas une autorisation générale aux ZIP ou dépôts GitHub. L’analyse statique détecte certains motifs, sans prouver la sécurité. Un développeur doit lire réellement tous les fichiers, les tests, les imports et les effets de bord. Si cette confiance ne peut pas être établie, conserver BLOCKED et utiliser une isolation distante revue ; celle-ci n’est pas opérationnelle dans cette livraison.

1. Importer le ZIP dans Nouvelle migration. Le moteur en extrait les fichiers sous limites, refuse chemins dangereux, liens et fichiers de credentials. L’original est conservé, et une copie de travail est créée. Sans autorisation, seuls l’inventaire et le parsing sont effectués, sans baseline et sans appel Groq inutile. L’interface indique le projet et la revue nécessaire.
2. Depuis la racine du projet, préparer la revue de l’original :

```powershell
.\.venv\Scripts\python.exe scripts/review_local_project.py prepare --project-id IDENTIFIANT_PROJET
```

3. Ouvrir le dossier indiqué sous `runtime\developer-reviews`. Examiner `REVIEW.md`, **chaque fichier original**, `candidate.json` et `static-analysis.json`. Les motifs signalés peuvent être des faux positifs ; leur absence ne prouve rien. Le registre refuse les candidats signalant processus, réseau, exécution dynamique, opérations destructrices ou credentials : ne pas contourner ce refus en modifiant les détecteurs ou les empreintes. Examiner aussi les risques que le détecteur ne couvre pas, notamment alias, imports indirects, monkeypatching des tests, consommation de ressources et accès au disque hors données de test.
4. Seulement après une revue réelle, si le code est approprié pour une exécution sur l’hôte, lancer :

```powershell
.\.venv\Scripts\python.exe scripts/review_local_project.py approve --project-id IDENTIFIANT_PROJET
```

La commande exige un terminal interactif, une identité développeur et la saisie complète `APPROVE LOCAL <empreinte>`. Aucun `--yes`, endpoint de validation HTTP ou outil d’agent n’accorde cette autorisation. Une redirection automatique de réponse est refusée. **Ne pas demander au LLM de lire et approuver le code à votre place.**

5. Cliquer **Reprendre** dans l’interface. L’autorisation est rattachée à la provenance originale et à l’inventaire exact des fichiers. La baseline Python 2 peut alors s’exécuter. L’approbation du plan de migration est une décision séparée.
6. Après transformation, toute variante non déjà revue passe à `awaiting_code_review`. Le code reste visible pour la revue ; il n’a pas été exécuté. Préparer puis examiner le diff et la variante :

```powershell
.\.venv\Scripts\python.exe scripts/review_local_project.py prepare --migration-id IDENTIFIANT_MIGRATION
# Lire chaque fichier modifié, les imports, changements d’opérations, tests et changes.diff.
.\.venv\Scripts\python.exe scripts/review_local_project.py approve --migration-id IDENTIFIANT_MIGRATION
```

7. Cliquer **Reprendre**. Le vérificateur reprend sur la même variante, sans retransformation préalable. Les tests, données et autres fichiers protégés doivent rester identiques à l’original. Chaque nouvelle empreinte exige à nouveau une revue. Une modification de l’original ou du registre signé invalide la confiance. Les fichiers sont contrôlés avant copie puis dans le snapshot réellement exécuté.

Le registre et sa clé HMAC sont dans `runtime\_review_authority`, hors des workspaces, non exposés par les outils des agents et exclus de la livraison. La signature protège l’intégrité applicative du registre ; elle ne protège pas contre la compromission du compte Windows ou du serveur de confiance. Ne jamais partager cette clé. Aucun mécanisme local présenté ici n’empêche un programme réellement malveillant déjà approuvé d’accéder au système : **subprocess et venv ne sont pas des sandboxes**. Le choix de confiance humaine reste une limite de sécurité explicite.

## Projet indépendant d’acceptation

`legacy_inventory_python2.zip` n’a pas été trouvé lors de la recherche dans le workspace et les dossiers Downloads, Desktop et Documents du compte courant. Aucune correction spécifique ni variante attendue n’a été préparée. Dès que cette archive sera disponible, l’utilisateur pourra l’importer et suivre cette procédure. Sa migration avec Groq n’est pas validée à l’avance.

Le test `test_real_thirty_module_execution_review_resume_and_export` est distinct : son programme est écrit par les développeurs dans le test, comporte 30 modules/classes et 30 tests, et valide Fissix, Python 2/3, LangGraph, le blocage de variante, la reprise et l’export. Les autorisations y sont une préparation contrôlée du test, pas une revue humaine réelle d’un dépôt externe. Il ne remplace ni le projet indépendant ni une validation multi-agents Groq de taille moyenne.
