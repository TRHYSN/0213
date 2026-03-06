from __future__ import annotations

from longrun.models import ProviderRequest, ProviderResponse
from longrun.providers.base import BaseProvider


class MockProvider(BaseProvider):
    name = "mock"

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        context = request.context_bundle
        feature_id = str(context.get("selected_feature_id", "mock_feature"))
        description = str(context.get("selected_feature_description", ""))
        planned_actions = [
            f"Read feature requirements for {feature_id}",
            "Apply minimal deterministic updates for long-run continuity",
            "Record session artifacts and update progress",
        ]
        return ProviderResponse(
            selected_feature_id=feature_id,
            planned_actions=planned_actions,
            patch_text="",
            test_commands=[],
            summary=f"Mock provider completed planning for {feature_id}",
            metadata={"provider": "mock"},
        )
