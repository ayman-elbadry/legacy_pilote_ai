import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.database.session import database, initialize
from app.repositories.store import Store
from app.schemas.domain import MigrationCreate, TestResult, Verdict
from app.services.migration_service import MigrationService


def archive(files):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as bundle:
        for name, value in files.items():
            bundle.writestr(name, value)
    return output.getvalue()


@pytest.fixture
def settings(tmp_path):
    return Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        database_url="sqlite:///" + (tmp_path / "test.db").as_posix(),
        llm_model="test-only-model",
        llm_rate_limit_retries=0,
        max_tokens_per_run=100000,
    ).prepare()


@pytest.fixture
def store(settings):
    engine, sessions = database(settings)
    initialize(engine)
    yield Store(sessions)
    engine.dispose()


@pytest.fixture
def service(settings, store):
    return MigrationService(settings, store)


@pytest.fixture
def make_migration(service):
    def create(source="print xrange(3)\n", configuration="C", attempts=3):
        project = service.import_zip(
            "example.zip", archive({"app.py": source, "test_app.py": "# protected tests\n"})
        )
        return service.create(
            MigrationCreate(project_id=project.id, configuration=configuration, max_attempts=attempts)
        )

    return create


@pytest.fixture
def client(settings):
    from app.main import create_app

    with TestClient(create_app(settings)) as instance:
        yield instance


class ControlledSandbox:
    """Unit-test double; never reported as real sandbox/regression evidence."""

    def __init__(self, verdicts):
        self.verdicts = list(verdicts)
        self.calls = []

    def run(self, root, version="3"):
        self.calls.append((root, version))
        verdict = self.verdicts.pop(0) if self.verdicts else Verdict.PASSED
        return TestResult(
            verdict=verdict,
            reason="CONTROLLED UNIT TEST DOUBLE",
            tests_run=1,
            test_ids=["test_app.contract"],
            failures=int(verdict == Verdict.FAILED),
            stdout="controlled regression" if verdict == Verdict.FAILED else "controlled success",
        )


def decision(**kwargs):
    return {"summary": "Controlled unit-test decision", **kwargs}


def plan(**kwargs):
    return decision(
        tasks=[{"id": "migrate-app", "description": "Modernize app", "files": ["app.py"], **kwargs}]
    )
