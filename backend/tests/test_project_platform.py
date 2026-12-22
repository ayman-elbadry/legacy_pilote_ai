"""Product acceptance. Human grants are controlled developer-authored unit setup.

These tests never approve LegacyStock or any downloaded repository. Provider
doubles below test orchestration only and are not real Groq migration evidence.
"""

import ast
import hashlib
import io
import os
import stat
import zipfile
from pathlib import Path

import pytest

from app.core.security import UnsafeInput, safe_path
from app.database.models import Migration
from app.llm.providers import MockLLMProvider
from app.schemas.domain import MigrationCreate
from app.services.project_storage import verify_original, original_archive
from app.testing.developer_review import inspect_content, grant_review, prepare_review, authority
from app.testing.runners import LocalPythonRunner
from app.testing.test_adaptation import prepare_test_copies
from app.testing.trust import TrustError
from app.tools.patch_tools import deterministic_migration
from app.workers.worker import process_job
from app.workflows.context import WorkflowContext
from conftest import archive, ControlledSandbox, decision


def test_archive_inventory_preview_and_exact_original_download(client):
    raw = archive({'shop/main.py': "print 'hello'\n", 'shop/data/demo.json': '{"quantity": 2}',
                   'shop/image.bin': b'\x89PNG\x00\x01'})
    response = client.post('/api/v1/projects/import/zip', files={'file': ('shop.zip', raw)})
    assert response.status_code == 201
    project = response.json()
    base = '/api/v1/projects/' + project['id']
    inventory = client.get(base + '/inventory').json()
    assert inventory['file_count'] == 3 and inventory['python_files'] == 1
    assert inventory['archive_sha256'] == hashlib.sha256(raw).hexdigest()
    assert inventory['trust_status'] == 'awaiting_code_review'
    assert inventory['original_integrity']['status'] == 'verified'
    assert client.get(base + '/download').content == raw
    assert client.get(base + '/source', params={'file': 'main.py'}).json()['source'] == "print 'hello'\n"
    assert client.get(base + '/source', params={'file': 'image.bin'}).json()['binary'] is True
    assert client.get(base + '/source', params={'file': '../source.zip'}).status_code == 400


def test_multiple_migrations_are_independent_bytes(service, settings):
    raw = archive({'main.py': 'value = 1\n', 'data.json': '{"a":1}'})
    project = service.import_zip('shared.zip', raw)
    first, second = [service.create(MigrationCreate(project_id=project.id)) for _ in range(2)]
    paths = [Path(project.path), Path(first.state['repository_path']), Path(second.state['repository_path'])]
    assert len(set(paths)) == 3
    assert all(not os.path.samefile(paths[i] / 'main.py', paths[j] / 'main.py') for i, j in [(0, 1), (0, 2), (1, 2)])
    assert all((path / 'main.py').stat().st_nlink == 1 for path in paths)
    (paths[1] / 'main.py').write_text('value = 2\n')
    assert (paths[0] / 'main.py').read_text() == (paths[2] / 'main.py').read_text() == 'value = 1\n'
    assert verify_original(settings, project)['status'] == 'verified'
    assert original_archive(settings, project) == raw
    assert 'migrations' in paths[1].parts and paths[1].name == 'workspace'


def test_changed_original_stops_creation_and_export(service, settings):
    project = service.import_zip('reference.zip', archive({'app.py': 'value = 1\n'}))
    migration = service.create(MigrationCreate(project_id=project.id))
    path = Path(project.path) / 'app.py'
    path.chmod(path.stat().st_mode | stat.S_IWRITE)
    path.write_text('value = 999\n')
    assert verify_original(settings, project)['changed_files'] == ['app.py']
    with pytest.raises(UnsafeInput, match='integrity'):
        service.create(MigrationCreate(project_id=project.id))
    with pytest.raises(UnsafeInput, match='integrity'):
        service.action(migration.id, 'start')


def test_hardlink_write_path_is_rejected(tmp_path):
    source, root = tmp_path / 'original.py', tmp_path / 'workspace'
    root.mkdir()
    source.write_text('value = 1\n')
    os.link(source, root / 'app.py')
    with pytest.raises(UnsafeInput, match='Hard links'):
        safe_path(root, 'app.py')


def test_context_rejects_original_as_agent_workspace(settings, store, service):
    project = service.import_zip('source.zip', archive({'app.py': 'value = 1\n'}))
    migration = service.create(MigrationCreate(project_id=project.id))
    state = dict(migration.state, repository_path=project.path)
    store.save_state(migration.id, state)
    with pytest.raises(ValueError, match='independent'):
        WorkflowContext(settings, store, migration.id, MockLLMProvider([]), ControlledSandbox([]))


