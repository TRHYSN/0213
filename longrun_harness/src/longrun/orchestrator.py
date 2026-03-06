from __future__ import annotations

import traceback
import uuid
from pathlib import Path
from typing import Any

import requests

from longrun.config import default_project_config, merge_config
from longrun.git_ops import (
    apply_patch_file,
    auto_commit,
    current_head,
    has_changes,
    is_git_repo,
    recent_log,
    rollback_to_head,
    write_git_patch,
)
from longrun.models import (
    ProgressEntry,
    ProjectRecord,
    RunReport,
    SessionRecord,
    utc_now_iso,
)
from longrun.providers.base import create_provider
from longrun.quality_gate import QualityGateRunner
from longrun.reports.session_report import build_session_markdown
from longrun.storage.file_store import FileStore
from longrun.storage.sqlite_store import SQLiteStore
from longrun.tasks.base import TaskPlugin
from longrun.tasks.coding_task import CodingTask


class LongRunOrchestrator:
    def __init__(self, *, db_path: Path, longrun_dir_name: str = ".longrun") -> None:
        self.sqlite = SQLiteStore(db_path=db_path)
        self.file_store = FileStore(longrun_dir_name=longrun_dir_name)
        self.quality_gate = QualityGateRunner()
        self.task_plugins: dict[str, TaskPlugin] = {"coding": CodingTask()}

    def _task(self, task_template: str) -> TaskPlugin:
        if task_template not in self.task_plugins:
            raise ValueError(f"Unsupported task template: {task_template}")
        return self.task_plugins[task_template]

    def create_project(
        self,
        *,
        project_root: str,
        task_template: str = "coding",
        provider: str = "mock",
        name: str = "LongRun Project",
        webhook_url: str | None = None,
        config: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        root = Path(project_root).resolve()
        if not root.exists() or not root.is_dir():
            raise FileNotFoundError(f"Invalid project root: {root}")

        task = self._task(task_template)
        bootstrap_artifacts = task.bootstrap(project_root=root, file_store=self.file_store)

        project_id = f"proj_{uuid.uuid4().hex[:12]}"
        merged_config = merge_config(default_project_config(), config or {})
        now = utc_now_iso()
        record = ProjectRecord(
            project_id=project_id,
            name=name,
            root_path=str(root),
            task_template=task_template,
            provider=provider,
            config=merged_config,
            webhook_url=webhook_url,
            created_at=now,
            updated_at=now,
        )
        self.sqlite.upsert_project(record)
        return {
            "project": record.model_dump(),
            "bootstrap_artifacts": bootstrap_artifacts,
        }

    def get_project(self, project_id: str) -> ProjectRecord:
        project = self.sqlite.get_project(project_id)
        if not project:
            raise KeyError(f"Project not found: {project_id}")
        return project

    def get_status(self, project_id: str) -> dict[str, Any]:
        project = self.get_project(project_id)
        task = self._task(project.task_template)
        root = Path(project.root_path)
        features = self.file_store.load_features(root)
        next_feature = task.select_next_feature(features)
        latest_session = self.sqlite.latest_session(project_id)
        return {
            "project": project.model_dump(),
            "features_total": len(features),
            "features_passed": len([f for f in features if f.passes]),
            "next_feature": next_feature.model_dump() if next_feature else None,
            "latest_session": latest_session.model_dump() if latest_session else None,
        }

    def _build_context_bundle(self, project: ProjectRecord, selected_feature_id: str, selected_feature_description: str) -> dict[str, Any]:
        root = Path(project.root_path)
        latest_report = self.file_store.latest_report_json(root) or {}
        context = {
            "selected_feature_id": selected_feature_id,
            "selected_feature_description": selected_feature_description,
            "git_log": recent_log(root, limit=20),
            "progress_tail": self.file_store.read_progress_tail(root),
            "latest_report": latest_report,
            "project_config": project.config,
        }
        return context

    def run_session(
        self,
        *,
        project_id: str,
        session_budget: int = 1,
        auto_commit_enabled: bool = True,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        count = max(1, session_budget)
        reports: list[dict[str, Any]] = []
        for _ in range(count):
            report = self._run_single_session(
                project_id=project_id,
                auto_commit_enabled=auto_commit_enabled,
                dry_run=dry_run,
            )
            reports.append(report.model_dump())
            if report.status in {"no_pending_features", "failed"}:
                break
        return {"project_id": project_id, "reports": reports}

    def _run_single_session(self, *, project_id: str, auto_commit_enabled: bool, dry_run: bool) -> RunReport:
        project = self.get_project(project_id)
        task = self._task(project.task_template)
        root = Path(project.root_path)
        session_id = f"sess_{uuid.uuid4().hex[:12]}"
        owner = session_id
        started_at = utc_now_iso()

        if not self.sqlite.acquire_lock(project_id, owner):
            raise RuntimeError(f"Project {project_id} is locked by another session")

        session_record = SessionRecord(
            session_id=session_id,
            project_id=project_id,
            provider=project.provider,
            task_template=project.task_template,
            status="running",
            started_at=started_at,
        )
        self.sqlite.create_session(session_record)
        self.sqlite.add_event(project_id, session_id, "session_started", {"dry_run": dry_run})

        baseline_head = current_head(root) if is_git_repo(root) else None
        provider_patch_path: Path | None = None
        git_patch_path: Path | None = None
        report: RunReport | None = None

        try:
            features = self.file_store.load_features(root)
            selected = task.select_next_feature(features)
            if selected is None:
                ended_at = utc_now_iso()
                report = RunReport(
                    project_id=project_id,
                    session_id=session_id,
                    provider=project.provider,
                    task_template=project.task_template,
                    status="no_pending_features",
                    started_at=started_at,
                    ended_at=ended_at,
                    summary="No pending feature found.",
                )
                md = build_session_markdown(report)
                report_json_path, report_md_path = self.file_store.save_report(root, report, md)
                self.sqlite.finalize_session(
                    session_id,
                    status=report.status,
                    ended_at=ended_at,
                    report_json_path=str(report_json_path),
                    report_md_path=str(report_md_path),
                )
                self.sqlite.add_event(project_id, session_id, "session_completed", report.model_dump())
                return report

            context = self._build_context_bundle(project, selected.id, selected.description)
            request = task.build_prompt(selected, context)
            provider = create_provider(project.provider)
            provider_response = provider.generate(request)

            provider_patch_path = self.file_store.save_provider_patch(root, f"{session_id}.provider", provider_response.patch_text)
            patch_failures: list[str] = []
            patch_text = provider_response.patch_text.strip()
            looks_like_git_patch = patch_text.startswith("diff --git") or "\ndiff --git " in patch_text
            if patch_text and looks_like_git_patch and not dry_run and is_git_repo(root):
                applied, patch_msg = apply_patch_file(root, provider_patch_path)
                if not applied:
                    patch_failures.append(f"provider_patch_apply_failed:{patch_msg}")

            config = project.config or {}
            default_commands = [str(x) for x in config.get("quality_gate_commands", [])]
            test_commands = [*default_commands, *provider_response.test_commands]
            quality = self.quality_gate.run(
                project_root=root,
                commands=test_commands,
                retries=int(config.get("quality_gate_retries", 1)),
                timeout_s=int(config.get("quality_gate_timeout_s", 180)),
                dry_run=dry_run,
            )

            passed, failures = task.validate_completion(selected, provider_response, quality)
            failures.extend(patch_failures)
            if patch_failures:
                passed = False
            if not passed and bool(config.get("auto_rollback_on_failure", True)) and not dry_run:
                rollback_to_head(root, baseline_head)

            progress_entry = ProgressEntry(
                session_id=session_id,
                selected_feature_id=selected.id,
                actions=provider_response.planned_actions,
                result="passed" if passed else "failed",
                blockers=failures,
            )
            if not dry_run:
                task.post_session(
                    project_root=root,
                    file_store=self.file_store,
                    selected_feature=selected,
                    progress_entry=progress_entry,
                    features=features,
                    mark_passed=passed,
                )

            commit_hash: str | None = baseline_head
            if is_git_repo(root):
                git_patch_path = self.file_store.patches_dir(root) / f"{session_id}.patch"
                write_git_patch(root, git_patch_path)
                if auto_commit_enabled and passed and not dry_run and has_changes(root):
                    commit_msg = f"feat(longrun): complete feature {selected.id} in session {session_id}"
                    commit_hash = auto_commit(root, commit_msg)

            refreshed_features = self.file_store.load_features(root)
            next_feature = task.select_next_feature(refreshed_features)

            ended_at = utc_now_iso()
            report = RunReport(
                project_id=project_id,
                session_id=session_id,
                provider=project.provider,
                task_template=project.task_template,
                status="success" if passed else "failed",
                started_at=started_at,
                ended_at=ended_at,
                processed_feature=selected.id,
                next_feature=next_feature.id if next_feature else None,
                tests=quality.model_dump(),
                git={
                    "is_git_repo": is_git_repo(root),
                    "baseline_head": baseline_head,
                    "commit_hash": commit_hash,
                    "provider_patch_path": str(provider_patch_path) if provider_patch_path else "",
                    "git_patch_path": str(git_patch_path) if git_patch_path else "",
                    "auto_commit_enabled": auto_commit_enabled,
                },
                failures=failures,
                artifacts={
                    "feature_list": str(self.file_store.feature_list_path(root)),
                    "progress": str(self.file_store.progress_path(root)),
                    "provider_patch": str(provider_patch_path) if provider_patch_path else "",
                    "git_patch": str(git_patch_path) if git_patch_path else "",
                },
                summary=provider_response.summary,
            )
            report_md = build_session_markdown(report)
            report_json_path, report_md_path = self.file_store.save_report(root, report, report_md)
            self.sqlite.finalize_session(
                session_id,
                status=report.status,
                ended_at=ended_at,
                commit_hash=commit_hash,
                patch_path=str(git_patch_path or provider_patch_path or ""),
                report_json_path=str(report_json_path),
                report_md_path=str(report_md_path),
                error=None if passed else ",".join(failures),
            )
            self.sqlite.add_event(project_id, session_id, "session_completed", report.model_dump())

            if project.webhook_url:
                self._emit_webhook(project.webhook_url, report, int(config.get("webhook_timeout_s", 10)))
            return report
        except Exception as exc:
            ended_at = utc_now_iso()
            trace = traceback.format_exc(limit=6)
            fail_report = RunReport(
                project_id=project_id,
                session_id=session_id,
                provider=project.provider,
                task_template=project.task_template,
                status="failed",
                started_at=started_at,
                ended_at=ended_at,
                failures=[str(exc)],
                summary=trace[-4000:],
            )
            report_md = build_session_markdown(fail_report)
            report_json_path, report_md_path = self.file_store.save_report(root, fail_report, report_md)
            self.sqlite.finalize_session(
                session_id,
                status="failed",
                ended_at=ended_at,
                commit_hash=baseline_head,
                patch_path=str(git_patch_path or provider_patch_path or ""),
                report_json_path=str(report_json_path),
                report_md_path=str(report_md_path),
                error=str(exc),
            )
            self.sqlite.add_event(project_id, session_id, "session_failed", {"error": str(exc)})
            if project.webhook_url:
                self._emit_webhook(project.webhook_url, fail_report, int(project.config.get("webhook_timeout_s", 10)))
            return fail_report
        finally:
            self.sqlite.release_lock(project_id, owner)

    def get_session_detail(self, session_id: str) -> dict[str, Any]:
        session = self.sqlite.get_session(session_id)
        if not session:
            raise KeyError(f"Session not found: {session_id}")
        events = self.sqlite.list_events(session_id)
        return {"session": session.model_dump(), "events": events}

    def get_latest_report(self, project_id: str) -> dict[str, Any]:
        project = self.get_project(project_id)
        payload = self.file_store.latest_report_json(Path(project.root_path))
        if payload is None:
            return {"project_id": project_id, "report": None}
        return {"project_id": project_id, "report": payload}

    def update_webhook(self, project_id: str, webhook_url: str) -> dict[str, Any]:
        _ = self.get_project(project_id)
        self.sqlite.update_webhook(project_id, webhook_url)
        return {"project_id": project_id, "webhook_url": webhook_url}

    def _emit_webhook(self, url: str, report: RunReport, timeout_s: int) -> None:
        payload = {
            "event": "longrun.session.completed",
            "project_id": report.project_id,
            "session_id": report.session_id,
            "status": report.status,
            "report": report.model_dump(),
        }
        try:
            requests.post(url, json=payload, timeout=timeout_s)
        except Exception:
            pass
