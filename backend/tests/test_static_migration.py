"""Static mode contracts; provider doubles are explicit unit setup, never Groq evidence."""

import io
import zipfile
from pathlib import Path

import pytest

from app.database.models import Migration
from app.llm.providers import MockLLMProvider
from app.schemas.domain import MigrationCreate
from app.testing.runners import LocalPythonRunner
from app.tools.static_migration import classify_tests
from app.workers.worker import process_job
from conftest import archive, decision


def test_static_workflow_never_executes_or_grants_execution(settings, store, service, tmp_path, monkeypatch):
    marker = tmp_path / 'must-not-be-created'
    source = "from pathlib import Path\nPath(%r).write_text('EXECUTED')\nprint 1\n" % marker.as_posix()
    tests = "import unittest\nclass Contract(unittest.TestCase):\n def test_value(self):\n  print 'contract'\n  self.assertEqual(2,2)\n"
    project = service.import_zip('unsafe.zip', archive({'app.py': source, 'tests/__init__.py': '', 'tests/test_contract.py': tests}))
    migration = service.create(MigrationCreate(project_id=project.id, validation_mode='static'))
    monkeypatch.setattr(LocalPythonRunner, 'run', lambda *a, **k: pytest.fail('Static migrations cannot execute project code'))
    provider = MockLLMProvider([decision(), decision(tasks=[{'id':'compatibility','description':'review compatibility','files':['app.py']}]),
        {'summary':'Syntax data reviewed','repair_required':False},
        {'summary':'No additional source correction','edits':[]},
        {'summary':'Candidate source reviewed; no runtime evidence','repair_required':False}])
    service.action(migration.id, 'start')
    process_job(settings, store, store.claim(), provider)
    waiting = store.get(Migration, migration.id)
    assert waiting.status == 'awaiting_approval' and not marker.exists()
    assert waiting.state['baseline_results'] is None and not waiting.state['human_approval']
    assert (Path(waiting.state['repository_path']) / 'app.py').read_text() == source
    # Explicit unit-test plan approval, unrelated to real project/operator approval.
    original_budget=settings.max_tokens_per_run
    service.action(migration.id, 'approve', {'approved':True,'acknowledge_risks':True,'token_budget':120000})
    assert store.get(Migration,migration.id).state['approved_token_budget']==120000
    assert settings.max_tokens_per_run==original_budget
    process_job(settings, store, store.claim(), provider)
    final = store.get(Migration, migration.id)
    assert final.status == 'candidate_ready', final.state.get('previous_errors')
    assert final.state['approved_token_budget']==120000
    assert not marker.exists() and final.state['test_results'] == []
    assert final.state['final_report']['verdict'] == 'INCONCLUSIVE'
    assert final.state['final_report']['global_tests'] is None
    assert service.report(migration.id)['tasks_successful']==2
    assert (settings.data_dir / "migrations" / migration.id / "report/migration.pdf").is_file()
    assert final.state['fixture_authorization'] is None
    assert (Path(project.path) / 'app.py').read_text() == source
    assert (Path(final.state['repository_path']) / 'tests/test_contract.py').read_text() == tests
    assert service.export_filename(migration.id) == 'unsafe-UNVALIDATED.zip'
    with zipfile.ZipFile(io.BytesIO(service.export(migration.id))) as exported:
        assert b'print(1)' in exported.read('project/app.py')
        assert exported.read('project/tests/test_contract.py').decode() == tests
        assert b"print('contract')" in exported.read('test-adaptations/python3/tests/test_contract.py')
        assert 'STATIC_CANDIDATE.txt' in exported.namelist()
        assert exported.read('migration.pdf').startswith(b'%PDF')
    # A candidate can be re-reviewed without granting execution or erasing history.
    service.action(migration.id,'retry')
    process_job(settings,store,store.claim(),MockLLMProvider([
        {'summary':'No further supported edit','edits':[]},
        {'summary':'Static source re-reviewed','repair_required':False},
    ]))
    reviewed=store.get(Migration,migration.id)
    assert reviewed.status=='candidate_ready' and not marker.exists()
    assert len(reviewed.state['report_history'])==1
    assert reviewed.state['fixture_authorization'] is None
    assert reviewed.state['approved_token_budget']==120000


def test_linked_static_run_preserves_blocked_dynamic_run(service, store):
    project = service.import_zip('repo.zip', archive({'app.py':'import ctypes\nprint 1\n'}))
    previous = service.create(MigrationCreate(project_id=project.id))
    store.save_state(previous.id, previous.state, 'awaiting_code_review')
    linked = service.fork_static(previous.id)
    assert linked.id != previous.id and linked.project_id == previous.project_id
    assert linked.state['validation_mode'] == 'static' and linked.state['linked_migration_id'] == previous.id
    assert linked.state['repository_path'] != previous.state['repository_path']
    assert store.get(Migration, previous.id).status == 'awaiting_code_review'
    assert linked.state['fixture_authorization'] is None


