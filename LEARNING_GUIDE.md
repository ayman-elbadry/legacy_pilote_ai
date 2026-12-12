# Comprendre LegacyPilot AI

## Le trajet d’une requête

Le navigateur appelle api.ts, unique point d’accès HTTP. TanStack Query conserve l’état des requêtes et rafraîchit les données. Les routes FastAPI valident les entrées Pydantic, puis le service réalise l’opération métier. Store centralise les transactions SQLAlchemy. Un lancement crée un Job ; le worker, processus indépendant, le réclame atomiquement puis lance le graphe.

## Pourquoi ces technologies ?

FastAPI fournit validation et OpenAPI ; Pydantic vérifie les contrats entre agents ; SQLAlchemy permet SQLite en développement et PostgreSQL en déploiement. LangGraph exprime des transitions conditionnelles avec checkpoints et interruptions humaines. Tree-sitter accepte des syntaxes legacy que l’AST Python 3 rejette. Fissix propose des conversions connues, moins variables qu’un LLM pour les cas mécaniques. Git matérialise les états et les rollbacks. Docker est une option de confinement ; le runner local est une exception restreinte aux fixtures auditées et ne fournit pas une isolation équivalente.

React découpe l’interface en composants. React Router représente les pages, Monaco présente les différences de code, React Flow représente le graphe et Recharts affiche des mesures issues du backend. Tailwind est intégré via le plugin Vite ; les styles applicatifs ajoutent une identité cohérente et le responsive.

## Comment les agents communiquent-ils ?

Ils ne discutent pas librement entre eux : ils lisent et écrivent un MigrationState partagé. L’analyste produit un rapport, le planificateur des tâches, le transformateur des patches et le vérificateur un verdict. Une décision structurée peut demander un outil supplémentaire. Le graphe choisit ensuite le nœud suivant selon le verdict et les budgets.

## Comment lire le graphe ?

Suivre migration_graph.py : START vérifie le runner et l’autorisation, puis choisit les références A/E ou le flux complet. Le plan atteint interrupt ; l’état est sauvegardé. Le même thread_id est ensuite repris avec Command(resume=...). Verify choisit accept, transform, replan ou rollback. Les conditions sont des règles déterministes, jamais une déclaration libre de réussite par le modèle.

## Comment Tree-sitter est-il utilisé ?

Édition expérimentale du 11 décembre : le risque publié utilise désormais des règles tokenize communes à C/D. Tree-sitter conserve la structure, les symboles, imports et positions dans C ; son arbre et son outil sont retirés de D. Les descriptions historiques des patterns syntaxiques ci-dessous expliquent les motifs couverts, mais la nouvelle comparaison ne retire plus toutes les règles quand Tree-sitter est absent. Voir le rapport académique final pour les limites de cette ablation.

Le parser transforme les octets UTF-8 en arbre syntaxique. Le parcours collecte définitions, imports et occurrences syntaxiques comme print_statement, identifier xrange ou opérateur /. Une chaîne contenant « print » n’est donc pas confondue avec une instruction print. Les positions servent à joindre chaque problème à un fichier et une ligne. Les changements mécaniques sont ensuite délégués à Fissix ; Tree-sitter n’est pas un vérificateur de sémantique.

## Deux mémoires

Le state courant garde le contexte d’une migration ; les checkpoints LangGraph permettent la reprise du flot. Agent_memories conserve les décisions et patches échoués. La prochaine réparation reçoit ces échecs. Une mémoire n’est pas un entraînement du modèle et n’améliore pas ses poids. Son utilité doit être mesurée dans les expériences.

## Tests et preuves

Les tests pytest du produit vérifient ses règles de contrôle, avec des réponses LLM contrôlées. Les fixtures de confiance utilisent des interpréteurs réels via LocalPythonRunner. Les imports ZIP/GitHub inconnus sont bloqués localement. StaticAnalysisRunner n’exécute rien et RemoteRunner reste non opérationnel. La baseline Python source et les tests Python cible doivent correspondre. Une compilation correcte ne garantit pas qu’une division entière ou un encodage se comporte pareil. Des tests incomplets ne démontrent pas l’équivalence totale.

## Ajouter un agent

Créer un rôle héritant de BaseAgent, définir prompt et allowed, valider sa sortie par un schéma Pydantic, enregistrer son nœud dans StateGraph et préciser ses transitions. Écrire des tests de contrôle d’accès aux outils, de limites, d’échec et de reprise. Ne pas fournir un outil shell universel.

## Ajouter un langage

Définir une interface d’adaptateur avec scan, lecture, analyse syntaxique, transformations, validation et runner sandbox. Ajouter la grammaire Tree-sitter, les DTO de migration et des fixtures avec baseline. Ne déclarer le langage supporté qu’après une migration exécutée et vérifiée. Le graphe peut rester commun ; les outils changent.

## Changer de fournisseur LLM

Configurer .env et redémarrer le worker. Pour un nouveau provider, implémenter complete(system,payload,schema,max_tokens), valider le JSON par schema.model_validate_json et retourner la consommation réelle. Les erreurs doivent masquer les secrets. Ajouter des tests HTTP avec MockTransport, puis un test d’intégration réel distinct. MockLLMProvider reste réservé aux tests.

## À explorer en binôme

Aymane peut expliquer les nœuds, la file et Git ; Oumaima peut expliquer analyse, preuves, interface et protocole. Chacun doit ensuite pouvoir démontrer le trajet complet d’une tâche et distinguer implémentation, test contrôlé et validation réelle.
