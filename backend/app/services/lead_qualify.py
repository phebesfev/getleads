from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from app.connectors.deepseek import call_deepseek_json
from app.models.customer_profile import CustomerProfile

_BLOCKED_HOSTS = (
    "facebook.com",
    "fb.com",
    "instagram.com",
    "tiktok.com",
    "twitter.com",
    "x.com",
    "youtube.com",
    "youtu.be",
    "play.google.com",
    "apps.apple.com",
)
_VENDOR_PHRASES = (
    "management software",
    "school management system",
    "student management",
    "education management system",
    "edtech",
    "software suite",
    "saas",
)
_PERSON_SPLIT = re.compile(r"\s+[-|–]\s+")


def _clean(value: Any) -> str:
    return " ".join(str(value or "").split())


def host_of(url: str) -> str:
    try:
        host = urlparse(url).netloc.lower()
    except ValueError:
        return ""
    if host.startswith("www."):
        host = host[4:]
    return host


def is_blocked_url(url: str) -> bool:
    raw = (url or "").strip().lower()
    if not raw.startswith(("http://", "https://")):
        return True
    if raw.endswith(".pdf") or ".pdf?" in raw:
        return True
    host = host_of(raw)
    return any(host == blocked or host.endswith("." + blocked) for blocked in _BLOCKED_HOSTS)


def is_linkedin_person_url(url: str) -> bool:
    host = host_of(url)
    return (host == "linkedin.com" or host.endswith(".linkedin.com")) and "/in/" in url.lower()


def is_linkedin_company_url(url: str) -> bool:
    host = host_of(url)
    return (host == "linkedin.com" or host.endswith(".linkedin.com")) and "/company/" in url.lower()


def looks_like_person_name(name: str) -> bool:
    clean = _clean(name)
    if len(clean) < 3 or clean.lower().startswith("http"):
        return False
    parts = [part for part in re.split(r"\s+", clean) if part]
    if len(parts) < 2 or len(parts) > 6:
        return False
    return all(re.search(r"[A-Za-z\u1200-\u137F]", part) for part in parts)


def _seller_tokens(profile: CustomerProfile) -> set[str]:
    tokens = {
        _clean(profile.company_name).lower(),
        host_of(profile.website_url),
    }
    return {token for token in tokens if token}


def is_seller_or_competitor(text: str, profile: CustomerProfile) -> bool:
    blob = _clean(text).lower()
    if not blob:
        return False
    for token in _seller_tokens(profile):
        if token and token in blob:
            return True
    return any(phrase in blob for phrase in _VENDOR_PHRASES)


_SCHOOL_WORDS = (
    "school",
    "academy",
    "principal",
    "kindergarten",
    "preparatory",
    "elementary",
    "secondary school",
    "high school",
    "head of school",
    "school owner",
    "school administrator",
    "school director",
)


def is_school_profile(profile: CustomerProfile) -> bool:
    industry = (profile.industry or "").lower()
    product = (profile.product_description or "").lower()
    roles = " ".join(str(role) for role in profile.target_roles).lower()
    seller_is_school = any(word in industry for word in ("education", "edtech", "school")) or any(
        phrase in product
        for phrase in (
            "school management",
            "school software",
            "for schools",
            "education software",
            "edtech",
        )
    )
    mixed_buyers = any(
        word in f"{industry} {product} {roles}"
        for word in ("hospital", "clinic", "hotel", "it services")
    )
    if mixed_buyers and "education" not in industry and "edtech" not in industry:
        return False
    return seller_is_school


def matches_buyer(item: dict[str, Any], profile: CustomerProfile) -> bool:
    """Keep a school-software lead only when the person or company is a school buyer."""
    if not is_school_profile(profile):
        return True
    text = " ".join(
        [
            _clean(item.get("name")),
            _clean(item.get("role")),
            _clean(item.get("company")),
            _clean(item.get("industry")),
            _clean(item.get("description")),
        ]
    ).lower()
    return any(word in text for word in _SCHOOL_WORDS)


