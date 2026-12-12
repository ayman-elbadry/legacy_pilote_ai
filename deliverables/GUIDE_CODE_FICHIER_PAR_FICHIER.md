# Guide du code réel — fichier par fichier

11 décembre 2026

## [backend/app/__init__.py](../backend/app/__init__.py)

Déclare un paquet Python.

Exemple : Un fichier vide n’est pas un agent ni un runner supplémentaire.

Définitions présentes : initialisation du module

## [backend/app/agents/base_agent.py](../backend/app/agents/base_agent.py)

Socle : permissions, cache de lectures, boucle d’observation et compteurs LLM.

Exemple : Relire le même fichier utilise le cache de cette instance. run_unit_tests n’est jamais mis en cache.

Définitions présentes : BudgetExceeded, BaseAgent

```python
class BudgetExceeded(RuntimeError):
    pass
```

## [backend/app/agents/code_transformer.py](../backend/app/agents/code_transformer.py)

Applique Fissix puis, si nécessaire, un correctif LLM à contexte exact.

Exemple : Après restauration du checkpoint, la base Fissix est reconstruite avant la réparation minimale ; les tests restent protégés.

Définitions présentes : CodeTransformer

```python
class CodeTransformer(BaseAgent):
    name = "code_transformer"
    role = """Produce minimal exact-context Python source edits, only for the task's allowed files.
Use verifier feedback to fix regressions. Preserve features; never change tests or assertions.
Use remembered failed patches to select a different repair. Do not add dependencies implicitly."""
    role += "\nRepair only the failing expression or API call. Preserve algorithm, names, imports and IO structure. Prefer a one-line edit; do not replace a function with a comprehension or switch input APIs when a direct compatibility method exists."
    allowed = frozenset(
        {"read_source_file", "parse_with_tree_sitter", "deterministic_migration", "apply_patch"}
```

## [backend/app/agents/legacy_analyst.py](../backend/app/agents/legacy_analyst.py)

Inventorie le code et demande une analyse structurée au modèle.

Exemple : Sur semantics, il doit distinguer le risque de division et l’usage de unicode.

Définitions présentes : LegacyAnalyst

```python
class LegacyAnalyst(BaseAgent):
    name = "legacy_analyst"
    role = "Analyze Python architecture, migration risks and missing evidence. Request additional tools if needed."
    allowed = frozenset(
        {"scan_repository", "parse_with_tree_sitter", "read_source_file", "run_static_analysis"}
    )

    def run(self, state):
```

## [backend/app/agents/migration_planner.py](../backend/app/agents/migration_planner.py)

Construit des tâches avec dépendances, périmètre, critères et risques à approuver.

Exemple : Les modifications d’un même fichier sont groupées pour éviter des états intermédiaires déjà connus comme régressifs.

Définitions présentes : MigrationPlanner

```python
class MigrationPlanner(BaseAgent):
    name = "migration_planner"
    role = """Build small incremental Python migration tasks using exact files from the inventory.
Return tasks with unique IDs, dependencies, test acceptance criteria and human_review for semantic changes.
Tests must be preserved. Division, bytes/text, input and iterator semantics require human review.
Group coupled edits within the same source file into ONE task: the full existing test suite runs after each task.
Group mutually dependent modules together. All modules with Python 2 syntax needed by the full test suite must be converted in the SAME atomic task, before its first Python 3 tests. Use the dependency preview and read relevant modules progressively.
Do not split the same file across tasks when that would leave a known regression between tasks.
```

## [backend/app/agents/prompt_context.py](../backend/app/agents/prompt_context.py)

Condense le contexte transmis au modèle sans supprimer les preuves brutes.

Exemple : Le prompt reçoit une trace bornée et signale sa troncature ; les sorties complètes restent enregistrées.

Définitions présentes : project_context, compact_schema, test_evidence, small_sources

