from typing import TypedDict


class MigrationState(TypedDict, total=False):
    project_id: str
    migration_id: str
    repository_path: str
    source_language: str
    source_version: str
    target_version: str
    configuration: str
    max_attempts: int
    analysis_report: dict
    dependency_graph: list
    baseline_results: dict
    migration_plan: list[dict]
    current_task: int
    completed_tasks: list[str]
    failed_tasks: list[str]
    test_results: list[dict]
    current_diff: list[dict]
    code_changes: list[dict]
    previous_errors: list[str]
    agent_decisions: list[dict]
    iteration_count: int
    token_usage: int
    token_budget_used: int
    approved_token_budget: int
    token_budget: int
    initial_token_budget: int
    budget_diagnostics: dict
    execution_time: float
    checkpoints: list[dict]
    human_approval: bool
    status: str
    final_report: dict
    initial_checkpoint: str
    task_checkpoint: str
    verification: dict
    needs_replan: bool
    replan_count: int
    transformation_error: str
    error_fingerprints: list[str]
    fixture_authorization: dict | None
    runner_name: str
    runner_info: dict
    objectives: str
    original_integrity: dict
    project_name: str
    file_count: int
    run_directory: str
    blocked_reason: dict
    test_categories: dict
    validation_mode: str
    test_adaptations: dict
    report_history: list[dict | None]
    linked_migration_id: str
    static_checks: list[dict]
    static_feedback: list[str]
    test_profile: dict
    external_validation_observations: list[dict]
    approved_execution_seconds: int