def test_review_preparation_does_not_grant_or_execute(settings, service):
    project = service.import_zip('review.zip', archive({'app.py': 'print 1\n',
        'tests/__init__.py': '', 'tests/test_contract.py': "import unittest\nclass Contract(unittest.TestCase):\n def test_value(self):\n  print 'test'\n  self.assertEqual(2, 2)\n"}))
    result = prepare_review(settings, project, Path(project.path))
    folder = Path(result['directory'])
    assert result['execution_started'] is False and result['mechanical_test_copies'] == 1
    assert (folder / 'REVIEW.md').is_file() and (folder / 'test-copies.json').is_file()
    assert not (authority(settings) / (project.id + '.json')).exists()
    assert (folder / 'tests-python3/tests/test_contract.py').is_file()
    assert "print 'test'" in (Path(project.path) / 'tests/test_contract.py').read_text()


@pytest.mark.parametrize('statement', ['import subprocess', 'import ctypes', 'import socket', "eval('1+1')"])
def test_flagged_projects_remain_ungrantable(settings, service, statement):
    project = service.import_zip('flagged.zip', archive({'app.py': statement + '\n'}))
    candidate = inspect_content(project.path)
    assert any(row['requires_isolation'] for row in candidate['findings'])
    with pytest.raises(TrustError, match='isolated|isolation'):
        grant_review(settings, project, Path(project.path), candidate, 'controlled unit reviewer')


def test_fabricated_mechanical_test_copies_cannot_be_approved(settings, service):
    project = service.import_zip('tests.zip', archive({'app.py': 'value=1\n', 'test_app.py': 'print 1\n'}))
    root = Path(project.path)
    copies = prepare_test_copies(root)
    copies['files']['test_app.py']['source'] = 'assert True\n'
    with pytest.raises(TrustError, match='Mechanical test copies changed'):
        grant_review(settings, project, root, inspect_content(root), 'controlled reviewer', test_copies=copies)
    assert not (authority(settings) / (project.id + '.json')).exists()


def test_real_reviewed_mechanical_tests_and_full_export(settings, store, service):
    settings.test_runner = 'local'
    if not LocalPythonRunner(settings).available():
        pytest.skip('Real Python 2.7 and Python 3 required')
    sources = {'pkg/__init__.py': '', 'pkg/worker.py': 'def total(n):\n return sum(xrange(n))\n',
        'tests/__init__.py': '', 'tests/test_contract.py': "import unittest\nfrom pkg.worker import total\nclass Contract(unittest.TestCase):\n def test_total(self):\n  print 'contract'\n  self.assertEqual(total(4), 6)\n  self.assertEqual(list(xrange(2)), [0,1])\n"}
    project = service.import_zip('controlled-review.zip', archive(sources))
    original = Path(project.path)
    grant_review(settings, project, original, inspect_content(original), 'controlled literal fixture reviewer')
    migration = service.create(MigrationCreate(project_id=project.id, configuration='E'))
    service.action(migration.id, 'start')
    process_job(settings, store, store.claim(), MockLLMProvider([]))
    assert store.get(Migration, migration.id).state['baseline_results']['tests_run'] == 1
    service.action(migration.id, 'approve', {'approved': True, 'acknowledge_risks': True})
    process_job(settings, store, store.claim(), MockLLMProvider([]))
    stopped = store.get(Migration, migration.id)
    assert stopped.status == 'awaiting_code_review'
    workspace = Path(stopped.state['repository_path'])
    copies = prepare_test_copies(workspace)
    grant_review(settings, project, workspace, inspect_content(workspace), 'controlled exact variant reviewer', test_copies=copies)
    service.action(migration.id, 'resume')
    process_job(settings, store, store.claim(), MockLLMProvider([]))
    final = store.get(Migration, migration.id)
    assert final.status == 'completed', final.state.get('previous_errors')
    result = final.state['final_report']['global_tests']
    assert result['tests_run'] == 1 and result['evidence']['test_adaptations']['status'] == 'human_reviewed_exact_copy'
    assert (workspace / 'tests/test_contract.py').read_text() == sources['tests/test_contract.py']
    assert (original / 'pkg/worker.py').read_text() == sources['pkg/worker.py']
    selected = LocalPythonRunner(settings, final.state['fixture_authorization']).run(workspace, '3', test_files=['tests/test_contract.py'])
    assert selected.verdict == 'PASSED' and selected.tests_run == 1
    assert selected.evidence['test_scope']['kind'] == 'targeted'
    with zipfile.ZipFile(io.BytesIO(service.export(migration.id))) as exported:
        assert 'project/MIGRATION_RUN.md' in exported.namelist()
        assert exported.read('project/tests/test_contract.py').decode() == copies['files']['tests/test_contract.py']['source']
        for name in exported.namelist():
            if name.endswith('.py'):
                ast.parse(exported.read(name))


