from typing import Any

import httpx

from app.core.config import get_settings
from app.core.errors import AppError


def search_people_apify(queries: list[str], max_items: int = 20) -> list[dict[str, Any]]:
    """Run an Apify actor to discover people, capped at max_items."""
    settings = get_settings()
    if not settings.apify_api_token.strip():
        raise AppError("missing_api_key", "APIFY_API_TOKEN is not configured", status_code=503)

    try:
        with httpx.Client(timeout=120.0) as client:
            resp = client.post(
                "https://api.apify.com/v2/acts/apify~google-search-scraper/run-sync-get-dataset-items",
                params={"token": settings.apify_api_token, "limit": max_items},
                json={
                    "queries": "\n".join(queries),
                    "maxPagesPerQuery": 1,
                    "resultsPerPage": min(max_items, 20),
                },
            )
            resp.raise_for_status()
            items = resp.json()
            results: list[dict[str, Any]] = []
            for item in items:
                organic = item.get("organicResults")
                if isinstance(organic, list):
                    results.extend(organic)
                else:
                    results.append(item)
            return results[:max_items]
    except httpx.HTTPError as exc:
        raise AppError("apify_call_failed", f"Apify call failed: {exc}", status_code=502) from exc