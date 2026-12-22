"""External reports inform static agents; they never grant runtime trust or PASSED."""
from pathlib import Path

from app.agents.regression_verifier import RegressionVerifier
from app.llm.providers import MockLLMProvider
from app.schemas.domain import MigrationCreate
from app.testing.runners import StaticAnalysisRunner
from app.workflows.context import WorkflowContext
from conftest import archive


def test_external_failure_is_visible_to_static_reviewer_without_execution(service,settings,store,tmp_path):
    marker=tmp_path/'must-not-execute'
    source="from pathlib import Path\nPath(%r).write_text('executed')\n" % str(marker)
    project=service.import_zip('external-unit.zip',archive({'app.py':source}))
    run=service.create(MigrationCreate(project_id=project.id,validation_mode='static'))
    provider=MockLLMProvider([{'summary':'External failure remains unresolved','repair_required':True,'findings':['app.py requires repair']}])
    ctx=WorkflowContext(settings,store,run.id,provider,StaticAnalysisRunner())
    state={**run.state,'migration_plan':[{'id':'repair','description':'Review external evidence','files':['app.py'],'phase':'integration','attempts':1}],
           'current_task':0,'external_validation_observations':[{'origin':'external_operator_authorized_not_autonomous','tests_run':54,'passed':0,'errors':54,'sha256':'unit-only'}]}
    result=RegressionVerifier(ctx).run_static(state)
    assert not marker.exists() and Path(project.path,'app.py').read_text()==source
    assert provider.calls[0]['payload']['external_observation'][0]['errors']==54
    assert result['verification']['verdict']=='FAILED' and result['verification']['tests_run']==0
    assert result['fixture_authorization'] is None and result['baseline_results'] is None if 'baseline_results' in result else result['fixture_authorization'] is None
    assert any(row.kind=='llm_prompt' and row.payload['response_schema']=='StaticReview' for row in store.events(run.id))


def test_real_traceback_module_precedes_unrelated_division_warnings():
    from types import SimpleNamespace
    from app.tools.static_migration import bounded_sources
    agent=SimpleNamespace(tool=lambda _,file:{'money.py':'a=1 / 2\n'*200,'domain.py':'def text(value):\n return value.decode()\n'}[file])
    state={'analysis_report':{'issues':[{'file':'money.py','risk':'high','kind':'division_semantics'}]},
           'static_feedback':['money.py needs review; domain.py needs repair'],
           'external_validation_observations':[{'error_preview':[{'traceback':'File "D:\\project\\domain.py", line 2\nAttributeError'}]}]}
    assert next(iter(bounded_sources(agent,state,['money.py','domain.py'],maximum=1300)))=='domain.py'


def test_multiple_failed_modules_share_context_instead_of_first_consuming_all():
    from types import SimpleNamespace
    from app.tools.static_migration import bounded_sources
    sources={'reporting.py':"def csv():\n    return 'large'\n"+('# padding\n'*550), 'domain.py':"def text(value):\n return value.decode()\n"}
    agent=SimpleNamespace(tool=lambda _,file:sources[file])
    state={'external_validation_observations':[{'error_preview':[{'traceback':'File "D:/domain.py", line 2\nFile "D:/reporting.py", line 2'}]}]}
    result=bounded_sources(agent,state,['domain.py','reporting.py'],maximum=6000)
    assert set(result)=={'domain.py','reporting.py'}


def test_scoped_duration_does_not_change_global_settings(service,settings,store):
    from app.database.models import Migration
    project=service.import_zip('duration-unit.zip',archive({'app.py':'value=1\n'}))
    run=service.create(MigrationCreate(project_id=project.id,validation_mode='static'))
    before=settings.max_run_seconds
    store.save_state(run.id,{**run.state,'approved_execution_seconds':1800})
    ctx=WorkflowContext(settings,store,run.id,MockLLMProvider([]),StaticAnalysisRunner())
    assert ctx.settings.max_run_seconds==1800 and settings.max_run_seconds==before
    assert store.get(Migration,run.id).state['fixture_authorization'] is None


def test_original_contract_preview_reads_original_not_converted_workspace(service,settings,store):
    from app.tools.static_migration import original_contract_preview
    source="def text(value):\n if isinstance(value, basestring):\n  return value\n"
    project=service.import_zip('original-contract.zip',archive({'app.py':source}))
    run=service.create(MigrationCreate(project_id=project.id,validation_mode='static'))
    ctx=WorkflowContext(settings,store,run.id,MockLLMProvider([]),StaticAnalysisRunner())
    (ctx.root/'app.py').write_text('def text(value):\n return None\n')
    state={'external_validation_observations':[{'focus_files':['app.py'],'error_preview':[{'traceback':'File "D:/snapshot/app.py", line 2'}]}]}
    evidence=original_contract_preview(ctx,state)
    assert any('basestring' in row['original_python2_source'] for row in evidence['contracts'])
    assert Path(project.path,'app.py').read_text()==source


def test_resource_stop_completes_pending_pause_instead_of_stranding_requested_status(service,settings,store):
    from app.agents.base_agent import BudgetExceeded
    from app.database.models import Migration
    from app.workers.worker import process_job
    project=service.import_zip('pause-resource.zip',archive({'app.py':'print 1\n'}))
    run=service.create(MigrationCreate(project_id=project.id,validation_mode='static'))
    class StopDuringCall(MockLLMProvider):
        def complete(self,*args,**kwargs):
            store.set_status(run.id,'pause_requested')
            raise BudgetExceeded('Global execution time limit reached',kind='execution_time_limit')
    service.action(run.id,'start')
    process_job(settings,store,store.claim(),StopDuringCall([]))
    final=store.get(Migration,run.id)
    assert final.status=='paused' and final.state['status']=='paused'
    assert final.state['blocked_reason']['kind']=='execution_time_limit'
    assert final.state['fixture_authorization'] is None


def test_external_failure_is_bound_to_exact_source_not_reused_as_current_after_patch(tmp_path):
    import hashlib
    from types import SimpleNamespace
    from app.tools.static_migration import external_observation_context
    path=tmp_path/'app.py'
    path.write_bytes(b'original=1\n')
    observation={'tests_run':54,'passed':0,'errors':54,'error_preview':[{'traceback':'Original failure'}],
                 'source_sha256':{'app.py':hashlib.sha256(path.read_bytes()).hexdigest()}}
    state={'external_validation_observations':[observation]}
    assert external_observation_context(SimpleNamespace(root=tmp_path),state)[0]['error_preview']
    path.write_bytes(b'repaired=1\n')
    value=external_observation_context(SimpleNamespace(root=tmp_path),state)[0]
    assert value['hash_binding']=='different_prior_variant' and value['error_preview']==[]
    assert value['historical_errors']==54 and 'passed' not in value and 'errors' not in value
    assert 'runtime success' in value['notice']
