import json
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.errors import AppError


def call_gemini_json(system_prompt: str, user_content: str) -> dict[str, Any]:
    """Call Gemini generateContent API and return parsed JSON."""
    settings = get_settings()
    api_key = settings.gemini_api_key.strip()
    if not api_key:
        raise AppError("missing_api_key", "GEMINI_API_KEY is not configured", status_code=503)

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent"
    )
    try:
        with httpx.Client(timeout=30.0) as client:
            for attempt in range(2):
                try:
                    resp = client.post(
                        url,
                        headers={"x-goog-api-key": api_key},
                        json={
                            "system_instruction": {"parts": [{"text": system_prompt}]},
                            "contents": [{"role": "user", "parts": [{"text": user_content}]}],
                            "generationConfig": {
                                "responseMimeType": "application/json",
                                "temperature": 0.2,
                            },
                        },
                    )
                    break
                except httpx.TransportError:
                    if attempt == 1:
                        raise
            resp.raise_for_status()
            content = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            return dict(json.loads(content))
    except (httpx.HTTPError, KeyError, IndexError, json.JSONDecodeError) as exc:
        raise AppError("ai_call_failed", f"Gemini call failed: {exc}", status_code=502) from exc
