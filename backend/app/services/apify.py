from __future__ import annotations

import logging
from typing import Any

from apify_client import ApifyClient

from app.config import Settings
from app.models.schemas import IcpInput

logger = logging.getLogger(__name__)

_HEADCOUNT_MAP: dict[str, list[str]] = {
    "1-10": ["B"],
    "11-50": ["C"],
    "51-200": ["D"],
    "201-500": ["E"],
    "501-1000": ["F"],
    "501-1,000": ["F"],
    "1001-5000": ["G"],
    "1,001-5,000": ["G"],
    "5001-10000": ["H"],
    "5,001-10,000": ["H"],
    "10001+": ["I"],
    "10,001+": ["I"],
    "11-200": ["C", "D"],
    "51-500": ["D", "E"],
}

def _client(settings: Settings) -> ApifyClient:
    if not settings.apify_api_token:
        raise ValueError("APIFY_API_TOKEN is not set")
    return ApifyClient(settings.apify_api_token)

def _run_actor(settings: Settings, actor_id: str, run_input: dict[str, Any]) -> list[dict[str, Any]]:
    client = _client(settings)
    logger.info("Starting Apify actor %s", actor_id)
    run = client.actor(actor_id).call(run_input=run_input, timeout_secs=600)
    dataset_id = run["defaultDatasetId"]
    items = list(client.dataset(dataset_id).iterate_items())
    logger.info("Apify actor %s returned %s items", actor_id, len(items))
    return items

def map_company_headcount(company_size: str | None) -> list[str]:
    if not company_size:
        return []
    key = company_size.strip()
    if key in _HEADCOUNT_MAP:
        return _HEADCOUNT_MAP[key]
    for known, codes in _HEADCOUNT_MAP.items():
        if known in key:
            return codes
    return []

def build_search_input(
    settings: Settings,
    icp: IcpInput,
    brief: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Map ICP (+ optional DeepSeek brief) → harvestapi/linkedin-profile-search input."""
    brief = brief or {}
    apify_search = brief.get("apify_search") or {}

    roles = apify_search.get("currentJobTitles") or icp.target_roles or []
    locations = apify_search.get("locations") or icp.target_geographies or []
    search_query = apify_search.get("searchQuery")
    if not search_query:
        queries = brief.get("search_queries") or []
        search_query = queries[0] if queries else (roles[0] if roles else "decision maker")

    max_items = icp.max_items or settings.apify_default_max_items
    headcount = apify_search.get("companyHeadcount") or map_company_headcount(icp.company_size)

    run_input: dict[str, Any] = {
        "profileScraperMode": settings.apify_profile_scraper_mode,
        "searchQuery": search_query,
        "maxItems": max_items,
        "currentJobTitles": [r for r in roles if r],
        "locations": [g for g in locations if g],
    }
    if headcount:
        run_input["companyHeadcount"] = headcount

    return {k: v for k, v in run_input.items() if v not in (None, [], "")}

def search_linkedin_people(
    settings: Settings,
    icp: IcpInput,
    brief: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Discover prospects from ICP via HarvestAPI LinkedIn profile search."""
    run_input = build_search_input(settings, icp, brief)
    return _run_actor(settings, settings.apify_linkedin_search_actor, run_input)

def scrape_linkedin_profiles(settings: Settings, profile_urls: list[str]) -> list[dict[str, Any]]:
    """Enrich specific LinkedIn profile URLs via HarvestAPI profile scraper."""
    urls = [u.strip() for u in profile_urls if u and u.strip()]
    if not urls:
        return []
    run_input = {
        "profileScraperMode": "Profile details no email ($4 per 1k)",
        "queries": urls,
    }
    return _run_actor(settings, settings.apify_linkedin_profile_actor, run_input)

def normalize_profile(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize HarvestAPI / legacy actor fields for DeepSeek scoring."""
    first = raw.get("firstName") or ""
    last = raw.get("lastName") or ""
    name = (raw.get("fullName") or f"{first} {last}".strip() or None)

    company = raw.get("companyName") or raw.get("company")
    title = raw.get("headline") or raw.get("jobTitle")
    current = raw.get("currentPosition") or raw.get("currentPositions")
    position_description = ""
    company_industry = raw.get("industry") or ""
    company_description = ""
    if isinstance(current, list) and current:
        first_pos = current[0] or {}
        company = company or first_pos.get("companyName") or (first_pos.get("company") or {}).get("name")
        title = first_pos.get("position") or first_pos.get("title") or title
        company_info = first_pos.get("company") if isinstance(first_pos.get("company"), dict) else {}
        position_description = first_pos.get("description") or ""
        company_industry = company_info.get("industry") or company_industry
        company_description = company_info.get("description") or ""
    elif isinstance(current, dict):
        company = company or current.get("companyName")
        title = current.get("position") or title
        company_info = current.get("company") if isinstance(current.get("company"), dict) else {}
        position_description = current.get("description") or ""
        company_industry = company_info.get("industry") or company_industry
        company_description = company_info.get("description") or ""

    location = raw.get("addressWithCountry") or raw.get("location")
    if isinstance(location, dict):
        location = (
            location.get("linkedinText")
            or (location.get("parsed") or {}).get("text")
            or location.get("countryFull")
        )

    return {
        "fullName": name,
        "headline": title,
        "company": company,
        "location": location,
        "linkedinUrl": raw.get("linkedinUrl") or raw.get("profileUrl") or raw.get("url"),
        "industry": company_industry,
        "profileSummary": (raw.get("about") or raw.get("summary") or "")[:1200],
        "currentRoleDescription": str(position_description)[:1000],
        "companyDescription": str(company_description)[:1000],
        "_raw": raw,
    }
