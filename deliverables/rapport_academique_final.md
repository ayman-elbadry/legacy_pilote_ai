# LegacyPilot AI — Rapport académique final distinct

11 décembre 2026

## 1. Résumé et portée de la contribution

LegacyPilot AI, sujet n°26 du Master d’excellence en IA, conserve quatre agents, LangGraph, Tree-sitter, Fissix, Groq, FastAPI, React et SQLite. Une migration réelle de semantics avec baseline Python 2, régression Python 3, correction Groq et validation finale a été reproduite. Ce rapport final est distinct du rapport pédagogique et du rapport académique antérieur.

L’étude initiale contient 25 observations. La nouvelle étude contient 44 observations réellement effectuées sur 75 prévues, avec trois répétitions planifiées de cinq fixtures et cinq configurations. 31 essais restent non exécutés. Le bilan conserve tous les succès, échecs et blocages et ne conclut pas à une supériorité générale du multi-agents.

Mots-clés : IA agentique ; migration Python 2/3 ; LangGraph ; Tree-sitter ; tests de régression ; revue humaine ; reproductibilité.

Abstract — LegacyPilot AI coordinates four specialized roles to migrate Python 2 code while retaining behavioral evidence. A real Groq-assisted migration reproduced a Python 2 baseline, two Python 3 division regressions, corrective feedback and passing final tests. The product audit adds exact-version developer review for independent projects, atomic queue submission, bounded context previews and a portable Windows installer. The historical experimental engine is preserved separately from product changes. Recorded failures, security blocks and provider errors remain visible. The small fixture corpus and incomplete repetitions do not establish general multi-agent superiority. Local execution requires trusted reviewed code and is not an operating-system sandbox.

Les fixtures préauditées et les projets revus explicitement par un développeur constituent la frontière d’autorisation locale. Chaque variante inconnue exige une nouvelle revue de ses empreintes ; l’approbation d’un plan ne suffit pas. subprocess et venv ne constituent pas une isolation de sécurité. Aucun dépôt externe inconnu n’a été exécuté ou publié.

## 2. Introduction générale et problématique

Un changement de version peut conserver la syntaxe tout en modifiant les calculs. Le cas suivi répartit un montant entier : 5 / 2 vaut 2 sous Python 2, et -5 / 2 vaut -3 ; Python 3 produit 2.5 et -2.5. Les tests métier sont l’oracle partiel. La règle // ne doit pas être appliquée à toutes les divisions sans connaître leur contrat.

```python
def split_bill(total, people):
    return total / people

# Assertions originales, jamais modifiées :
self.assertEqual(split_bill(5, 2), 2)
self.assertEqual(split_bill(-5, 2), -3)
```

Les quatre rôles séparent compréhension, planification, transformation et vérification. Les observations et outils se rapprochent du principe ReAct ; la mémoire de feedback motive une comparaison avec et sans réparation. Ces références ne constituent pas une preuve des résultats propres à LegacyPilot. Le projet ne réentraîne pas les poids du modèle.

## 3. État de l’art et positionnement

Les conversions mécaniques telles que Fissix traitent des règles syntaxiques connues, mais ne déterminent pas à elles seules le contrat métier d’une division ou d’une API de texte. Les tests de caractérisation constituent un oracle partiel : un succès ne couvre que les assertions réellement exécutées. LegacyPilot conserve les tests originaux plutôt que de les réécrire pour rendre une transformation acceptable.

ReAct (Yao et al., ICLR 2023) étudie des décisions combinant observations et actions outillées. Notre système s’en inspire avec des demandes d’outils encodées en JSON, validées avant exécution ; cela ne signifie pas que son protocole expérimental reproduit ReAct. Reflexion (Shinn et al., 2023) motive l’utilisation de feedback textuel et de mémoire. Ici, la mémoire SQLite conserve des observations et erreurs, sans réentraîner les poids de Groq.

