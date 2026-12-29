import json
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.errors import AppError


def call_openai_json(
    *,
    base_url: str,
    api_key: str,
    model: str,
    system_prompt: str,
    user_content: str,
    provider_name: str = "DeepSeek",
) -> dict[str, Any]:
    """Call an OpenAI-compatible chat completions endpoint and return parsed JSON."""
    key = api_key.strip()
    if not key:
        raise AppError(
            "missing_api_key",
            f"{provider_name} API key is not configured",
            status_code=503,
        )

    prompt = (
        system_prompt
        if "json" in system_prompt.lower()
        else f"{system_prompt}\nReturn valid JSON."
    )
    try:
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(
                f"{base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": prompt},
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
        raise AppError(
            "ai_call_failed", f"{provider_name} call failed: {exc}", status_code=502
        ) from exc


def call_deepseek_json(system_prompt: str, user_content: str) -> dict[str, Any]:
    """Call the configured AI provider (DeepSeek or Grok) and return parsed JSON."""
    settings = get_settings()
    if settings.ai_provider.strip().lower() == "grok":
        return call_openai_json(
            base_url=settings.grok_base_url,
            api_key=settings.grok_api_key,
            model=settings.grok_model,
            system_prompt=system_prompt,
            user_content=user_content,
            provider_name="Grok",
        )
    return call_openai_json(
        base_url=settings.deepseek_base_url,
        api_key=settings.deepseek_api_key,
        model=settings.deepseek_model,
        system_prompt=system_prompt,
        user_content=user_content,
        provider_name="DeepSeek",
    )