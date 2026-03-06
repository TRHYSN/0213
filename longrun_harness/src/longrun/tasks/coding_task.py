from __future__ import annotations

from pathlib import Path
from typing import Any

from longrun.models import FeatureItem, ProgressEntry, ProviderRequest, ProviderResponse, QualityGateResult
from longrun.storage.file_store import FileStore
from longrun.tasks.base import TaskPlugin


class CodingTask(TaskPlugin):
    name = "coding"

    def bootstrap(self, project_root: Path, file_store: FileStore) -> dict[str, str]:
        return file_store.bootstrap_coding_files(project_root)

    def select_next_feature(self, features: list[FeatureItem]) -> FeatureItem | None:
        pending = [f for f in features if not f.passes]
        if not pending:
            return None
        return sorted(pending, key=lambda x: (-x.priority, x.id))[0]

    def build_prompt(self, selected_feature: FeatureItem, context_bundle: dict[str, Any]) -> ProviderRequest:
        system_prompt = (
            "You are a coding session agent in a long-running harness.\n"
            "Rules:\n"
            "1) Work on exactly one feature.\n"
            "2) Keep environment clean and merge-ready.\n"
            "3) Return structured JSON only.\n"
            "4) Include minimal test commands if needed.\n"
        )
        steps = "\n".join([f"- {s}" for s in selected_feature.steps]) if selected_feature.steps else "- (none)"
        user_prompt = (
            f"Selected feature id: {selected_feature.id}\n"
            f"Description: {selected_feature.description}\n"
            f"Priority: {selected_feature.priority}\n"
            f"Steps:\n{steps}\n\n"
            "Context summary:\n"
            f"- Git log:\n{context_bundle.get('git_log', '')}\n"
            f"- Progress tail:\n{context_bundle.get('progress_tail', '')}\n"
            "Return a JSON object with selected_feature_id, planned_actions, patch_text, test_commands, summary, metadata."
        )
        output_schema = {
            "selected_feature_id": "string",
            "planned_actions": ["string"],
            "patch_text": "string",
            "test_commands": ["string"],
            "summary": "string",
            "metadata": {"key": "value"},
        }
        return ProviderRequest(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            context_bundle=context_bundle,
            output_schema=output_schema,
        )

    def validate_completion(
        self,
        selected_feature: FeatureItem,
        provider_response: ProviderResponse,
        quality_result: QualityGateResult,
    ) -> tuple[bool, list[str]]:
        failures: list[str] = []
        if provider_response.selected_feature_id != selected_feature.id:
            failures.append("provider_selected_feature_mismatch")
        if not quality_result.passed:
            failures.append("quality_gate_failed")
        return len(failures) == 0, failures

    def post_session(
        self,
        *,
        project_root: Path,
        file_store: FileStore,
        selected_feature: FeatureItem,
        progress_entry: ProgressEntry,
        features: list[FeatureItem],
        mark_passed: bool,
    ) -> None:
        if mark_passed:
            for item in features:
                if item.id == selected_feature.id:
                    item.passes = True
                    break
            file_store.save_features(project_root, features)
        file_store.append_progress(project_root, progress_entry)