```python
def project_context(analysis):
    """Keep complete file names and an explicitly bounded structural preview."""
    data = {key: analysis.get(key) for key in ("files", "metrics", "risk", "missing_information", "parser")}
    data["inventory_preview"] = []
    for item in analysis.get("inventory", []):
        entry = {k: item.get(k) for k in ("file", "python3_syntax", "tree_sitter_errors")}
        entry["symbols"] = item.get("symbols", [])[:4]
        if len(json.dumps(data)) + len(json.dumps(entry)) > 6500:
```

## [backend/app/agents/regression_verifier.py](../backend/app/agents/regression_verifier.py)

Contrôle la syntaxe et les vrais tests, compare la baseline et transmet les erreurs.

Exemple : Une recommandation du modèle ne peut pas transformer une absence de preuve en réussite.

Définitions présentes : RegressionVerifier

```python
class RegressionVerifier(BaseAgent):
    name = "regression_verifier"
    role = """Review executable test evidence and identify actionable repairs or replan when dependencies block.
The deterministic test verdict is authoritative; recommendations cannot turn missing evidence into PASSED.
For assertion failures or NameError within an approved task prefer repair (replan=false).
Replan only when dependency incompatibility or the task scope prevents a targeted repair."""
    allowed = frozenset({"run_unit_tests", "read_source_file", "run_static_analysis"})
```

## [backend/app/api/routes.py](../backend/app/api/routes.py)

Contrôleur HTTP : imports, démarrage, approbation, événements et exports.

Exemple : POST /projects/import/fixture avec fixture_id=semantics crée une provenance explicite. Un ZIP du même nom ne reçoit pas cette autorisation.

Définitions présentes : services, settings, fixtures, import_fixture, upload_zip, github_import, projects, project, create_migration, migrations, migration, migration_source, review_candidate, start, approve, pause, resume, cancel, events, download, report, migration_section, experiment_create, recorded_campaigns, experiments, experiment

```python
def services(request):
    return request.app.state.service, request.app.state.store
```

## [backend/app/core/config.py](../backend/app/core/config.py)

Contrat des variables .env et des limites du système.

Exemple : TEST_RUNNER=local choisit un runner ; il ne rend pas tous les projets exécutables.

Définitions présentes : Settings, get_settings

```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "sqlite:///./runtime/legacypilot.db"
    data_dir: Path = Path("runtime")
    llm_provider: str = "groq"
    llm_model: str = ""
    groq_api_key: str = ""
    ollama_base_url: str = "http://127.0.0.1:11434"
```

## [backend/app/core/security.py](../backend/app/core/security.py)

Validation des chemins, URLs et entrées dangereuses.

Exemple : Un chemin ../secret.py doit être rejeté avant lecture ou écriture.

Définitions présentes : UnsafeInput, sensitive_file, has_secret, safe_path, github_repository

```python
class UnsafeInput(ValueError):
    pass
```

## [backend/app/database/models.py](../backend/app/database/models.py)

Tables SQLAlchemy pour projets, migrations, événements, mémoire, jobs et expériences.

Exemple : Migration.state stocke le contexte courant ; Event conserve les observations dans le temps.

Définitions présentes : uid, now, Base, Project, Migration, Event, Job, Memory, Experiment

```python
def uid():
    return str(uuid4())
```

## [backend/app/database/session.py](../backend/app/database/session.py)

Création des connexions et sessions de base de données.

Exemple : SQLite sert en local. La présence d’un adaptateur PostgreSQL ne prouve pas son déploiement ici.

Définitions présentes : database, initialize

```python
def database(settings):
    options = (
        {"check_same_thread": False, "timeout": 30} if settings.database_url.startswith("sqlite") else {}
    )
    engine = create_engine(settings.database_url, connect_args=options, pool_pre_ping=True)
    if settings.database_url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
```

## [backend/app/llm/providers.py](../backend/app/llm/providers.py)

Interface provider, compatibilité du mode antérieur et doublure de tests.

Exemple : MockLLMProvider sert aux tests du produit. Il n’est pas sélectionnable comme succès de migration dans .env.

Définitions présentes : ProviderError, LLMProvider, LegacyChatProvider, MockLLMProvider