def accept_lead(item: dict[str, Any], profile: CustomerProfile) -> dict[str, str] | None:
    """Keep a lead only when it is a real person or buyer company with a company name."""
    name = _clean(item.get("name"))
    role = _clean(item.get("role"))
    company = _clean(item.get("company"))
    url = _clean(item.get("url") or item.get("linkedin_url"))
    if not name or not company or company.lower() in {"unknown", "n/a", "none"}:
        return None
    if is_blocked_url(url):
        return None
    if company.lower() == _clean(profile.company_name).lower():
        return None
    if is_seller_or_competitor(
        f"{name} {role} {company} {url} {item.get('description', '')} {item.get('industry', '')}",
        profile,
    ):
        return None
    if not matches_buyer(item, profile):
        return None

    is_company_page = role == "Company page" or is_linkedin_company_url(url)
    if is_company_page:
        return {
            "name": company[:120],
            "role": "Company page",
            "company": company[:150],
            "url": url[:500],
        }
    if not looks_like_person_name(name):
        return None
    if not role or role.lower() in {"mr", "mr.", "mrs", "mrs.", "ms", "ms.", "dr", "dr."}:
        return None
    return {
        "name": name[:120],
        "role": role[:150],
        "company": company[:150],
        "url": url[:500],
    }


def parse_linkedin_google_result(item: dict[str, Any]) -> dict[str, str] | None:
    url = _clean(item.get("url"))
    if not is_linkedin_person_url(url):
        return None
    title = _clean(item.get("title")).replace("| LinkedIn", "").replace("| linkedin", "")
    description = _clean(item.get("description"))
    parts = [part.strip() for part in _PERSON_SPLIT.split(title) if part.strip()]
    name = parts[0] if parts else ""
    role = ""
    company = ""
    if len(parts) >= 3:
        role = parts[1]
        company = parts[2]
    elif len(parts) == 2:
        second = parts[1]
        at_match = re.search(r"(.+?)\s+at\s+(.+)", second, re.I)
        if at_match:
            role = at_match.group(1).strip()
            company = at_match.group(2).strip()
        else:
            role = second
        if not company:
            of_match = re.search(r"(.+?)\s+of\s+(.+)", role or second, re.I)
            if of_match:
                role = of_match.group(1).strip()
                company = of_match.group(2).strip(" .")
    if not company:
        at_match = re.search(r"\bat\s+([^|]+)", description, re.I)
        if at_match:
            company = at_match.group(1).strip()
    if not company:
        of_match = re.search(r"\b(?:principal|director|head)\s+of\s+([^|]+)", f"{role} {description}", re.I)
        if of_match:
            company = of_match.group(1).strip(" .")
    if not looks_like_person_name(name) or not company:
        return None
    return {
        "name": name,
        "role": role or "LinkedIn member",
        "company": company,
        "url": url,
    }


def _text_has(text: str, value: str) -> bool:
    needle = " ".join((value or "").split()).lower()
    if len(needle) < 2:
        return False
    return needle in " ".join((text or "").split()).lower()


