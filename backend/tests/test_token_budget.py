"""Local accounting tests; mock-provider runs are never production migration evidence."""
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy import select

from app.database.models import Job, Migration
from app.llm.budget import BudgetExceeded, check_request
from app.llm.providers import ChatProvider, MockLLMProvider, ProviderError
from app.schemas.domain import AgentDecision, BudgetUpdate, MigrationCreate
from app.tools.git_tools import rollback
from app.workers.worker import process_job
from conftest import archive, decision


@pytest.mark.parametrize('limit',[30000,100000,200000,500000])
def test_presets_are_accepted(limit):
    assert MigrationCreate(project_id='unit',token_budget=limit).token_budget==limit


@pytest.mark.parametrize('limit',[999,1000001,True,100000.5,'100000'])
def test_invalid_budget_is_rejected(limit):
    with pytest.raises(ValidationError):
        BudgetUpdate(token_budget=limit,confirm_custom_budget=True)


def test_custom_budget_requires_confirmation():
    with pytest.raises(ValidationError):
        BudgetUpdate(token_budget=75000)
    assert BudgetUpdate(token_budget=75000,confirm_custom_budget=True).token_budget==75000


def test_budget_update_is_scoped_monotonic_and_resume_preflight_is_persistent(client):
    project=client.post('/api/v1/projects/import/zip',files={'file':('unit.zip',archive({'app.py':'print 1\n'}),'application/zip')}).json()
    runs=[client.post('/api/v1/migrations',json={'project_id':project['id'],'token_budget':30000,'validation_mode':'static'}).json() for _ in range(2)]
    mid=runs[0]['id']
    store=client.app.state.store
    state={**runs[0]['state'],'token_usage':21519,'token_budget_used':22000,'budget_diagnostics':{'required_for_next_call':10000},'blocked_reason':{'kind':'local_budget'},'human_approval':True}
    store.save_state(mid,state,'blocked')
    for _ in range(3):
        assert client.post(f'/api/v1/migrations/{mid}/resume').status_code==409
    with store.sessions() as session:
        assert list(session.scalars(select(Job).where(Job.migration_id==mid)))==[]
    updated=client.post(f'/api/v1/migrations/{mid}/budget',json={'token_budget':100000})
    assert updated.status_code==200,updated.text
    s=updated.json()['state']
    assert s['token_usage']==21519 and s['token_budget_used']==22000
    assert s['human_approval'] is True and s['fixture_authorization'] is None
    assert s['checkpoints']==state['checkpoints'] and s['code_changes']==state['code_changes']
    assert client.get(f'/api/v1/migrations/{mid}/budget').json()['remaining']==78000
    assert client.get(f'/api/v1/migrations/{mid}/budget').json()['initial']==30000
    assert client.get(f"/api/v1/migrations/{runs[1]['id']}/budget").json()['limit']==30000
    assert client.post(f'/api/v1/migrations/{mid}/budget',json={'token_budget':30000}).status_code==409
    assert client.post(f'/api/v1/migrations/{mid}/resume').status_code==202
    assert client.post(f'/api/v1/migrations/{mid}/budget',json={'token_budget':200000}).status_code==409


@pytest.mark.parametrize('foreign_edit',[False,True])
def test_budget_block_preserves_and_restores_recorded_agent_changes(settings,store,service,foreign_edit):
    project=service.import_zip('unit.zip',archive({'app.py':'print 1\n','tests/test_contract.py':'# preserved\n'}))
    run=service.create(MigrationCreate(project_id=project.id,validation_mode='static',token_budget=30000))
    provider=MockLLMProvider([decision(),decision(tasks=[{'id':'semantic','description':'compatibility','files':['app.py']}]),BudgetExceeded('Token budget insufficient for next structured call')])
    service.action(run.id,'start')
    process_job(settings,store,store.claim(),provider)
    service.action(run.id,'approve',{'approved':True,'acknowledge_risks':True})
    process_job(settings,store,store.claim(),provider)
    blocked=store.get(Migration,run.id)
    root=Path(blocked.state['repository_path'])
    assert blocked.status=='blocked' and (root/'app.py').read_text()=='print(1)\n'
    old_tokens=blocked.state['token_usage']
    # Reproduce the old handler's rollback, then restore exact saved agent output on resume.
    rollback(root,blocked.state['task_checkpoint'])
    if foreign_edit:
        (root/'app.py').write_text("print('user change')\n")
    store.increase_budget(run.id,100000,settings.max_tokens_per_run)
    service.action(run.id,'resume')
    process_job(settings,store,store.claim(),MockLLMProvider([
        {'summary':'Syntax checked','repair_required':False},
        {'summary':'No additional correction','edits':[]},
        {'summary':'Static review only','repair_required':False},
    ]))
    final=store.get(Migration,run.id)
    if foreign_edit:
        assert final.status=='blocked' and final.state['blocked_reason']['kind']=='workspace_conflict'
        assert (root/'app.py').read_text()=="print('user change')\n"
        return
    assert final.status=='candidate_ready',final.state.get('previous_errors')
    assert final.state['token_usage']>old_tokens and final.state['initial_token_budget']==30000
    assert final.state['approved_token_budget']==100000 and final.state['token_budget']==100000
    assert final.state['final_report']['verdict']=='INCONCLUSIVE' and final.state['test_results']==[]
    assert (root/'app.py').read_text()=='print(1)\n'
    assert any(e.kind=='saved_patch_restored' for e in store.events(run.id))