```python
class ProviderError(RuntimeError):
    def __init__(self, message, retry_after=None, http_status=None, kind=None, tokens=0):
        super().__init__(message)
        self.retry_after = retry_after
        self.http_status = http_status
        self.kind = kind
        self.tokens = tokens
```

## [backend/app/llm/reliable_chat.py](../backend/app/llm/reliable_chat.py)

Appels Groq JSON réels, validation, reprises bornées et télémétrie sans secrets.

Exemple : HTTP 429 déclenche un délai borné ; TPD arrête les appels quotidiens. Les champs inconnus du JSON sont rejetés.

Définitions présentes : compact, ReliableChatProvider

```python
def compact(value):
    if isinstance(value, dict):
        return {k: compact(v) for k, v in value.items() if k not in {"title", "default"}}
    if isinstance(value, list):
        return [compact(v) for v in value]
    return value
```

## [backend/app/main.py](../backend/app/main.py)

Entrée FastAPI : configuration, base, routes, CORS et authentification locale.

Exemple : create_app crée une application, pas une migration. La clé Groq reste côté serveur.

Définitions présentes : create_app

```python
def create_app(settings=None):
    cfg = settings or get_settings()
    cfg.prepare()
    engine, sessions = database(cfg)

    @asynccontextmanager
    async def lifespan(app):
        initialize(engine)
```

## [backend/app/repositories/store.py](../backend/app/repositories/store.py)

Transactions, états, journaux, mémoire et réclamation de jobs.

Exemple : claim permet à un worker de réclamer un job queued sans qu’un deuxième worker le réclame simultanément.

Définitions présentes : Store

```python
class Store:
    def __init__(self, sessions):
        self.sessions = sessions

    def get(self, model, key):
        with self.sessions() as session:
            result = session.get(model, key)
            if result is None:
```

## [backend/app/schemas/domain.py](../backend/app/schemas/domain.py)

Contrats Pydantic : tâches, décisions, patches, tests et entrées API.

Exemple : Une SourceEdit nomme un fichier, un ancien texte exact et un nouveau texte. Elle n’autorise pas une commande shell.

Définitions présentes : Verdict, Issue, MigrationTask, ToolRequest, ObservationDecision, AgentDecision, SourceEdit, PatchProposal, TestResult, MigrationCreate, FixtureImport, Approval, GithubImport, ExperimentCreate

```python
class Verdict(StrEnum):
    PASSED = "PASSED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"
    INCONCLUSIVE = "INCONCLUSIVE"
    HUMAN_REVIEW_REQUIRED = "HUMAN_REVIEW_REQUIRED"
```

## [backend/app/services/migration_service.py](../backend/app/services/migration_service.py)

Cas d’usage : importer, copier, créer la migration, approuver et exporter.

Exemple : Le projet original reste conservé ; les modifications se font dans un workspace dédié.

Définitions présentes : MigrationService

```python
class MigrationService:
    def __init__(self, settings, store):
        self.settings, self.store = settings, store

    def import_zip(self, name, data):
        target = self.settings.data_dir / "projects" / uid()
        try:
            result = extract_zip(data, target, self.settings)
```

## [backend/app/testing/__init__.py](../backend/app/testing/__init__.py)

Déclare un paquet Python.

Exemple : Un fichier vide n’est pas un agent ni un runner supplémentaire.

Définitions présentes : initialisation du module

## [backend/app/testing/developer_review.py](../backend/app/testing/developer_review.py)

Autorité de revue humaine : inventaire exact, opérations à examiner, registre signé et validation des variantes.

Exemple : Un changement d’un seul octet crée une nouvelle empreinte. L’agent ne dispose d’aucun outil pour approuver cette empreinte ; le développeur utilise un terminal interactif après lecture du code.

Définitions présentes : canonical, inspect_content, authority, load_record, grant_review, authorize_reviewed, verify_reviewed_content

```python
def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
```

## [backend/app/testing/interpreters.py](../backend/app/testing/interpreters.py)

Détection des Python et construction d’un environnement enfant minimal.

Exemple : Python 2.7.18 est distinct de Python 3. Les tests enfants ne reçoivent pas GROQ_API_KEY.

Définitions présentes : clean_environment, probe, discover