La contribution étudiée est une orchestration traçable de quatre rôles, des conversions mécaniques et une boucle de tests/correction. Les ablations comparent cette architecture à des variantes sous conditions décrites. Les références bibliographiques apportent un cadre conceptuel ; leurs résultats ne sont jamais transférés à nos mesures. Le confinement d’un programme inconnu et son autorisation humaine sont deux questions distinctes.

## 4. Architecture technique et invariants

![Architecture des modules réellement présents ; les flèches représentent les dépendances de contrôle et de preuve.](figures/architecture_finale.png)

React appelle FastAPI ; MigrationService crée le workspace et les checkpoints Git. Le worker consomme une file SQLite et exécute le StateGraph LangGraph. SQLite conserve les événements, états, mémoires et checkpoints du graphe. Le plan provoque une interruption ; une approbation explicite reprend le même thread. Git restaure les fichiers en cas d’échec de tâche. Les deux stockages ne forment pas une transaction distribuée.

| Composant | Responsabilité réelle |
|---|---|
| Legacy Analyst | Inventaire, risques et observations avec outils autorisés. |
| Migration Planner | Tâches, dépendances, critères et signalement des risques. |
| Code Transformer | Fissix puis réparation LLM à contexte exact, tests protégés. |
| Regression Verifier | Tests réels, comparaison à la baseline et feedback. |
| TestRunner | local, static, docker optionnel, remote préparé non opérationnel. |

```python
subprocess.run(
    [executable, *flags, str(harness), str(snapshot)],
    shell=False, timeout=settings.test_timeout_seconds,
    capture_output=True, env=clean_environment(executable),
)
```

L’extrait illustre le contrat du runner ; le code complet se trouve dans backend/app/testing/runners.py. Avant cette commande, provenance, manifeste, fichiers, tests et AST de variantes approuvées sont vérifiés, puis la copie temporaire est contrôlée à nouveau. Aucun résultat JSON LLM n’autorise directement une commande système.

## 5. Graphe LangGraph et contrôle de la migration

![Chemin de la configuration C : approbation, tests, feedback et rollback ; branches A/E omises pour la lisibilité.](figures/langgraph_reel.png)

Le graphe complet réellement construit par build_graph(...).get_graph().draw_mermaid() est livré dans figures/langgraph_reel.mmd. Il conserve également les branches de sélection A/E, replanification et rollback. Le dessin ci-dessus détaille le chemin principal de C sans prétendre montrer toutes les arêtes. Les tests réels du vérificateur décident de la correction, de la validation ou de l’arrêt ; l’approbation du plan ne modifie jamais les règles d’autorisation du runner local.

## 6. Analyse des 25 observations initiales

| Configuration | Succès initiaux |
|---|---|
| A | 3/5 |
| B | 2/5 |
| C | 1/5 |
| D | 2/5 |
| E | 2/5 |

Les catégories terminales de l’analyse initiale sont : technical_block : 2, security_block : 5, functional_failure : 6, provider_error : 2, success : 10. Une issue bloquée peut aussi avoir révélé une régression avant son blocage. Ces dimensions ne doivent pas être confondues.

| Blocage C | Cause racine établie |
|---|---|
| files | Régression du contrat de liste, puis compréhension non auditée bloquée avant exécution. |
| imports | readfp supprimé en Python 3.14, puis choix de read_string hors variante auditée read_file. |
| semantics | Deux régressions détectées ; vérificateur relisant source et tests pendant trois rounds sans décision. |
| products | HTTP 400 avant baseline, sans corps d’erreur conservé ; cause exacte non déterminable. |

Le rapport détaillé docs/ROOT_CAUSE_ANALYSIS.md et le JSON reports/root_causes_original.json décrivent individuellement les 25 cas, les erreurs et les propositions non exécutées. Un HTTP 400 ancien n’est pas automatiquement classé comme erreur de format. Les quotas du pilote ne sont pas attribués aux essais sans événement probant.

## 7. Améliorations de fiabilité et coût du contexte