def test_retry_is_budget_checked_before_second_provider_request(settings,store,service,monkeypatch):
    from app.agents.base_agent import BaseAgent
    from app.testing.runners import StaticAnalysisRunner
    from app.workflows.context import WorkflowContext
    settings.groq_api_key='fake-test-key'
    project=service.import_zip('unit.zip',archive({'app.py':'value=1\n'}))
    run=service.create(MigrationCreate(project_id=project.id,validation_mode='static',token_budget=30000))
    calls=[]
    original=httpx.Client
    def handler(request):
        calls.append(request)
        return httpx.Response(200,json={'choices':[{'message':{'content':'not json'}}],'usage':{'total_tokens':29000}})
    monkeypatch.setattr('app.llm.providers.httpx.Client',lambda **kw:original(transport=httpx.MockTransport(handler)))
    ctx=WorkflowContext(settings,store,run.id,ChatProvider(settings),StaticAnalysisRunner())
    state=dict(run.state)
    with pytest.raises(BudgetExceeded):
        BaseAgent(ctx).ask(state,{'purpose':'unit'})
    assert len(calls)==1 and state['token_usage']==29000 and state['token_budget_used']==29000
    assert state['budget_diagnostics']['minimum_total_budget']>30000


@pytest.mark.parametrize('category',['RPM','TPM','TPD'])
def test_provider_quota_categories_remain_distinct(settings,monkeypatch,category):
    settings.groq_api_key='fake-test-key'
    settings.llm_rate_limit_retries=0
    original=httpx.Client
    monkeypatch.setattr('app.llm.providers.httpx.Client',lambda **kw:original(transport=httpx.MockTransport(lambda r:httpx.Response(429,headers={'retry-after':'60'},json={'error':{'code':'rate_limit_exceeded','message':category+' limit'}}))))
    with pytest.raises(ProviderError) as exc:
        ChatProvider(settings).complete('role',{},AgentDecision,256)
    assert exc.value.kind=='quota' and exc.value.quota_category==category


def test_context_is_not_a_local_budget_error():
    with pytest.raises(BudgetExceeded) as exc:
        check_request({},100000,[{'content':'x'*1000}],256,'unit',context_window=512)
    assert exc.value.kind=='context'


def test_unknown_transport_usage_is_reserved_without_fabricating_reported_tokens(settings,store,service,monkeypatch):
    from app.agents.base_agent import BaseAgent
    from app.testing.runners import StaticAnalysisRunner
    from app.workflows.context import WorkflowContext
    settings.groq_api_key='fake-test-key'
    settings.llm_transport_retries=1
    project=service.import_zip('unit.zip',archive({'app.py':'value=1\n'}))
    run=service.create(MigrationCreate(project_id=project.id,token_budget=30000,validation_mode='static'))
    original=httpx.Client
    monkeypatch.setattr('app.llm.providers.httpx.Client',lambda **kw:original(transport=httpx.MockTransport(lambda r:(_ for _ in ()).throw(httpx.ConnectError('unit-only',request=r)))))
    monkeypatch.setattr('app.llm.reliable_chat.time.sleep',lambda _:None)
    ctx=WorkflowContext(settings,store,run.id,ChatProvider(settings),StaticAnalysisRunner())
    state=dict(run.state)
    with pytest.raises(ProviderError):
        BaseAgent(ctx).ask(state,{'purpose':'unit'})
    assert state['token_usage']==0
    assert state['token_budget_used']>0


@pytest.mark.parametrize('tampering',['hash','workspace','protected_test'])
def test_recovery_checks_every_file_before_any_write(tmp_path,tampering):
    import hashlib
    from types import SimpleNamespace
    from app.workflows.recovery import restore_recorded_patch
    (tmp_path/'first.py').write_text('print 1\n')
    name='test_second.py' if tampering=='protected_test' else 'second.py'
    (tmp_path/name).write_text('changed by user\n' if tampering=='workspace' else 'print 2\n')
    changes=[]
    for file,old,new in [('first.py','print 1\n','print(1)\n'),(name,'print 2\n','print(2)\n')]:
        changes.append({'file':file,'old':old,'new':new,'sha256':hashlib.sha256(new.encode()).hexdigest(),'task':'unit','attempt':1})
    if tampering=='hash':
        changes[-1]['sha256']='0'*64
    state={'human_approval':True,'current_task':0,'migration_plan':[{'id':'unit','attempts':1,'files':['first.py',name]}],'code_changes':changes}
    with pytest.raises(ValueError):
        restore_recorded_patch(SimpleNamespace(root=tmp_path,event=lambda *args:None),state)
    assert (tmp_path/'first.py').read_text()=='print 1\n'


def test_provider_context_error_never_retries_as_format(settings,monkeypatch):
    settings.groq_api_key='fake-test-key'
    original=httpx.Client
    calls=[]
    def handler(request):
        calls.append(request)
        return httpx.Response(400,json={'error':{'code':'context_length_exceeded','message':'private detail'}})
    monkeypatch.setattr('app.llm.providers.httpx.Client',lambda **kw:original(transport=httpx.MockTransport(handler)))
    with pytest.raises(ProviderError) as error:
        ChatProvider(settings).complete('role',{},AgentDecision,256)
    assert error.value.kind=='context' and len(calls)==1
    assert 'private detail' not in str(error.value)
