# Analyse des causes racines — résultats initiaux du 10 décembre 2026

Les 25 observations et leur manifeste sont conservés. Les causes ci-dessous reposent sur les événements enregistrés ; elles ne requalifient pas les blocages en succès.

## Les quatre blocages C

- **files** : première exécution Python 3 = une assertion échouée et une erreur `len(filter)`. Le vérificateur recommande de préserver le contrat de liste. Le LLM réécrit la fonction en compréhension imbriquée, hors des AST audités. Le contrôle de contenu bloque cette variante ; aucune conclusion fonctionnelle sur ce correctif non exécuté.
- **imports** : `readfp` n’existe plus dans Python 3.14. Le LLM choisit `read_string`, alors que la variante auditée conserve StringIO et emploie `read_file`. Le blocage est une restriction d’autorisation, distincte du premier échec réel de test.
- **semantics** : deux assertions échouent (2.5 au lieu de 2 ; -2.5 au lieu de -3). Le vérificateur relit trois fois source et tests sans produire sa décision ; 8 521 tokens dans cette boucle (2 628 + 2 950 + 2 943). L’épuisement technique survient avant la correction. Les observations additionnelles remplacent les précédentes et aucun contrôle des doublons n’existe.
- **products** : HTTP 400 au premier appel analyste, zéro token déclaré et aucune baseline de ce run. Le corps d’erreur n’ayant pas été conservé, sa cause précise est inconnue. Ce n’est ni une preuve de régression ni un blocage du manifeste.

## Facteurs transversaux

Le vérificateur ne reçoit pas initialement le texte des fichiers déjà lus ; il peut les redemander. La boucle autorise les mêmes requêtes et remplace son historique d’observations. Les prompts recopient des résultats de tests complets, dont limites, chemins et sorties déjà présentes. Les schémas incluent les tâches même pour les rôles qui n’en ont pas besoin. Les corrections repartent du checkpoint Python 2 : le LLM refait des conversions mécaniques et peut introduire une refactorisation inutile.

Le provider historique utilise une fonction de soumission forcée. Les erreurs 400 ne distinguent pas génération de fonction invalide, schéma ou autre rejet. Les compteurs des échecs non documentés restent inconnus. Les quotas et connexions du pilote ne doivent pas être attribués aux 25 runs sans événement correspondant.

## Inventaire des 25 observations

| Cas | Issue terminale | Causes observées | Tokens déclarés |
|---|---|---|---:|
| imports:B | technical_block | functional_regression_observed, tool_selection_exhausted | 11906 |
| files:C | security_block | functional_regression_observed, security_variant_not_audited | 9887 |
| semantics:A | security_block | security_variant_not_audited | 924 |
| files:E | functional_failure | functional_regression_observed | 0 |
| imports:D | security_block | functional_regression_observed, security_variant_not_audited | 13201 |
| products:C | provider_error | provider_http400_detail_unknown | 0 |
| products:A | success | aucune erreur observée | 924 |
| calculator:D | success | aucune erreur observée | 8537 |
| semantics:C | technical_block | functional_regression_observed, tool_selection_exhausted | 15507 |
| calculator:C | success | aucune erreur observée | 8682 |
| products:D | provider_error | provider_http400_detail_unknown | 0 |
| products:E | success | aucune erreur observée | 0 |
| files:A | functional_failure | functional_regression_observed | 812 |
| files:B | functional_failure | functional_regression_observed | 14489 |
| calculator:A | success | aucune erreur observée | 909 |
| imports:A | success | aucune erreur observée | 1053 |
| calculator:E | success | aucune erreur observée | 0 |
| calculator:B | success | aucune erreur observée | 6486 |
| imports:C | security_block | functional_regression_observed, security_variant_not_audited | 8628 |
| imports:E | functional_failure | functional_regression_observed | 0 |
| files:D | security_block | functional_regression_observed, security_variant_not_audited | 11653 |
| semantics:E | functional_failure | functional_regression_observed | 0 |
| semantics:B | functional_failure | functional_regression_observed | 12269 |
| products:B | success | provider_connection | 7038 |
| semantics:D | success | functional_regression_observed | 13324 |

