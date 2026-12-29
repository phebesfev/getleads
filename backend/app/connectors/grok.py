from typing import Any

from app.connectors.deepseek import call_openai_json
from app.core.config import get_settings


def call_grok_json(system_prompt: str, user_content: str) -> dict[str, Any]:
    """Call Grok/Groq chat completions and return parsed JSON."""
    settings = get_settings()
    return call_openai_json(
        base_url=settings.grok_base_url,
        api_key=settings.grok_api_key,
        model=settings.grok_model,
        system_prompt=system_prompt,
        user_content=user_content,
        provider_name="Grok",
    )
