from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field, field_validator


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class FeatureItem(BaseModel):
    id: str = Field(min_length=1)
    category: str = Field(default="functional")
    description: str = Field(min_length=1)
    steps: list[str] = Field(default_factory=list)
    passes: bool = False
    priority: int = 0
    tags: list[str] = Field(default_factory=list)

    @field_validator("steps", mode="before")
    @classmethod
    def _normalize_steps(cls, value: Any) -> list[str]:
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError("steps must be a list")
        return [str(v) for v in value]


class ProgressEntry(BaseModel):
    session_id: str = Field(min_length=1)
    timestamp: str = Field(default_factory=utc_now_iso)
    selected_feature_id: str = Field(min_length=1)
    actions: list[str] = Field(default_factory=list)
    result: str = Field(default="pending")
    blockers: list[str] = Field(default_factory=list)


class ProviderRequest(BaseModel):
    system_prompt: str = Field(min_length=1)
    user_prompt: str = Field(min_length=1)
    context_bundle: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)


class ProviderResponse(BaseModel):
    selected_feature_id: str = Field(min_length=1)
    planned_actions: list[str] = Field(default_factory=list)
    patch_text: str = ""
    test_commands: list[str] = Field(default_factory=list)
    summary: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)


class CommandResult(BaseModel):
    command: str
    returncode: int
    stdout: str = ""
    stderr: str = ""
    attempt: int = 1


class QualityGateResult(BaseModel):
    passed: bool
    commands: list[CommandResult] = Field(default_factory=list)
    retries: int = 0
    note: str = ""


class ProjectRecord(BaseModel):
    project_id: str
    name: str
    root_path: str
    task_template: str = "coding"
    provider: str = "mock"
    config: dict[str, Any] = Field(default_factory=dict)
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    webhook_url: str | None = None


class SessionRecord(BaseModel):
    session_id: str
    project_id: str
    provider: str
    task_template: str
    status: str
    started_at: str = Field(default_factory=utc_now_iso)
    ended_at: str | None = None
    commit_hash: str | None = None
    patch_path: str | None = None
    report_json_path: str | None = None
    report_md_path: str | None = None
    error: str | None = None


class RunReport(BaseModel):
    project_id: str
    session_id: str
    provider: str
    task_template: str
    status: str
    started_at: str
    ended_at: str
    processed_feature: str | None = None
    next_feature: str | None = None
    tests: dict[str, Any] = Field(default_factory=dict)
    git: dict[str, Any] = Field(default_factory=dict)
    failures: list[str] = Field(default_factory=list)
    artifacts: dict[str, str] = Field(default_factory=dict)
    summary: str = ""


class CreateProjectRequest(BaseModel):
    project_root: str
    task_template: str = "coding"
    provider: str = "mock"
    name: str = "LongRun Project"
    webhook_url: str | None = None
    config: dict[str, Any] = Field(default_factory=dict)


class RunSessionRequest(BaseModel):
    session_budget: int = 1
    auto_commit: bool = True
    dry_run: bool = False


class UpdateWebhookRequest(BaseModel):
    webhook_url: str