### imports:B — e54d7e43-975b-46d9-affc-19bc4a4f21fc

État : blocked. Catégorie : technical_block. Causes : functional_regression_observed, tool_selection_exhausted. 
Tests cibles : [{"verdict": "FAILED", "tests": 2, "failures": 0, "errors": 1}]
Erreurs terminales : [{"type": "BudgetExceeded", "message": "Agent tool-selection loop exceeded iteration limit", "retry_after": null, "http_status": null}]

### files:C — 6f3e900c-738f-488e-aaf4-b233702a01d8

État : blocked. Catégorie : security_block. Causes : functional_regression_observed, security_variant_not_audited. 
Tests cibles : [{"verdict": "FAILED", "tests": 2, "failures": 1, "errors": 1}, {"verdict": "BLOCKED", "tests": 0, "failures": 0, "errors": 0}]
Erreurs terminales : []
Motif final : Source variant not audited for local execution: files.py Use a reviewed isolated remote runner for external code.
Dernière proposition non exécutée :
```python
def normalized_lines(text):
    return [line for line in (line.strip() for line in text.splitlines()) if line]


def count_lines(text):
    return len(normalized_lines(text))

```

### semantics:A — 30137054-7173-44f1-99a1-635d987a6989

État : blocked. Catégorie : security_block. Causes : security_variant_not_audited. 
Tests cibles : [{"verdict": "BLOCKED", "tests": 0, "failures": 0, "errors": 0}]
Erreurs terminales : []
Motif final : Source variant not audited for local execution: semantics.py Use a reviewed isolated remote runner for external code.
Dernière proposition non exécutée :
```python
def split_bill(total, people):
    # Business contract: integer currency units, round down as in Python 2.
    return int(total / people)


def label(value):
    return str(value)

```

### files:E — 8a31ce3d-ef6b-4dd4-bae3-e4936e4f3265

État : human_review_required. Catégorie : functional_failure. Causes : functional_regression_observed. 
Tests cibles : [{"verdict": "FAILED", "tests": 2, "failures": 1, "errors": 1}]
Erreurs terminales : []
Motif final : Task failed; checkpoint restored

### imports:D — bfacc830-8926-4c6d-a64c-b62f5cd89be1

État : blocked. Catégorie : security_block. Causes : functional_regression_observed, security_variant_not_audited. 
Tests cibles : [{"verdict": "FAILED", "tests": 2, "failures": 0, "errors": 1}, {"verdict": "BLOCKED", "tests": 0, "failures": 0, "errors": 0}]
Erreurs terminales : []
Motif final : Source variant not audited for local execution: legacy_imports.py Use a reviewed isolated remote runner for external code.
Dernière proposition non exécutée :
```python
import configparser
import queue
from io import StringIO


def parse_config(text):
    config = configparser.ConfigParser()
    config.read_string(text)
    return config.get('app', 'name')


def queue_value(value):
    pending = queue.Queue()
    pending.put(value)
    return pending.get()

```

### products:C — 73766a12-81ba-4668-ae26-0d3720382ae2

État : blocked. Catégorie : provider_error. Causes : provider_http400_detail_unknown. 
Tests cibles : []
Erreurs terminales : [{"type": "ProviderError", "message": "LLM request failed (HTTP 400)", "retry_after": null, "http_status": null}]

### products:A — 0a67b542-40b5-44df-a4fe-fb43fae27a72

État : completed. Catégorie : success. Causes : aucune. 
Tests cibles : [{"verdict": "PASSED", "tests": 2, "failures": 0, "errors": 0}]
Erreurs terminales : []
Motif final : Same existing tests pass; equivalence beyond this coverage remains unproven

### calculator:D — 49d5f6cd-eded-4327-af7e-728b74437987

