from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field, ConfigDict, model_validator


class Verdict(StrEnum):
    PASSED = "PASSED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"
    INCONCLUSIVE = "INCONCLUSIVE"
    HUMAN_REVIEW_REQUIRED = "HUMAN_REVIEW_REQUIRED"


class Issue(BaseModel):
    file: str
    line: int = Field(ge=1)
    kind: str
    evidence: str
    risk: Literal["low", "medium", "high"]
    message: str


class MigrationTask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=100)
    description: str
    files: list[str] = Field(min_length=1, max_length=100)
    priority: int = Field(default=1, ge=1, le=5)
    dependencies: list[str] = []
    risk: Literal["low", "medium", "high"] = "medium"
    transformation: str = "python2_to_3"
    acceptance: list[str] = ["Python 3 syntax", "No changed test assertions", "Baseline comparison"]
    tests: list[str] = ["unittest discovery"]
    phase: Literal["syntax", "imports", "semantics", "integration"] = "semantics"
    validation_scope: Literal["syntax", "targeted", "global"] = "global"
    human_review: bool = False
    status: str = "pending"
    attempts: int = 0


class ToolRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool: str
    arguments: dict[str, Any] = {}


class ObservationDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: str = Field(max_length=2000)
    tools: list[ToolRequest] = Field(default_factory=list, max_length=6)
    recommendations: list[str] = []
    replan: bool = False


class AgentDecision(ObservationDecision):
    tasks: list[MigrationTask] = Field(default_factory=list, max_length=100)


class SourceEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    file: str
    old: str = Field(min_length=1)
    new: str


class PatchProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: str = Field(max_length=2000)
    edits: list[SourceEdit] = Field(max_length=100)


class StaticReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: str = Field(max_length=2000)
    repair_required: bool = False
    findings: list[str] = Field(default_factory=list, max_length=12)
    uncertainties: list[str] = Field(default_factory=list, max_length=12)


class TestResult(BaseModel):
    verdict: Verdict
    reason: str
    exit_code: int | None = None
    stdout: str = ""
    stderr: str = ""
    tests_run: int = 0
    failures: int = 0
    errors: int = 0
    skipped: int = 0
    duration: float = 0
    coverage: float | None = None
    test_ids: list[str] = []
    failed_test_ids: list[str] = []
    error_test_ids: list[str] = []
    runner: str = "unspecified"
    python_version: str | None = None
    trust_status: str = "not_assessed"
    security_limitations: list[str] = []
    evidence: dict[str, Any] = {}


class TokenBudgetChoice(BaseModel):
    token_budget: int | None = Field(default=None, ge=1000, le=1000000, strict=True)
    confirm_custom_budget: bool = False

    @model_validator(mode="after")
    def custom_requires_confirmation(self):
        from app.llm.budget import PRESETS
        if self.token_budget is not None and self.token_budget not in PRESETS and not self.confirm_custom_budget:
            raise ValueError("Confirm custom token budget explicitly (1000 to 1000000)")
        return self


class BudgetUpdate(TokenBudgetChoice):
    token_budget: int = Field(ge=1000, le=1000000, strict=True)


class MigrationCreate(TokenBudgetChoice):
    project_id: str
    project_name: str | None = Field(default=None, min_length=1, max_length=200)
    target_version: Literal["3"] = "3"
    source_version: Literal["2.7", "3"] = "2.7"
    max_attempts: int = Field(default=3, ge=1, le=5)
    configuration: Literal["A", "B", "C", "D", "E"] = "C"
    validation_mode: Literal["dynamic", "static"] = "dynamic"
    objectives: str = Field(default="Preserve behavior, migrate Python 2 to Python 3", max_length=2000)


class FixtureImport(BaseModel):
    fixture_id: Literal["calculator", "products", "files", "imports", "semantics"]


class Approval(BaseModel):
    approved: bool
    excluded_tasks: list[str] = []
    acknowledge_risks: bool = False
    token_budget: int | None = Field(default=None, ge=1000, le=1000000)


class GithubImport(BaseModel):
    url: str
    ref: str = Field(default="", max_length=120)


class ExperimentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    project_ids: list[str] = Field(min_length=1, max_length=10)
    repetitions: int = Field(default=1, ge=1, le=5)