def test_static_context_has_no_execution_tool(settings, store, service):
    from app.workflows.context import WorkflowContext
    from app.testing.runners import StaticAnalysisRunner
    from app.agents.regression_verifier import RegressionVerifier

    project = service.import_zip('source.zip', archive({'app.py':'print 1\n'}))
    run = service.create(MigrationCreate(project_id=project.id, validation_mode='static'))
    context = WorkflowContext(settings,store,run.id,MockLLMProvider([]),StaticAnalysisRunner())
    assert 'run_unit_tests' not in context.tools
    with pytest.raises(ValueError,match='not allowed'):
        RegressionVerifier(context).tool('run_unit_tests')


def test_classification_keeps_all_tests_without_automatically_authorizing(service):
    source = 'import unittest\nimport subprocess\nclass Cases(unittest.TestCase):\n def test_business(self):\n  self.assertEqual(1,1)\n def test_process(self):\n  subprocess.Popen(["python"])\n'
    project = service.import_zip('mixed.zip',archive({'app.py':'value=1\n','tests/test_mixed.py':source,'tests/gui_driver.py':'import Tkinter\nimport ctypes\n'}))
    profile = classify_tests(Path(project.path))
    assert profile['unittest_methods'] == 2
    assert profile['authorization_granted'] is False and profile['automatic_exclusion'] is False
    assert {row['category'] for row in profile['methods']} == {'business_candidate_requires_review','integration_requires_isolation'}
    assert any(row['requires_interactive_session'] for row in profile['files'])


@pytest.mark.parametrize('mode,files,accepted', [
    ('static',['app.py','tests/test_contract.py'],True),
    ('static',['tests/test_contract.py'],False),
    ('static',['app.py','missing.py','tests/test_contract.py'],False),
    ('dynamic',['app.py','tests/test_contract.py'],False),
])
def test_plan_scope_never_grants_write_access_to_tests(settings,store,service,mode,files,accepted):
    from app.agents.migration_planner import MigrationPlanner
    from app.workflows.context import WorkflowContext
    from app.testing.runners import StaticAnalysisRunner
    from app.tools.tree_sitter_tools import scan_repository

    project=service.import_zip('scope.zip',archive({'app.py':'value=1\n','tests/test_contract.py':'import unittest\n'}))
    run=service.create(MigrationCreate(project_id=project.id,validation_mode=mode))
    context=WorkflowContext(settings,store,run.id,MockLLMProvider([decision(tasks=[{'id':'compat','description':'Review modules','files':files}])]),StaticAnalysisRunner())
    state=dict(run.state)
    state['analysis_report']=scan_repository(context.root)
    if accepted:
        result=MigrationPlanner(context).run(state)
        assert all(not name.startswith('tests/') for task in result['migration_plan'] for name in task['files'])
        assert any(row.kind=='protected_scope_restricted' for row in store.events(run.id))
        assert not result['human_approval'] and not result.get('fixture_authorization')
    else:
        with pytest.raises(ValueError,match='missing or protected'):
            MigrationPlanner(context).run(state)


@pytest.mark.parametrize('changed',[False,True])
def test_resume_reuses_actual_plan_only_for_unchanged_sources(settings,store,service,changed):
    from app.agents.migration_planner import MigrationPlanner
    from app.workflows.context import WorkflowContext
    from app.testing.runners import StaticAnalysisRunner
    from app.tools.tree_sitter_tools import scan_repository

    project=service.import_zip('resume.zip',archive({'app.py':'value=1\n','tests/test_contract.py':'import unittest\n'}))
    run=service.create(MigrationCreate(project_id=project.id,validation_mode='static'))
    context=WorkflowContext(settings,store,run.id,MockLLMProvider([]),StaticAnalysisRunner())
    state=dict(run.state)
    state['analysis_report']=scan_repository(context.root)
    state['previous_errors']=['Plan targets a missing or protected test file']
    saved=decision(tasks=[{'id':'compat','description':'Review modules','files':['app.py','tests/test_contract.py']}])
    store.remember(run.id,'migration_planner',saved)
    if changed:
        (context.root/'app.py').write_text('value=2\n')
        with pytest.raises(ValueError,match='source changes'):
            MigrationPlanner(context).run(state)
    else:
        result=MigrationPlanner(context).run(state)
        assert len(result['migration_plan'])==2
        assert any(row.get('agent')=='migration_planner' for row in result['agent_decisions'])
        assert not result['human_approval']
        assert any(row.kind=='decision_reused' for row in store.events(run.id))
