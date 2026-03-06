from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from longrun.models import ProviderRequest, ProviderResponse


class BaseProvider(ABC):
    name: str = "base"

    @abstractmethod
    def generate(self, request: ProviderRequest) -> ProviderResponse:
        raise NotImplementedError


def create_provider(name: str) -> BaseProvider:
    normalized = name.strip().lower()
    if normalized == "mock":
        from longrun.providers.mock_provider import MockProvider

        return MockProvider()
    if normalized == "anthropic":
        from longrun.providers.anthropic_provider import AnthropicProvider

        return AnthropicProvider()
    if normalized == "openai":
        from longrun.providers.openai_provider import OpenAIProvider

        return OpenAIProvider()
    raise ValueError(f"Unsupported provider: {name}")


def fallback_response(request: ProviderRequest, provider_name: str) -> ProviderResponse:
    context = request.context_bundle
    feature_id = str(context.get("selected_feature_id", "unknown_feature"))
    description = str(context.get("selected_feature_description", ""))
    return ProviderResponse(
        selected_feature_id=feature_id,
        planned_actions=[
            f"[{provider_name}] fallback planner selected feature {feature_id}",
            "No live model call was made; returning deterministic scaffold output.",
        ],
        patch_text=f"# {provider_name} fallback patch for {feature_id}\n# {description}\n",
        test_commands=[],
        summary=f"Fallback response for {feature_id}",
        metadata={"mode": "fallback"},
    )


def parse_provider_json(raw: dict[str, Any], default_feature_id: str) -> ProviderResponse:
    if "selected_feature_id" not in raw:
        raw["selected_feature_id"] = default_feature_id
    if "planned_actions" not in raw:
        raw["planned_actions"] = []
    if "patch_text" not in raw:
        raw["patch_text"] = ""
    if "test_commands" not in raw:
        raw["test_commands"] = []
    if "summary" not in raw:
        raw["summary"] = ""
    if "metadata" not in raw:
        raw["metadata"] = {}
    return ProviderResponse.model_validate(raw)

