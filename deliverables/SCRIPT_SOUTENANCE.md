# Script oral — présentation finale

Durée conseillée : 12 à 15 minutes, puis questions. Les preuves enregistrées servent de secours, sans prétendre à une nouvelle exécution en direct.

## 1. LegacyPilot AI

Présenter Aymane EL BADRY, Oumaima EL HABTI, Pr. CHEMLAL Yman et le sujet 26. Distinguer réalisation, preuve et généralisation.

## 2. Le danger : compiler sans préserver le calcul

Montrer le cas négatif. int(-2.5) donne -2, alors que le contrat Python 2 exige -3. // dépend du besoin métier, pas d’une règle universelle.

## 3. Un périmètre conservé

Le projet n’a pas été recommencé. Le local concerne des fixtures auditées ; les dépôts inconnus restent exclus.

## 4. Architecture réellement implémentée

Expliquer le trajet d’un clic. Git conserve les fichiers ; SQLite conserve le contexte, événements et mémoire.

## 5. LangGraph contrôle les transitions

La figure résume C. Ouvrir langgraph_reel.mmd pour le graphe exact généré par LangGraph. Le succès est imposé par les tests, pas annoncé librement par le modèle.

## 6. Quatre agents, quatre responsabilités

Les rôles ne sont pas quatre modèles entraînés. Ils peuvent utiliser le même modèle, de façon séquentielle. Le vérificateur possède aussi un contrôle déterministe.

## 7. Confiance et sécurité du mode local

Le CLI développeur exige la lecture réelle du code et une validation interactive. Aucun agent ni endpoint ne peut accorder la confiance. Les opérations nécessitant isolation sont refusées. Le test à 30 modules valide la mécanique sans LLM ; le projet indépendant absent reste non validé.

## 8. Mémoire, checkpoints et reprise

Faire expliquer les quatre notions avec un exemple. La mémoire ne réentraîne pas les poids du modèle.

## 9. semantics : une migration réellement reproduite

Migration enregistrée : fbed1196-31e8-4681-8032-d64f7940731c. Montrer les JSON et les traces des quatre agents. Les assertions originales restent inchangées.

## 10. Les régressions sont observables

Capture réelle. Une erreur historique reste consultable après validation. Ne pas laisser croire que la capture seule prouve les assertions : les JSON contiennent les résultats.

## 11. Un correctif minimal et vérifié

Le transformateur répare un contrat couvert ; il ne faut pas généraliser // à tous les calculs.

## 12. Pourquoi C ne réussissait que 1/5 ?

Les 25 journaux ont été analysés individuellement. Ne pas assimiler un blocage de sécurité, une panne et une régression. Le corps du HTTP 400 ancien n’existe pas : la cause ne peut pas être inventée.

## 13. Améliorations ciblées, protections conservées

Les AST autorisés n’ont pas été élargis. Plusieurs composants ont changé ensemble : aucun effet causal isolé ne peut être attribué à un seul prompt.

## 14. Les cinq conditions expérimentales

Mêmes fixtures, tests, budgets et paramètres pour la nouvelle étude. Les résultats initiaux restent séparés.

## 15. Résultats initiaux : 25 observations

Le comparatif initial ne prouve aucune supériorité. Les causes sont dans ROOT_CAUSE_ANALYSIS.md.

## 16. Nouvelle campagne : état réel

44 observations sur 75 ; 31 non exécutées. Les blocs A/B/C/D restent incomplets à cause du TPD. Ne pas présenter C comme une supériorité générale.

## 17. Les dénominateurs changent la lecture

Un essai ayant exécuté un premier test puis bloqué une correction est inclus dans le taux conditionnel à exécution. Le taux parmi issues évaluables exclut ces blocages et peut être trompeur à petit N.

## 18. Ablation Tree-sitter et limites scientifiques

Les sources complètes peuvent rendre la structure redondante sur ces petits programmes. Le provider, prompts et contexte changent ensemble. Aucune significativité ou généralisation annoncée.

## 19. Coûts mesurés, sans prix inventé

Les sommes ne se comparent pas sans rappeler N. E comporte trois répétitions, les autres conditions moins. Les appels sans compteurs ne sont pas supposés gratuits.

## 20. Dépôt externe : une limite ouverte

Le poste Windows n’a pas besoin de Docker pour piloter une infrastructure distante. Mais cette infrastructure, ses dépendances et son isolation doivent être autorisées et testées. Aucun fichier ni secret n’a été transmis à un runner.

## 21. Démonstration et livraison reproductibles

Montrer la démonstration enregistrée si le réseau manque, en annonçant qu’il s’agit d’une exécution terminée. Ne pas lancer le worker pendant la campagne CLI. Le script -Stop arrête uniquement les processus qu’il a enregistrés.

## 22. Bilan honnête et questions

Conclure sur ce qui est prouvé. Références : ReAct arxiv:2210.03629 ; Reflexion arxiv:2303.11366 ; documentation Groq, LangGraph, Tree-sitter et sécurité GitHub. Sources et limites détaillées dans le rapport final.
