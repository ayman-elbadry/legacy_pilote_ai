# Questions de soutenance — Master 2

1. **Quel problème résout LegacyPilot ?** La migration incrémentale de Python legacy avec plan, contrôle humain et preuves de non-régression couvertes.
2. **Pourquoi commencer par Python ?** Un périmètre unique permet de tester les transformations et la sémantique avant une extension multi-langage.
3. **Pourquoi le projet n’est-il pas un chatbot ?** Les décisions structurées déclenchent des outils, modifient des fichiers, vérifient des résultats et empruntent des transitions conditionnelles persistantes.
4. **Un agent doit-il toujours appeler le LLM ?** Non ; un rôle peut employer une règle déterministe lorsque la preuve est disponible. L’autonomie utile concerne les décisions incertaines et les outils supplémentaires.
5. **Pourquoi quatre rôles ?** Ils séparent compréhension, planification, transformation et validation, ce qui permet des contrats et permissions distincts.
6. **Ces rôles utilisent-ils quatre modèles ?** Non ; ils peuvent partager un provider et un modèle, avec des prompts et outils différents.
7. **Quel est le rôle de LangGraph ?** Exprimer le state, les transitions, les interruptions et les checkpoints du workflow.
8. **Qu’est-ce qu’un StateGraph ?** Un graphe dont les nœuds lisent un état typé et retournent ses mises à jour ; les arêtes choisissent la suite du traitement.
9. **Pourquoi un pipeline linéaire serait insuffisant ?** Il n’exprimerait pas directement réparation, replanification, approbation et rollback conditionnels.
10. **Comment l’approbation est-elle persistée ?** interrupt sauvegarde le point d’arrêt ; Command avec le même thread_id apporte la décision humaine.
11. **Qu’est-ce que le thread_id ?** L’identifiant qui relie une migration aux checkpoints du graphe.
12. **La reprise est-elle transactionnelle avec Git ?** Non ; le checkpoint de graphe et les fichiers ne forment pas une transaction distribuée. Les rollbacks et opérations idempotentes limitent les risques.
13. **Pourquoi Tree-sitter plutôt que seulement AST ?** L’AST Python 3 rejette des syntaxes Python 2 ; Tree-sitter en extrait des structures utiles avec positions.
14. **Tree-sitter prouve-t-il l’équivalence ?** Non ; il fournit une structure syntaxique, pas une preuve de comportement.
15. **Comment éviter un faux positif sur print dans une chaîne ?** Examiner le type du nœud syntaxique plutôt qu’une recherche textuelle seule.
16. **Pourquoi compléter avec AST ?** Pour vérifier la syntaxe Python cible et alimenter les métriques compatibles.
17. **Pourquoi Fissix ?** Pour réutiliser des transformations mécaniques connues au lieu de demander systématiquement une réécriture générative.
18. **Pourquoi ne pas remplacer tous les / par // ?** Certains calculs exigent une division réelle ; le contrat métier et la baseline doivent guider le choix.
19. **Quels risques Unicode/bytes ?** Les encodages, comparaisons et interfaces d’E/S peuvent changer ; une conversion syntaxique ne suffit pas.
20. **Comment les patches sont-ils bornés ?** Fichiers approuvés, contexte exact unique, analyse syntaxique préalable et interdiction de modifier les tests.
21. **Pourquoi protéger les assertions ?** Leur affaiblissement pourrait masquer une régression au lieu de la corriger.
22. **Comment fonctionne le rollback ?** Un commit précède chaque tâche ; en cas d’échec terminal, reset restaure ce commit dans la copie isolée.
23. **Le dépôt original est-il modifié ?** Non ; l’import est conservé et une copie distincte devient workspace de migration.
24. **Qu’est-ce qu’une baseline ?** Une exécution de référence des tests dans la version source, avant les modifications.
25. **Que faire sans tests ?** Produire INCONCLUSIVE ou BLOCKED selon les ressources ; la génération de tests de caractérisation reste une extension à terminer.
26. **Quels verdicts sont distingués ?** PASSED, FAILED, BLOCKED, INCONCLUSIVE et HUMAN_REVIEW_REQUIRED.
27. **Des tests réussis prouvent-ils toute l’équivalence ?** Non ; ils ne couvrent qu’un sous-ensemble des comportements.
28. **Comment empêcher les boucles infinies ?** Limites de tentatives et d’outils, budget de tokens, durée, erreurs répétées et replanification bornée.
29. **Comment compter les tokens ?** Réserver un budget conservateur avant l’appel, puis enregistrer les compteurs du provider quand ils existent.
30. **Pourquoi ne pas calculer un coût inventé ?** Le prix dépend du modèle et du tarif au moment de l’appel ; sans prix vérifié, le coût est inconnu.
31. **Mémoire courte et persistante : différence ?** L’état courant sert au prochain nœud ; la mémoire SQL conserve décisions et erreurs réutilisables.
32. **La mémoire met-elle à jour le modèle ?** Non ; elle enrichit le contexte des appels, sans entraînement des poids.
33. **Que contient un journal d’agent ?** Décisions synthétiques, appels d’outils, preuves, durées et erreurs, sans raisonnement privé.
34. **Comment gérer une injection dans README ?** Traiter le contenu comme donnée non fiable et limiter les capacités effectives par des permissions d’outils.
35. **Pourquoi Docker ?** Pour exécuter le code importé avec réseau coupé, limites de ressources et accès restreint aux fichiers.
36. **Que se passe-t-il sans Docker ?** Le runner local exécute seulement les fixtures auditées et leurs variantes approuvées. Les imports inconnus restent BLOCKED. Le mode statique ne lance rien et le distant n’est pas opérationnel. subprocess/venv ne sont pas une isolation Docker.
37. **Le worker est-il privilégié ?** Dans Compose, il contrôle Docker ; il doit donc être protégé comme infrastructure de confiance. Le socket n’est jamais transmis à la sandbox.
38. **Comment prévenir Zip Slip ?** Valider tous les chemins résolus sous la destination, refuser liens, chemins absolus et métadonnées Git, puis limiter extraction et tailles.
39. **Pourquoi un worker distinct ?** Les tâches longues ne doivent pas immobiliser les requêtes HTTP et leur état doit survivre au départ du navigateur.
40. **Comment éviter une double réclamation de job ?** Par une mise à jour conditionnelle atomique du statut queued vers running.
41. **Quelle base est réellement testée ?** SQLite en environnement local ; PostgreSQL est configuré mais non vérifié ici car absent.
42. **Pourquoi JSON dans la table migrations ?** Pour conserver le state structuré rapidement ; une normalisation détaillée et des contraintes supplémentaires restent nécessaires à grande échelle.
43. **Comment comparer A/B/C/D/E ?** Fixer projets, modèle, objectifs et budgets, varier une composante à la fois, répéter et conserver les résultats incomplets.
44. **Quel biais pour l’ablation sans Tree-sitter ?** L’AST Python 3 perd des informations sur la syntaxe Python 2 ; ce biais doit être explicité.
45. **Les tests mock prouvent-ils H1 ?** Non ; ils vérifient le contrôle logiciel. H1 exige des exécutions réelles comparées sur des projets communs.
46. **Quels résultats scientifiques sont disponibles ?** Une migration pilote semantics réussie avec quatre agents et Groq, plus une matrice comparative réelle A/B/C/D/E conservant les blocages. Les données et limites sont dans experiments/local_summary.json ; elles ne prouvent pas une supériorité statistique.
47. **Comment les licences sont-elles vérifiées ?** Télécharger les fichiers LICENSE à des commits exacts, conserver leur empreinte et les obligations de redistribution.
48. **Comment ajouter un langage ?** Fournir parser, règles, DTO et sandbox de langage avec fixtures et baselines ; réutiliser le graphe quand ses contrats restent adaptés.
49. **Que manque-t-il pour une production multi-utilisateur ?** Identité, autorisations par projet, quotas, isolation de stockage, audit et service d’exécution séparé.
50. **Quelle conclusion honnête défendre ?** Une migration réelle sans Docker a détecté et corrigé deux régressions de division. Le local reste limité aux fixtures auditées, le distant est non opérationnel, et la petite étude ne démontre pas une efficacité générale.