Les petits fichiers sources et tests sont fournis dès la première décision. Les lectures identiques sont mémorisées au sein d’une instance d’agent ; les processus de tests ne sont jamais mis en cache. Les observations additionnelles sont conservées, les doublons ne sont pas réexécutés et le dernier round demande explicitement une décision finale. Les limites de boucles et budgets restent actives.

Les schémas Pydantic rejettent les champs supplémentaires. Analyste et vérificateur reçoivent un schéma d’observation sans la définition inutile des tâches. Les résultats de tests transmis au modèle sont condensés ; les sorties complètes restent dans les preuves. Avant une correction, Fissix reconstruit la base mécanique, puis le LLM est invité à modifier une expression ou une API, sans refactoriser l’algorithme.

Le provider Groq utilise le mode JSON avec validation locale, une reprise de format bornée, une reprise de transport bornée et les reprises 429 limitées. Le mode de soumission par outil reste sélectionnable pour compatibilité. La documentation Groq indique que JSON Object Mode garantit la syntaxe JSON, pas la conformité au schéma : Pydantic reste nécessaire. Les paramètres effectifs du modèle, dont reasoning_effort=none, sont fixés dans le manifeste.

```python
class ObservationDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: str
    tools: list[ToolRequest] = []
    recommendations: list[str] = []
    replan: bool = False
```

Les événements fournisseur conservent statut HTTP, catégorie autorisée, délai, durée et compteurs disponibles, sans corps d’erreur contenant du code ou des secrets. Les tokens d’une réponse invalide avec compteur restent chargés. Une requête sans compteur ne permet pas d’inventer une consommation nulle.

## 8. Protocole répété et équité de l’ablation

Trois blocs complets de 25 essais sont planifiés. Chaque bloc utilise les mêmes cinq fixtures et configurations A/B/C/D/E ; l’ordre est mélangé avec des graines dérivées de 2611. Les mêmes paramètres Groq, température, versions, tests, manifeste de confiance et budgets s’appliquent. La nouvelle étude a son propre manifeste, archive du moteur, empreintes et fichiers bruts ; les résultats initiaux sont conservés.

| Condition | Définition |
|---|---|
| A | Une transformation LLM, sans Fissix, réparation ni collaboration. |
| B | Analyse et plan multi-agents, transformation Fissix, vérification déterministe sans correction. |
| C | Architecture avec feedback, mémoire et réparation Groq bornée. |
| D | C sans arbre Tree-sitter ni outil de parsing Tree-sitter. |
| E | Fissix seul, sans requête LLM. |

L’ancienne ablation perdait toutes les règles de risques quand l’AST Python 3 ne pouvait pas parser du Python 2. La nouvelle détection commune repose sur tokenize, exclut chaînes et commentaires et utilise les mêmes règles pour C et D. Un test vérifie l’égalité des risques sur les fichiers des cinq fixtures. Tree-sitter reste responsable de la structure et des positions dans C ; D conserve l’AST quand il peut parser.

Sur ces petits programmes, les sources complètes rendent certaines informations structurelles redondantes. L’ablation n’isole donc pas une précision générale du parseur. Les changements groupés de prompts, provider et contexte ne permettent pas d’attribuer une amélioration à une seule composante.

## 9. Définitions des taux et dénominateurs

| Indicateur | Définition utilisée |
|---|---|
| Succès global | Succès / essais réellement observés ; les essais jamais lancés sont déclarés séparément. |
| Blocage | Blocages sécurité + techniques + fournisseur / observations. |
| Succès conditionnel à exécution | Succès / essais avec baseline réelle réussie et au moins une exécution cible de tests, y compris les essais partiels ensuite bloqués. |
| Succès parmi évaluables | Succès / issues terminales succès ou échec fonctionnel ; les blocages non résolus sont exclus. Ce taux peut sembler élevé avec un très petit dénominateur. |