```python
def clean_environment(executable: str):
    result = {
        name: os.environ[name]
        for name in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG")
        if name in os.environ
    }
    result.update(PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    result["PATH"] = (
```

## [backend/app/testing/local_harness.py](../backend/app/testing/local_harness.py)

Lanceur unittest compatible Python 2/3 avec résultats structurés.

Exemple : Les mêmes identifiants doivent passer avant et après. Le marqueur JSON vient d’une exécution, pas du LLM.

Définitions présentes : identifiers, main

```python
def identifiers(suite):
    result = []
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            result.extend(identifiers(item))
        else:
            result.append(item.id())
    return sorted(result)
```

## [backend/app/testing/runners.py](../backend/app/testing/runners.py)

Interface et choix des runners local, static, docker et remote.

Exemple : LocalPythonRunner vérifie puis exécute la copie auditée ; RemoteRunner retourne BLOCKED car il n’est pas opérationnel.

Définitions présentes : TestRunner, DockerRunner, LocalPythonRunner, StaticAnalysisRunner, RemoteRunner, create_runner

```python
class TestRunner(Protocol):
    name: str

    def available(self) -> bool: ...
    def run(self, root: Path, version: str = "3") -> TestResult: ...
    def describe(self) -> dict: ...
```

## [backend/app/testing/trust.py](../backend/app/testing/trust.py)

Provenance, manifeste, empreintes, inventaire exact et variantes sources approuvées.

Exemple : Un correctif plausible mais absent de l’audit reste bloqué. Le LLM ne peut pas modifier sa propre liste d’autorisation.

Définitions présentes : TrustError, normalized_source, digest, ast_digest, manifest, file_set, verify_fixture, source_fixture, authorize_project, verify_authorization

```python
class TrustError(ValueError):
    pass
```

## [backend/app/tools/code_analysis_tools.py](../backend/app/tools/code_analysis_tools.py)

Analyses statiques complémentaires et mesures de code.

Exemple : Une alerte statique est une observation, pas la preuve qu’un calcul métier est correct.

Définitions présentes : run_static_analysis

```python
def run_static_analysis(root):
    reports = {}
    for tool, arguments in {
        "ruff": ["check", "--output-format", "json", "--no-cache", "--isolated", str(root)],
        "bandit": ["-r", str(root), "-f", "json", "--ignore-nosec"],
    }.items():
        try:
            result = subprocess.run(
```

## [backend/app/tools/contracts.py](../backend/app/tools/contracts.py)

Schémas d’arguments des outils et catalogue exposé aux agents.

Exemple : read_source_file attend file, pas files. Une erreur d’argument peut être renvoyée au modèle sans exécuter une action inconnue.

Définitions présentes : ToolArguments, NoArguments, FileArguments, ScanArguments, TestArguments, TransformArguments, PatchArguments, ToolArgumentsError, validate_tool_arguments, tool_catalog

```python
class ToolArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")
```

## [backend/app/tools/git_tools.py](../backend/app/tools/git_tools.py)

Initialisation, checkpoints, diff et restauration du workspace.

Exemple : Le checkpoint Git sauvegarde les fichiers. Il est distinct du checkpoint LangGraph qui sauvegarde le parcours.

Définitions présentes : git, initialize_git, checkpoint, rollback, diff

```python
def git(root: Path, *arguments):
    # Arguments are constructed by the application; no shell, hooks or source config are accepted.
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(
        [
            "git",
            "-c",
```

## [backend/app/tools/patch_tools.py](../backend/app/tools/patch_tools.py)

Fixers Fissix, remplacements exacts, validation syntaxique et protection des tests.

Exemple : Si old apparaît zéro ou deux fois, le patch est refusé : il ne faut pas modifier un endroit ambigu.

Définitions présentes : deterministic_migration, is_test, apply_proposal

```python
def deterministic_migration(source):
    if not source.strip():
        return source
    engine = refactor.RefactoringTool(["fissix.fixes.fix_" + name for name in FIXERS])
    return str(engine.refactor_string(source.rstrip("\n") + "\n", "source.py"))
```

