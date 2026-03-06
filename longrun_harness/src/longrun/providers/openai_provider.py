from __future__ import annotations

import json
import os
from typing import Any

from longrun.models import ProviderRequest, ProviderResponse
from longrun.providers.base import BaseProvider, fallback_response, parse_provider_json


class OpenAIProvider(BaseProvider):
    name = "openai"

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        feature_id = str(request.context_bundle.get("selected_feature_id", "unknown_feature"))

        if not api_key:
            return fallback_response(request, self.name)

        try:
            from openai import OpenAI  # type: ignore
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
            + "\n\nOutput strict JSON with keys: "
            + json.dumps(schema_note, ensure_ascii=False)
            + "\n\n"
            + request.user_prompt
        )
        try:
            client = OpenAI(api_key=api_key)
            resp = client.chat.completions.create(
                model=model,
                temperature=0.1,
                response_format={"type": "json_object"},
                messages=[{"role": "user", "content": prompt}],
            )
            content = resp.choices[0].message.content or "{}"
            payload: dict[str, Any] = json.loads(content)
            return parse_provider_json(payload, default_feature_id=feature_id)
        except Exception:
            return fallback_response(request, self.name)