Un échec fonctionnel nécessite une preuve de test. Un blocage de variante ne démontre pas que le correctif est faux. Un échec de fournisseur avant baseline n’est pas une régression. Les résultats de l’ancienne et de la nouvelle étude sont présentés séparément, car les conditions ont changé.

## 10. Résultats répétés réellement disponibles

44 observations enregistrées ; 31 planifiées mais non lancées. État du lot : arrêt des appels LLM pour quota quotidien, références E complétées. Les répétitions effectives par configuration sont dans le manifeste et le tableau brut.

La livraison précédente contenait 38 observations. La reprise utilise exclusivement l’archive du moteur historique, vérifiée par empreintes, et ne relance que les entrées absentes. Un nouvel arrêt TPD laisse les autres essais non exécutés. Une erreur fournisseur peut survenir avant baseline ou après des tests réels ; le statut terminal et les observations intermédiaires restent séparés. L’état persistant et les erreurs sont conservés dans experiments/reliability-v2/resume_state.json et study.json.

| Condition | N | Succès | Taux global |
|---|---|---|---|
| A | 7 | 6/7 | 85.7 % |
| B | 8 | 4/8 | 50.0 % |
| C | 5 | 5/5 | 100.0 % |
| D | 9 | 4/9 | 44.4 % |
| E | 15 | 6/15 | 40.0 % |

| Condition | Bloc 1 : N/succès | Blocs 2 et 3 : N/succès |
|---|---|---|
| A | 5/4 | 2/2; 0/0 |
| B | 5/2 | 3/2; 0/0 |
| C | 5/5 | 0/0; 0/0 |
| D | 5/3 | 4/1; 0/0 |
| E | 5/2 | 5/2; 5/2 |

| Condition | Taux de blocage | Succès parmi essais exécutés |
|---|---|---|
| A | 0.0 % | 6/7 = 85.7 % |
| B | 12.5 % | 4/7 = 57.1 % |
| C | 0.0 % | 5/5 = 100.0 % |
| D | 55.6 % | 4/8 = 50.0 % |
| E | 0.0 % | 6/15 = 40.0 % |

![Toutes les issues terminales sont conservées. Une couleur représente une catégorie, pas une mesure d’équivalence complète.](figures/reliability_outcomes.png)

Arrêt pour quota : {"observed_on": "c5ca6e29-0e84-4517-b506-e874f3242a7e", "reason": "LLM quota/rate limit reached (TPD); resume later"}

Les effectifs, catégories et taux sont descriptifs. Trois répétitions sur les mêmes cinq fixtures ne sont pas quinze projets indépendants. Aucun test de significativité ni classement général n’est revendiqué. Les petits dénominateurs conditionnels et les variantes préauditées peuvent fortement influencer les résultats.

## 11. Tokens, reprises et durées

Télémétrie du nouveau lot : provider_requests = 107, llm_calls = 62, quota_events = 45, connection_events = 0, format_events = 0. Ces compteurs incluent les incidents récupérés par retry ; ils ne représentent pas tous des échecs terminaux. Les HTTP 400 initiaux restent de cause inconnue, car le détail n’avait pas été journalisé.

| Condition | Tokens déclarés | Durée totale en secondes |
|---|---|---|
| A | 4850 | 61.31 |
| B | 19057 | 159.83 |
| C | 21342 | 263.15 |
| D | 31251 | 293.30 |
| E | 0 | 65.35 |

![Sommes sur les observations disponibles ; les effectifs et reprises diffèrent. Aucun tarif monétaire n’est supposé.](figures/reliability_costs.png)

Les durées utilisent les horodatages réels de création et de fin et incluent attente fournisseur et contrôle. Le défaut historique perdant le temps avant approbation a été corrigé et testé. Les compteurs du moteur historique restent conservés séparément dans le premier jeu. Les tokens sont les valeurs retournées par le fournisseur, pas une estimation de facture complète des appels sans compteur.

## 12. Reproductibilité de semantics et preuves de soutenance