## [backend/app/tools/repository_tools.py](../backend/app/tools/repository_tools.py)

Extraction ZIP, import public et copies dédiées avec limites.

Exemple : L’extraction vérifie le contenu et les chemins ; importer n’autorise pas l’exécution locale.

Définitions présentes : extract_zip, import_github, isolated_workspace

```python
def extract_zip(data: bytes, destination: Path, settings) -> dict:
    if len(data) > settings.max_archive_bytes:
        raise UnsafeInput("Archive exceeds upload limit")
    destination.mkdir(parents=True, exist_ok=False)
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            members = archive.infolist()
            if len(members) > settings.max_files:
```

## [backend/app/tools/sandbox_tools.py](../backend/app/tools/sandbox_tools.py)

Implémentation Docker conservée et comparaison déterministe des tests.

Exemple : compare_baseline compare verdicts, identifiants, nombre de tests et ignorés ; compiler ne suffit pas.

Définitions présentes : DockerSandbox, compare_baseline

```python
class DockerSandbox:
    def __init__(self, settings):
        self.settings = settings

    def available(self):
        if not shutil.which("docker"):
            return False
        try:
```

## [backend/app/tools/tree_sitter_tools.py](../backend/app/tools/tree_sitter_tools.py)

Lecture, Tree-sitter, AST, inventaire, complexité et règles communes de risques.

Exemple : C et D partagent les règles tokenize ; D retire l’arbre et l’outil Tree-sitter. Les mots dans des commentaires ne deviennent pas des instructions.

Définitions présentes : read_source, walk, shared_legacy_risks, parse_source, scan_repository

```python
def read_source(root: Path, file: str, max_bytes=512 * 1024):
    if sensitive_file(file):
        raise UnsafeInput("Private configuration is not readable by source tools")
    target = safe_path(root, file)
    if not target.is_file() or target.stat().st_size > max_bytes:
        raise ValueError("Missing source or file too large")
    data = target.read_bytes()
    if has_secret(data):
```

## [backend/app/workers/worker.py](../backend/app/workers/worker.py)

Consommateur de file durable : crée le contexte et lance ou reprend le graphe.

Exemple : L’API renvoie vite ; le worker effectue les tâches longues. Une exception de quota produit un état bloqué, pas PASSED.

Définitions présentes : process_job, heartbeat, recover_stale, main

```python
def process_job(settings, store, job, provider=None, sandbox=None):
    migration = store.get(Migration, job.migration_id)
    if migration.status in {"cancelled", "cancel_requested"}:
        store.set_status(migration.id, "cancelled")
        store.finish_job(job.id, "cancelled")
        return
    authorization = migration.state.get("fixture_authorization")
    project = store.get(Project, migration.project_id)
```

## [backend/app/workflows/context.py](../backend/app/workflows/context.py)

Raccorde outils autorisés, store, runner, provider, événements et budgets.

Exemple : guard empêche de poursuivre lorsque le budget est épuisé ou que l’utilisateur annule.

Définitions présentes : RunCancelled, WorkflowContext

```python
class RunCancelled(RuntimeError):
    pass
```

## [backend/app/workflows/migration_graph.py](../backend/app/workflows/migration_graph.py)

Orchestration réelle : analyse, baseline, plan, interrupt, transformation, vérification, correction et rollback.

Exemple : Un FAILED peut revenir à transform ; un dépassement borné restaure le checkpoint. Une approbation reprend le thread existant.

Définitions présentes : build_graph, execute_graph

```python
def build_graph(context, checkpointer):
    ctx = context

    def guarded(name, function):
        def node(state):
            ctx.current_state = state
            ctx.guard(state)
            if ctx.store.get(Migration, ctx.migration_id).status == "pause_requested":
```

## [backend/app/workflows/state.py](../backend/app/workflows/state.py)

Structure du contexte partagé entre nœuds LangGraph.

Exemple : baseline_results est la référence ; previous_errors est le feedback ; token_usage est un compteur, pas un secret.

Définitions présentes : MigrationState