def test_syntax_groups_do_not_execute_incomplete_suite(settings, store, service):
    project = service.import_zip('coupled.zip', archive({'a.py': 'print 1\n', 'b.py': 'print 2\n'}))
    migration = service.create(MigrationCreate(project_id=project.id))
    tasks = [{'id': 'first', 'description': 'syntax a', 'files': ['a.py'], 'phase': 'syntax', 'validation_scope': 'syntax'},
             {'id': 'second', 'description': 'syntax b', 'files': ['b.py'], 'dependencies': ['first'], 'phase': 'syntax', 'validation_scope': 'syntax'}]
    provider = MockLLMProvider([decision(), decision(tasks=tasks)])
    runner = ControlledSandbox(['PASSED', 'PASSED', 'PASSED'])
    service.action(migration.id, 'start')
    process_job(settings, store, store.claim(), provider, runner)
    planned = store.get(Migration, migration.id)
    assert planned.state['migration_plan'][-1]['phase'] == 'integration'
    service.action(migration.id, 'approve', {'approved': True, 'acknowledge_risks': True})
    process_job(settings, store, store.claim(), provider, runner)
    final = store.get(Migration, migration.id)
    assert final.status == 'completed'
    assert len(runner.calls) == 3  # Baseline, actual integration gate, mandatory final gate.
    assert [task['status'] for task in final.state['migration_plan'][:2]] == ['converted', 'converted']
    assert len([event for event in store.events(migration.id) if event.kind == 'syntax_validation']) == 2


def test_tkinter_fixers_and_package_import_context(tmp_path):
    source = 'import Tkinter\nimport tkMessageBox\nimport ttk\nimport tkFileDialog\nimport tkSimpleDialog\n'
    changed = deterministic_migration(source)
    ast.parse(changed)
    assert 'tkinter.messagebox' in changed and 'tkinter.filedialog' in changed
    package = tmp_path / 'package'
    package.mkdir()
    (package / 'domain.py').write_text('value = 1\n')
    (package / '__init__.py').write_text('')
    assert 'from .domain import value' in deterministic_migration('from domain import value\n', str(package / '__init__.py'))


def test_progress_counts_actual_provider_events_and_redacts_secrets(service, store):
    project = service.import_zip('progress.zip', archive({'app.py': 'value=1\n'}))
    migration = service.create(MigrationCreate(project_id=project.id))
    store.event(migration.id, 'provider', 'request', {'status': 429, 'api_key': 'never-return-this'})
    store.event(migration.id, 'legacy_analyst', 'started', {'message': 'gsk_' + 'z' * 35, 'private_reasoning': 'hidden'})
    progress = service.progress(migration.id)
    assert progress['llm_calls'] == 1 and progress['progress'] == 0
    events = store.events(migration.id)
    assert events[0].payload['api_key'] == '[REDACTED]'
    assert events[1].payload['message'] == '[REDACTED]' and 'private_reasoning' not in events[1].payload


def test_partial_exports_are_unambiguously_labelled(service, store):
    project = service.import_zip('Shop-Python2.zip', archive({'main.py': 'print 1\n', 'data.json': '{}'}))
    migration = service.create(MigrationCreate(project_id=project.id))
    service.action(migration.id, 'cancel')
    assert service.export_filename(migration.id) == 'Shop-Python3-PARTIAL-UNVALIDATED.zip'
    with zipfile.ZipFile(io.BytesIO(service.export(migration.id))) as exported:
        assert 'NOT VALIDATED' in exported.read('VALIDATION_STATUS.txt').decode()
        assert exported.read('project/data.json') == b'{}'
        assert 'traces.json' in exported.namelist()


def test_unknown_project_review_api_never_grants(client):
    project = client.post('/api/v1/projects/import/zip', files={'file': ('safe.zip', archive({'app.py': 'value=1\n'}))}).json()
    migration = client.post('/api/v1/migrations', json={'project_id': project['id']}).json()
    prefix = '/api/v1/migrations/' + migration['id']
    result = client.post(prefix + '/review/prepare')
    assert result.status_code == 200 and result.json()['execution_started'] is False
    assert client.get(prefix).json()['state']['fixture_authorization'] is None
    assert client.post(prefix + '/review/approve', json={'approved': True}).status_code == 404
    assert client.get(prefix + '/files').json()['original'] == ['app.py']
    assert client.get(prefix + '/file', params={'file': 'app.py'}).json()['original'] == 'value=1\n'