def extract_people_from_pages(
    pages: list[dict[str, Any]],
    profile: CustomerProfile,
) -> list[dict[str, str]]:
    """Keep a public person only when the page itself names the person and the company."""
    usable = [
        {
            "title": _clean(page.get("title")),
            "url": _clean(page.get("url")),
            "text": _clean(page.get("text") or page.get("description")),
        }
        for page in pages
        if _clean(page.get("url"))
        and not is_blocked_url(_clean(page.get("url")))
        and not is_linkedin_person_url(_clean(page.get("url")))
        and not is_linkedin_company_url(_clean(page.get("url")))
        and len(_clean(page.get("text") or page.get("description"))) >= 40
    ]
    if not usable:
        return []

    try:
        response = call_deepseek_json(
            "Extract people named on these public pages. Return JSON with key leads: "
            "a list of objects with name, role, company, url. Keep a person only when the "
            "page text prints both the person's name and the company they work for. "
            "Do not invent a name, role, or company. Skip software vendors.",
            (
                f"Seller: {profile.company_name}\n"
                f"Product: {profile.product_description}\n"
                f"Target buyers: {profile.target_roles}\n"
                f"Pages: {usable}"
            ),
        )
    except Exception:
        return []
    pages_by_url = {page["url"].rstrip("/").lower(): page for page in usable}
    kept: list[dict[str, str]] = []
    seen: set[str] = set()
    raw_leads = response.get("leads", [])
    if not isinstance(raw_leads, list):
        return []
    for item in raw_leads:
        if not isinstance(item, dict):
            continue
        url = _clean(item.get("url"))
        page = pages_by_url.get(url.rstrip("/").lower())
        if page is None:
            continue
        name = _clean(item.get("name"))
        company = _clean(item.get("company"))
        if not _text_has(page["text"], name) or not _text_has(page["text"], company):
            continue
        accepted = accept_lead(
            {
                "name": name,
                "role": _clean(item.get("role")) or "Contact",
                "company": company,
                "url": page["url"],
            },
            profile,
        )
        if accepted is None:
            continue
        key = f"{accepted['name'].lower()}|{accepted['company'].lower()}"
        if key in seen:
            continue
        seen.add(key)
        kept.append(accepted)
    return kept


def extract_public_people(
    results: list[dict[str, Any]],
    profile: CustomerProfile,
) -> list[dict[str, str]]:
    usable = [
        {
            "title": _clean(item.get("title")),
            "url": _clean(item.get("url")),
            "description": _clean(item.get("description")),
        }
        for item in results
        if _clean(item.get("url")) and not is_blocked_url(_clean(item.get("url")))
    ]
    if not usable:
        return []

    parsed: list[dict[str, str]] = []
    leftover: list[dict[str, str]] = []
    for item in usable:
        linkedin_person = parse_linkedin_google_result(item)
        if linkedin_person:
            parsed.append(linkedin_person)
        elif not is_linkedin_company_url(item["url"]):
            leftover.append(item)

    if leftover:
        response = call_deepseek_json(
            "Extract real buyer people or buyer organizations from public search results. "
            "Return JSON with key leads: a list of objects with name, role, company, url. "
            "Keep a person only when the result names the person and the company they work for. "
            "Keep an organization only when it is a buyer, such as a school, and use role "
            "'Company page'. Skip software vendors, news articles with no named buyer, videos, "
            "PDFs, app listings, and social posts. Do not invent a name, role, or company.",
            (
                f"Seller: {profile.company_name}\n"
                f"Product: {profile.product_description}\n"
                f"Industry: {profile.industry}\n"
                f"Location: {profile.location}\n"
                f"Target buyers: {profile.target_roles}\n"
                f"Results: {leftover}"
            ),
        )
        raw_leads = response.get("leads", [])
        if isinstance(raw_leads, list):
            allowed_urls = {item["url"].rstrip("/").lower() for item in leftover}
            for item in raw_leads:
                if not isinstance(item, dict):
                    continue
                url = _clean(item.get("url"))
                if url.rstrip("/").lower() not in allowed_urls:
                    continue
                parsed.append(
                    {
                        "name": _clean(item.get("name")),
                        "role": _clean(item.get("role")),
                        "company": _clean(item.get("company")),
                        "url": url,
                    }
                )

    kept: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in parsed:
        accepted = accept_lead(item, profile)
        if accepted is None:
            continue
        key = f"{accepted['name'].lower()}|{accepted['company'].lower()}|{accepted['url'].lower()}"
        if key in seen:
            continue
        seen.add(key)
        kept.append(accepted)
    return kept