```python
class MigrationState(TypedDict, total=False):
    project_id: str
    migration_id: str
    repository_path: str
    source_language: str
    source_version: str
    target_version: str
    configuration: str
```

## [frontend/src/App.tsx](../frontend/src/App.tsx)

Pages réelles : tableau de bord, import, détails, plan, diff, tests et laboratoire.

Exemple : NewMigration importe une fixture ; MigrationDetail lit l’état persistant. Les listes demandent summary=true pour limiter les données.

```python
import { lazy, Suspense, useState, type ReactNode } from 'react';
import { Link, NavLink, Route, Routes, useNavigate, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Activity, ArrowUpRight, Beaker, BookOpen, Box, Check, CheckCircle2, ChevronRight, Code2, Download, FileCode2, FolderGit2, GitBranch, LayoutDashboard, Moon, Play, Plus, Radio, SearchCode, Settings2, ShieldCheck, Sparkles, Sun, Terminal, Upload, X } from 'lucide-react';
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api, download, post, allItems, allEvents as fetchAllEvents } from './services/api';
import {displayTrace} from './services/display';
```

## [frontend/src/components/AgentGraph.tsx](../frontend/src/components/AgentGraph.tsx)

Affichage des quatre rôles à partir des événements réels.

Exemple : Une animation ou un graphe ne suffit pas à prouver la réussite : regarder les tests.

```python
import { Background, Controls, ReactFlow, type Edge, type Node } from '@xyflow/react';
import '@xyflow/react/dist/style.css';

const stages = ['Legacy Analyst', 'Regression Verifier · baseline', 'Migration Planner', 'Validation humaine', 'Code Transformer', 'Regression Verifier', 'Rapport final'];
const nodes: Node[] = stages.map((label, i) => ({ id: String(i), position: { x: i < 4 ? i * 245 : (6 - i) * 245, y: i < 4 ? 30 : 180 }, data: { label }, type: i === 0 ? 'input' : i === 6 ? 'output' : 'default' }));
const edges: Edge[] = stages.slice(1).map((_, i) => ({ id: `e${i}`, source: String(i), target: String(i + 1), type: 'smoothstep' }));
edges.push({ id: 'feedback', source: '5', target: '4', label: 'Échec · corriger', type: 'smoothstep', style: { stroke: '#f6b66b' } });
```

## [frontend/src/components/CodeDiff.tsx](../frontend/src/components/CodeDiff.tsx)

Affichage Monaco des versions avant et après.

Exemple : Choisir la tentative : une ancienne modification peut avoir été restaurée.

```python
import { DiffEditor, loader } from '@monaco-editor/react';
import * as monaco from 'monaco-editor/editor/editor.api.js';
import 'monaco-editor/languages/definitions/python/register.js';
import EditorWorker from 'monaco-editor/editor/editor.worker.js?worker';

(self as unknown as {MonacoEnvironment: unknown}).MonacoEnvironment = { getWorker: () => new EditorWorker() };
loader.config({ monaco });
```

## [frontend/src/components/RecordedCampaigns.tsx](../frontend/src/components/RecordedCampaigns.tsx)

Présente les campagnes enregistrées et sépare les observations des essais non exécutés.

Exemple : Un taux de 5/5 sur une petite condition ne devient pas une preuve de supériorité générale ; les dénominateurs et blocages restent visibles.

