from concurrent.futures import ThreadPoolExecutor
from typing import Any
from urllib.parse import urlparse

import httpx

from app.core.config import get_settings
from app.core.errors import AppError

_BLOCKED_PUBLIC_HOSTS = (
    "facebook.com",
    "instagram.com",
    "tiktok.com",
    "twitter.com",
    "x.com",
    "linkedin.com",
    "lnkd.in",
    "youtube.com",
    "youtu.be",
    "tfaforms.net",
    "omniupdate.com",
)


def _is_public_page_url(url: str) -> bool:
    raw = (url or "").strip()
    if not raw.startswith(("http://", "https://")):
        return False
    if raw.lower().endswith(".pdf") or ".pdf?" in raw.lower():
        return False
    try:
        host = urlparse(raw).netloc.lower()
    except ValueError:
        return False
    if host.startswith("www."):
        host = host[4:]
    return bool(host) and not any(
        host == blocked or host.endswith("." + blocked) for blocked in _BLOCKED_PUBLIC_HOSTS
    )


def _require_token() -> str:
    settings = get_settings()
    token = settings.apify_api_token.strip()
    if not token:
        raise AppError("missing_api_key", "APIFY_API_TOKEN is not configured", status_code=503)
    return token


def _run_actor(
    actor: str,
    payload: dict[str, Any],
    max_items: int,
    timeout: float = 120.0,
) -> list[dict[str, Any]]:
    token = _require_token()
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(
                f"https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items",
                params={"token": token, "limit": max_items},
                json=payload,
            )
            resp.raise_for_status()
            items = resp.json()
            if not isinstance(items, list):
                return []
            return [item for item in items if isinstance(item, dict)]
    except httpx.HTTPError as exc:
        raise AppError("apify_call_failed", f"Apify call failed: {exc}", status_code=502) from exc


def _read_one_public_query(query: str, max_results_per: int) -> list[dict[str, Any]]:
    try:
        return _run_actor(
            "apify~rag-web-browser",
            {
                "query": query,
                "maxResults": max_results_per,
                "outputFormats": ["markdown"],
            },
            max_results_per,
            timeout=180.0,
        )
    except AppError:
        return []


def read_public_pages(queries: list[str], max_results_per: int = 3) -> list[dict[str, Any]]:
    """Read public website, directory, and news pages, including page text."""
    clean = [q.strip() for q in queries if isinstance(q, str) and q.strip()][:3]
    if not clean:
        return []
    workers = min(3, len(clean))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        fetched = list(pool.map(lambda query: (query, _read_one_public_query(query, max_results_per)), clean))

    pages: list[dict[str, Any]] = []
    seen: set[str] = set()
    for query, items in fetched:
        for item in items:
            crawl = item.get("crawl") if isinstance(item.get("crawl"), dict) else {}
            meta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
            url = str(item.get("url") or crawl.get("loadedUrl") or meta.get("url") or "").strip()
            text = str(item.get("markdown") or item.get("text") or item.get("content") or "").strip()
            identity = url.split("?")[0].rstrip("/").lower()
            if not _is_public_page_url(url) or identity in seen:
                continue
            seen.add(identity)
            pages.append(
                {
                    "title": str(meta.get("title") or item.get("title") or url)[:240],
                    "url": url,
                    "description": text[:400],
                    "text": " ".join(text.split())[:1800],
                    "query": query,
                }
            )
            if len(pages) >= 9:
                return pages
    return pages