def test_explicit_retry_preserves_baseline_plan_and_previous_failures(settings, store, service):
    project = service.import_zip('retry.zip', archive({'app.py': 'def half(n):\n return n / 2\n'}))
    migration = service.create(MigrationCreate(project_id=project.id, max_attempts=1))
    provider = MockLLMProvider([decision(), decision(tasks=[{'id': 'repair', 'description': 'preserve integer division', 'files': ['app.py']}]), decision()])
    service.action(migration.id, 'start')
    process_job(settings, store, store.claim(), provider, ControlledSandbox(['PASSED']))
    service.action(migration.id, 'approve', {'approved': True, 'acknowledge_risks': True})
    process_job(settings, store, store.claim(), provider, ControlledSandbox(['FAILED']))
    assert store.get(Migration, migration.id).status == 'human_review_required'
    service.action(migration.id, 'retry')
    repair = MockLLMProvider([{'summary': 'controlled unit repair', 'edits': [{'file': 'app.py', 'old': 'n / 2', 'new': 'n // 2'}]}])
    runner = ControlledSandbox(['PASSED', 'PASSED'])
    process_job(settings, store, store.claim(), repair, runner)
    final = store.get(Migration, migration.id)
    assert final.status == 'completed' and final.state['iteration_count'] == 2
    assert final.state['baseline_results']['verdict'] == 'PASSED'
    assert final.state['report_history'][0]['partial'] is True
    assert len(repair.calls) == 1 and all(version == '3' for root, version in runner.calls)
    assert final.state['test_results'][0]['verdict'] == 'FAILED'


def test_resume_refuses_missing_git_checkpoint_before_provider_or_tests(settings, store, service):
    project = service.import_zip('checkpoint.zip', archive({'app.py': 'value=1\n'}))
    migration = service.create(MigrationCreate(project_id=project.id))
    state = dict(migration.state, status='blocked', task_checkpoint='a' * 40)
    store.save_state(migration.id, state, 'blocked')
    service.action(migration.id, 'resume')
    provider, runner = MockLLMProvider([]), ControlledSandbox([])
    process_job(settings, store, store.claim(), provider, runner)
    saved = store.get(Migration, migration.id)
    assert saved.status == 'error' and not provider.calls and not runner.calls


def test_stale_claim_before_first_graph_checkpoint_can_resume(settings, store, service):
    from datetime import timedelta
    from app.database.models import Job, now
    from app.workers.worker import recover_stale

    project = service.import_zip('interruption.zip', archive({'app.py': 'value=1\n'}))
    migration = service.create(MigrationCreate(project_id=project.id))
    service.action(migration.id, 'start')
    job = store.claim()
    with store.sessions.begin() as session:
        session.get(Job, job.id).heartbeat_at = now() - timedelta(minutes=2)
    recover_stale(store)
    stopped = store.get(Migration, migration.id)
    assert stopped.status == 'blocked' and store.get(Job, job.id).status == 'interrupted'
    assert stopped.state['blocked_reason']['kind'] == 'worker_interruption'
    service.action(migration.id, 'resume')
    provider = MockLLMProvider([decision(), decision(tasks=[{'id':'review','description':'review source','files':['app.py']}])])
    process_job(settings, store, store.claim(), provider, ControlledSandbox(['PASSED']))
    assert store.get(Migration, migration.id).status == 'awaiting_approval'


def test_single_llm_reference_keeps_all_small_files_within_context_budget(settings, store, service):
    files = {'module%d.py' % n: 'print %d\n' % n for n in range(5)}
    project = service.import_zip('small-reference.zip', archive(files))
    migration = service.create(MigrationCreate(project_id=project.id, configuration='A'))
    proposal = {'summary': 'controlled one-call reference', 'edits': [
        {'file': name, 'old': source, 'new': source.replace('print ', 'print(').strip()+')\n'} for name, source in files.items()]}
    provider, runner = MockLLMProvider([proposal]), ControlledSandbox(['PASSED', 'PASSED', 'PASSED'])
    service.action(migration.id, 'start')
    process_job(settings, store, store.claim(), provider, runner)
    service.action(migration.id, 'approve', {'approved': True, 'acknowledge_risks': True})
    process_job(settings, store, store.claim(), provider, runner)
    assert store.get(Migration, migration.id).status == 'completed'
    assert len(provider.calls) == 1 and set(provider.calls[0]['payload']['sources']) == set(files)