```python
import {useQuery} from '@tanstack/react-query';
import {api} from '../services/api';

type Campaign={name:string;observations:number;planned:number;unexecuted:number;configurations:{configuration:string;observations:number;successes:number;block_rate?:number;conditional_success_given_execution?:number;outcomes?:Record<string,number>}[]};
export default function RecordedCampaigns(){
 const data=useQuery({queryKey:['recorded-campaigns'],queryFn:()=>api<{items:Campaign[]}>('/research/campaigns')});
 return <section className="panel"><h2>Résultats scientifiques enregistrés</h2><p>Les moteurs historiques sont conservés séparément des corrections du produit. Les petits effectifs ne prouvent pas une supériorité générale.</p>{data.error&&<div role="alert">{String(data.error)}</div>}{data.data?.items.map(c=><div key={c.name}><h3>{c.name}</h3><p>{c.observations} observations / {c.planned} prévues · {c.unexecuted} non exécutées, exclues des taux.</p><div className="table-wrap"><table><thead><tr><th>Configuration</th><th>Succès / N observé</th><th>Taux global</th><th>Blocage</th><th>Conditionnel exécuté</th></tr></thead><tbody>{c.configurations.map(r=><tr key={r.configuration}><td>{r.configuration}</td><td>{r.successes}/{r.observations}</td><td>{(100*r.successes/r.observations).toFixed(1)} %</td><td>{r.block_rate==null?'Voir analyse initiale':`${(100*r.block_rate).toFixed(1)} %`}</td><td>{r.conditional_success_given_execution==null?'Non calculé dans ce jeu':`${(100*r.conditional_success_given_execution).toFixed(1)} %`}</td></tr>)}</tbody></table></div><p className="muted">Global = succès / observations. Blocage = sécurité + technique + fournisseur / observations. Conditionnel = succès / essais ayant réellement exécuté des tests cibles avec baseline réussie, même ensuite bloqués.</p></div>)}</section>;
```

## [frontend/src/components/RunnerInfo.tsx](../frontend/src/components/RunnerInfo.tsx)

Affiche le runner, les interpréteurs et les limites de confiance.

Exemple : Disponible signifie que les outils existent, pas que tout dépôt est autorisé.

```python
import type { Settings } from '../types';

export default function RunnerInfo({settings}: {settings?: Settings}) {
  const runner = settings?.runner;
  return <section className="panel" aria-label="Configuration du runner">
    <h3>Environnement d’exécution</h3>
    <div className="config-row"><span>Runner configuré</span><strong>{runner?.name || 'Non renseigné'}</strong></div>
```

## [frontend/src/components/TrustReviewInfo.tsx](../frontend/src/components/TrustReviewInfo.tsx)

Affiche l’attente de revue, l’empreinte, les alertes et la procédure du développeur sans accorder de confiance depuis le navigateur.

Exemple : Un ZIP s’analyse sans exécution. Le bouton Reprendre ne peut exécuter sa variante qu’après validation du registre côté runner.

```python
import {useQuery} from '@tanstack/react-query';
import {api} from '../services/api';
import type {Migration} from '../types';

export default function TrustReviewInfo({migration}:{migration:Migration}){
  const required=migration.status==='awaiting_code_review'||(migration.status==='blocked'&&!migration.state.fixture_authorization);
  const data=useQuery({queryKey:['review',migration.id,migration.status],queryFn:()=>api<{candidate:{content_sha256:string;findings:{file:string;line:number;operation:string;requires_isolation:boolean}[]}}> (`/migrations/${migration.id}/review`),enabled:required});
```

## [frontend/src/main.tsx](../frontend/src/main.tsx)

Monte React, le routeur et le cache de requêtes.

Exemple : Le navigateur ne lance pas Python ; il appelle l’API.

```python
import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import App from './App';
import './style.css';
```

## [frontend/src/services/api.ts](../frontend/src/services/api.ts)

Point d’accès HTTP, erreurs, jeton local et téléchargement.

Exemple : Le jeton API de la plateforme n’est pas la clé Groq.

```python
const BASE = import.meta.env.VITE_API_URL || '/api/v1';

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = sessionStorage.getItem('legacypilot-token');
  const headers = new Headers(options.headers);
  if (token) headers.set('Authorization', `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData)) headers.set('Content-Type', 'application/json');