L’exécution reproduite retenue est fbed1196-31e8-4681-8032-d64f7940731c, avec 6328 tokens déclarés. La baseline exécute trois tests sous Python 2.7.18. Fissix corrige unicode mais conserve / ; les tests positifs et négatifs échouent. Le vérificateur produit un feedback, Groq corrige le code, puis les trois tests et la validation globale passent sous Python 3.14.

```python
def split_bill(total, people):
    # Business contract: integer currency units, round down as in Python 2.
    return total // people


def label(value):
    return str(value)
```

![Capture réelle de la baseline Python 2 : trois tests exécutés et réussis.](defense/production-audit/baseline-produit.png)

![Capture réelle des deux régressions sous Python 3, avant correction. Les traces complètes restent dans les JSON.](defense/production-audit/regressions-produit.png)

![Trois tests réussis après feedback et correction Groq ; même inventaire de tests.](defense/production-audit/finaux-produit.png)

![Partie visible du diff réel de correction : / devient // pour le contrat testé ; aucune assertion n’est réécrite.](defense/production-audit/diff-produit.png)

Le dossier deliverables/defense contient code avant/après, baseline, plan approuvé, premier patch, deux erreurs, feedback, correction, tests finaux, diff Git et traces des quatre agents. Les fichiers checksums.json attestent l’intégrité des paquets. La vidéo WebM et sa page HTML sont lisibles hors ligne et indiquent qu’il s’agit d’une exécution déjà terminée.

Une reproduction n’est pas la promesse d’un résultat identique à chaque nouvel appel : le service distant et ses quotas restent variables. La vidéo de secours conserve une preuve vérifiable sans présenter des appels simulés comme un lancement en direct.

## 13. Audit final du produit et installation reproductible

La suite du produit comporte 151 tests backend réussis, 11 tests frontend et 7 parcours Chromium. Les doublures de fournisseur utilisées par les tests sont explicitement distinctes de la migration Groq réelle présentée ci-dessus. Le moteur du produit corrigé et ses empreintes sont séparés du moteur expérimental d6a7521, pour ne pas mélanger les conditions.

Les corrections couvrent la soumission atomique des jobs, la conservation des demandes d’annulation, les fichiers de package vides, l’encodage avant écriture de patches multifichiers, les lectures mises en cache invalidées par contenu, les dépendances ordonnées, les aperçus de contexte bornés et le chargement complet des événements. Research Lab montre les vrais jeux de données, leurs dénominateurs et les essais non lancés. FINAL_AUDIT.md décrit causes, gravité, corrections et preuves.

Une autorisation humaine est désormais possible pour un nouveau projet approprié au mode local : inventaire sans exécution, lecture réelle du code, validation interactive d’une empreinte et registre signé hors workspace. Les variantes inconnues suspendent le graphe avant exécution, jusqu’à une nouvelle revue ; les tests et fichiers protégés restent identiques. Les motifs demandant une isolation sont refusés. Aucun endpoint ou outil d’agent ne peut accorder cette autorisation. Une signature HMAC ne protège pas contre un compte Windows compromis.

Le test de taille moyenne crée lui-même 30 modules/classes et 30 tests connus, utilise réellement Fissix et Python 2/3, attend la revue de la variante, reprend et vérifie l’export. Les autorisations y sont une préparation contrôlée de test ; ce n’est pas une migration Groq d’un dépôt externe ni une validation de legacy_inventory_python2.zip, absent lors de la recherche.

Install-LegacyPilot.ps1 a été exécuté dans un dossier distinct sans copier le venv, node_modules ou le .env privé. L’installation des dépendances, le build, le démarrage des trois services et la persistance après arrêt/redémarrage ont été vérifiés. Les outils système du même PC et les caches de téléchargement restent utilisés ; un second ordinateur physique n’a pas été testé. Voir reports/clean-install-validation.json et docs/INSTALLATION_FINALE.md.

## 14. Dépôts externes et sécurité de l’exécution

Bottle 0.12.8, Click 3.3 et Requests v2.2.1 ont été étudiés statiquement aux commits de datasets/sources.json. Bottle utilise un lanceur unittest et des profils de dépendances optionnels ; Click requiert pytest/colorama et une locale adaptée ; Requests conserve un environnement pytest ancien. Leur exécution n’a pas été validée. Les détails et contraintes sont dans docs/EXTERNAL_REPOSITORIES_STUDY.md.

Une VM hébergée jetable avec conteneurs restreints pourrait fournir une alternative distante. Les sources publiques exactes et dépendances doivent être revues, le processus de test ne doit recevoir aucun secret, credentials ou socket Docker. Réseau, disque, processus, ressources et durée doivent être contraints. Les permissions GitHub et masques de logs ne constituent pas à eux seuls cette isolation.

Aucun de ces dépôts n’a été exécuté localement, publié ou envoyé à un service distant. RemoteRunner demeure préparé mais non opérationnel. La faisabilité documentaire n’est pas une validation d’infrastructure.

## 15. Validation du produit et limites

Les rapports de tests enregistrent 151 tests backend réussis, 11 tests frontend et 7 parcours navigateur. Les tests du produit avec doublures sont distincts des migrations réellement exécutées. Les nouvelles vérifications portent sur cache de lectures, conservation du contexte, validation des réponses, comptage des retries et équité des risques C/D.

Limites : petit corpus, une seule famille de versions, variante locale restreinte par audit, oracle de tests incomplet, absence d’exécution externe et de couverture des fixtures, modèle hébergé non entièrement contrôlable, résultats de provider sans compteurs parfois inconnus, plateforme mono-opérateur. Le succès des tests ne prouve pas une équivalence totale.

Le runner local conserve les droits de l’utilisateur Windows. Les empreintes, timeout, environnement minimal et flags Python limitent les entrées et l’exposition, pas l’accès au système. Aucun résultat scientifique ne justifie de supprimer ces contrôles.

## 16. Perspectives et conclusion

L’analyse des causes a séparé les restrictions de confiance des régressions et des pannes du fournisseur. Les améliorations ciblent le contexte utile, les relectures, les schémas et les reprises bornées. Les résultats répétés, même défavorables, restent décrits par leurs effectifs réels et leurs dénominateurs.

Les prochaines étapes sont la validation d’un service distant autorisé, l’élargissement indépendant du corpus, une annotation des risques, davantage de répétitions et des ablations séparant prompts, provider et mémoire. Aucune supériorité artificielle des agents ni généralisation de sécurité à du code inconnu n’est annoncée.

## 17. Références et annexes vérifiables

| Source | Usage |
|---|---|
| LangGraph — https://docs.langchain.com/oss/python/langgraph/persistence | Checkpoints, threads et persistance du graphe. |
| Tree-sitter — https://tree-sitter.github.io/py-tree-sitter/ | Analyse syntaxique et API des liaisons Python. |
| ReAct, Yao et al., ICLR 2023 — arxiv.org/abs/2210.03629 | Contexte des décisions et actions outillées. |
| Reflexion, Shinn et al., 2023 — arxiv.org/abs/2303.11366 | Contexte du feedback et de la mémoire, sans transposer leurs résultats. |
| Groq — console.groq.com/docs/structured-outputs | JSON Object Mode et nécessité de valider le schéma. |
| Groq — console.groq.com/docs/rate-limits | Quotas, en-têtes et Retry-After. |
| GitHub — docs.github.com/en/actions/concepts/security/compromised-runners | Risques de jetons et exfiltration ; service distant non validé. |
| Code et preuves locales | experiments/reliability-v2, reports, deliverables/defense et docs/ROOT_CAUSE_ANALYSIS.md. |

Documentation Groq et GitHub consultée pour cette édition du 11 décembre 2026. Les versions et paramètres réellement utilisés figurent dans les manifestes ; les résultats viennent exclusivement des journaux locaux.

