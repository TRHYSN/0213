from __future__ import annotations

import json
import os
from typing import Any

from longrun.models import ProviderRequest, ProviderResponse
from longrun.providers.base import BaseProvider, fallback_response, parse_provider_json


class AnthropicProvider(BaseProvider):
    name = "anthropic"

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
        model = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest")
        feature_id = str(request.context_bundle.get("selected_feature_id", "unknown_feature"))

        if not api_key:
            return fallback_response(request, self.name)

        try:
            import anthropic  # type: ignore
        except Exception:
            return fallback_response(request, self.name)

        schema_note = {
            "selected_feature_id": "string",
            "planned_actions": ["string"],
            "patch_text": "string",
            "test_commands": ["string"],
            "summary": "string",
            "metadata": {"key": "value"},
        }
        prompt = (
            request.system_prompt
            + "\n\nOutput strict JSON only with keys: "
            + json.dumps(schema_note, ensure_ascii=False)
            + "\n\n"
            + request.user_prompt
        )
        try:
            client = anthropic.Anthropic(api_key=api_key)
            response = client.messages.create(
                model=model,
                max_tokens=1200,
                temperature=0.1,
                messages=[{"role": "user", "content": prompt}],
            )
            text_blocks = [b.text for b in response.content if getattr(b, "type", "") == "text"]
            content = "\n".join(text_blocks).strip() or "{}"
            payload: dict[str, Any] = json.loads(content)
            return parse_provider_json(payload, default_feature_id=feature_id)
        except Exception:
            return fallback_response(request, self.name)