```

## [frontend/src/services/display.ts](../frontend/src/services/display.ts)

Masque les préfixes de dossiers personnels dans les traces affichées et enregistrées à l’écran.

Exemple : Une assertion -2.5 != -3 reste identique ; seul C:/Users/nom est remplacé par %USERPROFILE%. Les preuves brutes stockées ne sont pas modifiées.

```python
// Redact user-home prefixes in displayed traces only. Stored execution evidence is unchanged.
export function displayTrace(value:string):string {
  return value.replace(/[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s":]+/gi,'%USERPROFILE%')
    .replace(/\/(?:home|Users)\/[^/\s":]+/g,'%USERPROFILE%');
}
```

## [frontend/src/style.css](../frontend/src/style.css)

Présentation et règles responsive.

Exemple : Une modification de couleur ne modifie ni la baseline ni un verdict.

## [frontend/src/types.ts](../frontend/src/types.ts)

Types TypeScript des données de l’interface.

Exemple : TestEvidence décrit ce que le backend renvoie ; le type ne remplace pas un résultat réel.

```python
export type Task = { id: string; description: string; files: string[]; risk: string; human_review: boolean; status: string; attempts: number; acceptance: string[]; dependencies: string[] };
export type Change = { file: string; old: string; new: string; diff: string; task: string; attempt: number };
export type TestEvidence = { verdict: string; reason: string; tests_run: number; failures?: number; errors?: number; skipped?: number; stdout?: string; stderr?: string; coverage?: number | null; runner?: string; python_version?: string; trust_status?: string; security_limitations?: string[]; duration?: number };
export type Interpreter = { available: boolean; path?: string; version?: number[] };
export type Runner = { name: string; available: boolean; isolated: boolean; operational?: boolean; project_authorized?: boolean; security_limitations?: string[] };
export type Analysis = { files: string[]; inventory: { file: string; lines: number; python3_syntax: boolean; symbols: {name: string; kind: string; line: number}[] }[]; issues: {file: string; line: number; kind: string; risk: string; evidence: string; message: string}[]; metrics: Record<string, number>; summary?: string; parser: string; dependencies: Record<string, string>; dependency_graph?: {source:string;import:string;resolved_files?:string[]}[] };
export type Migration = { id: string; project_id: string; status: string; created_at: string; state: { configuration: string; runner_name?: string; fixture_authorization?: { fixture_id?: string;kind?:string }; analysis_report?: Analysis; migration_plan?: Task[]; current_task?: number; code_changes?: Change[]; baseline_results?: TestEvidence; test_results?: TestEvidence[]; token_usage: number; iteration_count: number; execution_time: number; previous_errors?: string[]; final_report?: {verdict: string; reason: string; limitations?: string[]; global_tests?: TestEvidence}; completed_tasks: string[]; failed_tasks: string[] } };
```

## Scripts importants

- [Start-LegacyPilot.ps1](../Start-LegacyPilot.ps1) : Démarrage et arrêt des trois services, journaux et contrôle des ports.
- [scripts/run_trusted_migration.py](../scripts/run_trusted_migration.py) : Une exécution réelle d’une fixture, avec approbation développeur explicite.
- [scripts/run_reliability_study.py](../scripts/run_reliability_study.py) : Création initiale du protocole répété ; ne pas le relancer pour écraser un lot existant.
- [scripts/resume_reliability_study.py](../scripts/resume_reliability_study.py) : Reprend uniquement la liste non exécutée, vérifie le moteur et enregistre le quota.
- [scripts/campaign_state.py](../scripts/campaign_state.py) : Écriture atomique et sonde de quota distincte des expériences.
- [scripts/summarize_reliability.py](../scripts/summarize_reliability.py) : Calcule les taux avec dénominateurs explicites.
- [scripts/analyze_root_causes.py](../scripts/analyze_root_causes.py) : Analyse les 25 journaux initiaux sans inventer les détails HTTP manquants.
- [scripts/build_defense_evidence.py](../scripts/build_defense_evidence.py) : Assemble et empreinte les preuves existantes.
- [frontend/tests/record-defense.cjs](../frontend/tests/record-defense.cjs) : Enregistre réellement la navigation dans l’application sur une exécution terminée.
- [scripts/build_final_academic_report.py](../scripts/build_final_academic_report.py) : Produit le rapport final distinct depuis les données brutes.
- [scripts/build_learning_report.py](../scripts/build_learning_report.py) : Produit le rapport pédagogique et la fiche de maîtrise.
- [scripts/validate_final_documents.py](../scripts/validate_final_documents.py) : Vérifie PDF, Word, notebooks et absence de clé dans les documents.