État : completed. Catégorie : success. Causes : aucune. 
Tests cibles : [{"verdict": "PASSED", "tests": 2, "failures": 0, "errors": 0}]
Erreurs terminales : []
Motif final : Same existing tests pass; equivalence beyond this coverage remains unproven

### semantics:C — c30a6aca-e5b3-428b-a1b8-a1a4a5cd646a

État : blocked. Catégorie : technical_block. Causes : functional_regression_observed, tool_selection_exhausted. 
Tests cibles : [{"verdict": "FAILED", "tests": 3, "failures": 2, "errors": 0}]
Erreurs terminales : [{"type": "BudgetExceeded", "message": "Agent tool-selection loop exceeded iteration limit", "retry_after": null, "http_status": null}]

### calculator:C — 49bacee0-26f1-4754-8764-191bbf3fb194

État : completed. Catégorie : success. Causes : aucune. 
Tests cibles : [{"verdict": "PASSED", "tests": 2, "failures": 0, "errors": 0}]
Erreurs terminales : []
Motif final : Same existing tests pass; equivalence beyond this coverage remains unproven

### products:D — 4e4fb67c-7cbb-4a13-a2c3-002b3d40a6cd

État : blocked. Catégorie : provider_error. Causes : provider_http400_detail_unknown. 
Tests cibles : []
Erreurs terminales : [{"type": "ProviderError", "message": "LLM request failed (HTTP 400)", "retry_after": null, "http_status": null}]

### products:E — 6dc14a85-dc1a-4ed5-a038-31f303aded28

État : completed. Catégorie : success. Causes : aucune. 
Tests cibles : [{"verdict": "PASSED", "tests": 2, "failures": 0, "errors": 0}]
Erreurs terminales : []
Motif final : Same existing tests pass; equivalence beyond this coverage remains unproven

### files:A — 40ecc470-bb87-45c7-b26b-f0bae30fb8e2

État : human_review_required. Catégorie : functional_failure. Causes : functional_regression_observed. 
Tests cibles : [{"verdict": "FAILED", "tests": 2, "failures": 1, "errors": 1}]
Erreurs terminales : []
Motif final : Task failed; checkpoint restored

### files:B — b24d4160-4ffe-43ee-970f-b7d93a03c2c4

État : human_review_required. Catégorie : functional_failure. Causes : functional_regression_observed. 
Tests cibles : [{"verdict": "FAILED", "tests": 2, "failures": 1, "errors": 1}]
Erreurs terminales : []
Motif final : Task failed; checkpoint restored

### calculator:A — c730d818-843e-4a51-905a-dda046cd65b2

État : completed. Catégorie : success. Causes : aucune. 
Tests cibles : [{"verdict": "PASSED", "tests": 2, "failures": 0, "errors": 0}]
Erreurs terminales : []
Motif final : Same existing tests pass; equivalence beyond this coverage remains unproven

### imports:A — f80f2077-9c56-485f-be07-e22a541ba1b9

État : completed. Catégorie : success. Causes : aucune. 
Tests cibles : [{"verdict": "PASSED", "tests": 2, "failures": 0, "errors": 0}]
Erreurs terminales : []
Motif final : Same existing tests pass; equivalence beyond this coverage remains unproven

### calculator:E — f2db9197-4683-4cc8-881f-3384cd6c0318

État : completed. Catégorie : success. Causes : aucune. 
Tests cibles : [{"verdict": "PASSED", "tests": 2, "failures": 0, "errors": 0}]
Erreurs terminales : []
Motif final : Same existing tests pass; equivalence beyond this coverage remains unproven

### calculator:B — abf3561a-b69d-443e-9b0c-0f3457d190a0

État : completed. Catégorie : success. Causes : aucune. 
Tests cibles : [{"verdict": "PASSED", "tests": 2, "failures": 0, "errors": 0}]
Erreurs terminales : []
Motif final : Same existing tests pass; equivalence beyond this coverage remains unproven