def search_google_apify(queries: list[str], max_items: int = 20) -> list[dict[str, Any]]:
    """Run a public Google search and return organic page results."""
    clean = [q.strip() for q in queries if isinstance(q, str) and q.strip()]
    if not clean:
        return []
    items = _run_actor(
        "apify~google-search-scraper",
        {
            "queries": "\n".join(clean),
            "maxPagesPerQuery": 1,
            "resultsPerPage": min(max_items, 20),
        },
        max_items,
    )
    results: list[dict[str, Any]] = []
    for item in items:
        organic = item.get("organicResults")
        rows = organic if isinstance(organic, list) else [item]
        for row in rows:
            if not isinstance(row, dict):
                continue
            url = str(row.get("url") or row.get("link") or "").strip()
            if not url:
                continue
            results.append(
                {
                    "title": str(row.get("title") or "").strip(),
                    "url": url,
                    "description": str(row.get("description") or row.get("snippet") or "").strip(),
                }
            )
            if len(results) >= max_items:
                return results
    return results


def search_people_apify(
    queries: list[str],
    max_items: int = 20,
    *,
    current_job_titles: list[str] | None = None,
    locations: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Find LinkedIn people and return name, role, company, and profile URL."""
    payload: dict[str, Any] = {
        "maxItems": max_items,
        "profileScraperMode": "Short",
    }
    titles = [t.strip() for t in (current_job_titles or []) if t and t.strip()]
    places = [p.strip() for p in (locations or []) if p and p.strip()]
    if titles:
        payload["currentJobTitles"] = titles[:5]
    if places:
        payload["locations"] = places[:3]
    clean_queries = [q.strip() for q in queries if isinstance(q, str) and q.strip()]
    if clean_queries:
        payload["searchQuery"] = clean_queries[0]
    elif titles:
        payload["searchQuery"] = titles[0]
    else:
        return []

    items = _run_actor("harvestapi~linkedin-profile-search", payload, max_items)
    results: list[dict[str, Any]] = []
    for item in items:
        full_name = (
            item.get("fullName")
            or item.get("name")
            or f"{item.get('firstName', '')} {item.get('lastName', '')}".strip()
        )
        linkedin_url = str(item.get("linkedinUrl") or item.get("url") or "").strip()
        role = str(item.get("jobTitle") or item.get("headline") or item.get("title") or "").strip()
        company = str(item.get("companyName") or item.get("company") or "").strip()
        current = item.get("currentPosition") or item.get("currentPositions")
        if isinstance(current, list) and current and isinstance(current[0], dict):
            first_pos = current[0]
            company = company or str(first_pos.get("companyName") or "").strip()
            role = role or str(first_pos.get("title") or first_pos.get("jobTitle") or "").strip()
        if not company and " at " in role.lower():
            company = role.split(" at ", 1)[-1].split("|", 1)[0].strip()
        results.append(
            {
                "name": str(full_name or "").strip(),
                "role": role,
                "company": company,
                "url": linkedin_url,
                "linkedin_url": linkedin_url,
            }
        )
    return results[:max_items]


def search_companies_apify(
    query: str,
    max_items: int = 10,
    *,
    locations: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Find LinkedIn company pages for buyer organizations."""
    search_query = query.strip()
    places = [p.strip() for p in (locations or []) if p and p.strip()]
    if not search_query and not places:
        return []
    payload: dict[str, Any] = {
        "scraperMode": "short",
        "searchQuery": search_query or places[0],
        "maxItems": max_items,
    }
    if places:
        payload["locations"] = places[:3]
    items = _run_actor("harvestapi~linkedin-company-search", payload, max_items)
    results: list[dict[str, Any]] = []
    for item in items:
        url = str(item.get("linkedinUrl") or item.get("url") or "").strip()
        if "/in/" in url.lower():
            continue
        name = str(item.get("name") or item.get("companyName") or "").strip()
        if len(name) < 2:
            continue
        website = str(item.get("website") or "").strip()
        if website and not website.startswith(("http://", "https://")):
            website = ""
        results.append(
            {
                "name": name,
                "role": "Company page",
                "company": name,
                "url": url or website,
                "linkedin_url": url or website,
                "website": website,
                "industry": str(item.get("industry") or "").strip(),
                "description": str(item.get("description") or item.get("tagline") or "").strip(),
            }
        )
    return results[:max_items]
