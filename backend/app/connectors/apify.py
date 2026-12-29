from typing import Any

import httpx

from app.core.config import get_settings
from app.core.errors import AppError

_HEADCOUNT_MAP: dict[str, list[str]] = {
    "1-10": ["A"],
    "11-50": ["B", "C"],
    "51-200": ["D", "E"],
    "201-500": ["F"],
    "501-1000": ["G"],
    "1001+": ["H", "I"],
}


def search_people_apify(
    queries: list[str],
    max_items: int = 20,
    *,
    current_job_titles: list[str] | None = None,
    locations: list[str] | None = None,
    company_size: str | None = None,
) -> list[dict[str, Any]]:
    """Run HarvestAPI LinkedIn Profile Search on Apify, capped at max_items."""
    settings = get_settings()
    if not settings.apify_api_token.strip():
        raise AppError("missing_api_key", "APIFY_API_TOKEN is not configured", status_code=503)

    payload: dict[str, Any] = {"maxItems": max_items}
    if current_job_titles:
        payload["currentJobTitles"] = current_job_titles
    if locations:
        payload["locations"] = locations
    if company_size and company_size in _HEADCOUNT_MAP:
        payload["companyHeadcount"] = _HEADCOUNT_MAP[company_size]
    if queries:
        payload["searchQuery"] = " ".join(queries)

    try:
        with httpx.Client(timeout=120.0) as client:
            resp = client.post(
                "https://api.apify.com/v2/acts/harvestapi~linkedin-profile-search/run-sync-get-dataset-items",
                params={"token": settings.apify_api_token, "limit": max_items},
                json=payload,
            )
            resp.raise_for_status()
            items = resp.json()
            results: list[dict[str, Any]] = []
            for item in items:
                full_name = (
                    item.get("fullName")
                    or item.get("name")
                    or f"{item.get('firstName', '')} {item.get('lastName', '')}".strip()
                    or "Unknown"
                )
                linkedin_url = item.get("linkedinUrl") or item.get("url") or ""
                role = item.get("jobTitle") or item.get("headline") or item.get("title") or ""
                company = item.get("companyName") or item.get("company") or "Unknown"
                results.append(
                    {
                        "name": full_name,
                        "role": role,
                        "company": company,
                        "linkedin_url": linkedin_url,
                        "url": linkedin_url,
                    }
                )
            return results[:max_items]
    except httpx.HTTPError as exc:
        raise AppError("apify_call_failed", f"Apify call failed: {exc}", status_code=502) from exc