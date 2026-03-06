from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from longrun.models import FeatureItem, ProgressEntry, ProviderRequest, ProviderResponse, QualityGateResult
from longrun.storage.file_store import FileStore


class TaskPlugin(ABC):
    name: str = "base"

    @abstractmethod
    def bootstrap(self, project_root: Path, file_store: FileStore) -> dict[str, str]:
        raise NotImplementedError

    @abstractmethod
    def select_next_feature(self, features: list[FeatureItem]) -> FeatureItem | None:
        raise NotImplementedError

    @abstractmethod
    def build_prompt(self, selected_feature: FeatureItem, context_bundle: dict[str, Any]) -> ProviderRequest:
        raise NotImplementedError

    @abstractmethod
    def validate_completion(
        self,
        selected_feature: FeatureItem,
        provider_response: ProviderResponse,
        quality_result: QualityGateResult,
    ) -> tuple[bool, list[str]]:
        raise NotImplementedError

    @abstractmethod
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
        raise NotImplementedError

