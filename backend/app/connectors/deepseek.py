import json
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.errors import AppError


def call_deepseek_json(system_prompt: str, user_content: str) -> dict[str, Any]:
    """Call DeepSeek chat completions and return parsed JSON."""
    settings = get_settings()
    api_key = settings.deepseek_api_key.strip()
    if not api_key:
        raise AppError("missing_api_key", "DEEPSEEK_API_KEY is not configured", status_code=503)

    try:
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(
                f"{settings.ai_base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": settings.ai_model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_content},
                    ],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.2,
                },
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            return dict(json.loads(content))
    except (httpx.HTTPError, KeyError, json.JSONDecodeError) as exc:
        raise AppError("ai_call_failed", f"DeepSeek call failed: {exc}", status_code=502) from exc