### imports:C — 2df4c0b5-a4b8-4f7a-a324-df7874cc84ae

État : blocked. Catégorie : security_block. Causes : functional_regression_observed, security_variant_not_audited. 
Tests cibles : [{"verdict": "FAILED", "tests": 2, "failures": 0, "errors": 1}, {"verdict": "BLOCKED", "tests": 0, "failures": 0, "errors": 0}]
Erreurs terminales : []
Motif final : Source variant not audited for local execution: legacy_imports.py Use a reviewed isolated remote runner for external code.
Dernière proposition non exécutée :
```python
import configparser
import queue
from io import StringIO


def parse_config(text):
    config = configparser.ConfigParser()
    config.read_string(text)
    return config.get('app', 'name')


def queue_value(value):
    pending = queue.Queue()
    pending.put(value)
    return pending.get()

```

### imports:E — 6944fc0c-fc04-45f3-8c7e-e00c7d825238

État : human_review_required. Catégorie : functional_failure. Causes : functional_regression_observed. 
Tests cibles : [{"verdict": "FAILED", "tests": 2, "failures": 0, "errors": 1}]
Erreurs terminales : []
Motif final : Task failed; checkpoint restored

### files:D — 2cda1d91-60f1-4d1e-aac4-8b8183acd7c3

État : blocked. Catégorie : security_block. Causes : functional_regression_observed, security_variant_not_audited. 
Tests cibles : [{"verdict": "FAILED", "tests": 2, "failures": 1, "errors": 1}, {"verdict": "BLOCKED", "tests": 0, "failures": 0, "errors": 0}]
Erreurs terminales : []
Motif final : Source variant not audited for local execution: files.py Use a reviewed isolated remote runner for external code.
Dernière proposition non exécutée :
```python
def normalized_lines(text):
    return [line.strip() for line in text.splitlines() if line.strip()]


def count_lines(text):
    return len(normalized_lines(text))

```

### semantics:E — 3ea7b641-5b1b-4c35-8eb2-51a27e933888

État : human_review_required. Catégorie : functional_failure. Causes : functional_regression_observed. 
Tests cibles : [{"verdict": "FAILED", "tests": 3, "failures": 2, "errors": 0}]
Erreurs terminales : []
Motif final : Task failed; checkpoint restored

### semantics:B — a9130ffc-68eb-44ee-8573-b20add33f14f

État : human_review_required. Catégorie : functional_failure. Causes : functional_regression_observed. 
Tests cibles : [{"verdict": "FAILED", "tests": 3, "failures": 2, "errors": 0}]
Erreurs terminales : []
Motif final : Task failed; checkpoint restored

### products:B — 63167465-accd-48bb-ad38-928fe6c711ee

État : completed. Catégorie : success. Causes : provider_connection. 
Tests cibles : [{"verdict": "PASSED", "tests": 2, "failures": 0, "errors": 0}]
Erreurs terminales : [{"type": "ProviderError", "message": "LLM transport or structured output error: ConnectError", "retry_after": null, "http_status": null}]
Motif final : Same existing tests pass; equivalence beyond this coverage remains unproven

### semantics:D — c05eded1-e7b1-4303-b8c2-ae0fe6453a02

État : completed. Catégorie : success. Causes : functional_regression_observed. 
Tests cibles : [{"verdict": "FAILED", "tests": 3, "failures": 2, "errors": 0}, {"verdict": "PASSED", "tests": 3, "failures": 0, "errors": 0}]
Erreurs terminales : []
Motif final : Same existing tests pass; equivalence beyond this coverage remains unproven

## Limites de l’attribution

HTTP 400 details were not retained; format/argument/model cause cannot be established retrospectively.
No explicit 429 error event in a successful run does not establish absence of internal retries in the old provider.
A plausible but unapproved repair was never executed locally; its correctness is not established.

Analyse structurée complète : reports/root_causes_original.json. Les tokens correspondent aux compteurs disponibles, pas à un coût monétaire ni à une consommation inconnue reconstruite.
