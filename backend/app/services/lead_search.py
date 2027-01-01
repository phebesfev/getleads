from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.apify import (
    read_public_pages,
    search_companies_apify,
    search_google_apify,
    search_people_apify,
)
from app.connectors.deepseek import call_deepseek_json
from app.connectors.website import fetch_website_text
from app.core.errors import AppError
from app.models.customer_profile import CustomerProfile
from app.models.search import Company, Lead, LeadEvidence, SearchRun, UsageLog
from app.services.job_runner import JobContext, job_runner
from app.services.lead_exclusion import get_excluded_urls
from app.services.lead_qualify import (
    accept_lead,
    extract_people_from_pages,
    extract_public_people,
    is_blocked_url,
    is_linkedin_company_url,
    is_linkedin_person_url,
    is_school_profile,
    parse_linkedin_google_result,
)
from app.services.lead_scoring import score_leads_in_batches


def _normalize(value: str) -> str:
    return value.strip().lower().rstrip("/")


def _get_or_create_company(db: Session, user_id: str, name: str, website: str = "") -> Company:
    norm = _normalize(name)
    existing = db.scalar(
        select(Company).where(Company.user_id == user_id, Company.name_normalized == norm)
    )
    if existing is not None:
        return existing
    company = Company(
        user_id=user_id,
        name=name.strip(),
        website=website,
        name_normalized=norm,
    )
    db.add(company)
    db.flush()
    return company


_TITLE_WORDS = (
    "principal",
    "owner",
    "director",
    "manager",
    "officer",
    "administrator",
    "founder",
    "ceo",
    "cto",
    "head",
    "lead",
)


def _looks_like_job_title(value: str) -> bool:
    text = value.strip()
    if not text or len(text) > 40:
        return False
    low = text.lower()
    return any(word in low for word in _TITLE_WORDS)


def _short_titles(profile: CustomerProfile, planned: list[str]) -> list[str]:
    if _buyer_words(profile) == "school":
        return ["School Principal", "School Owner", "Head of School", "School Administrator"]
    titles = [title.strip() for title in planned if _looks_like_job_title(title)]
    if titles:
        return titles[:5]
    fallback: list[str] = []
    for role in profile.target_roles:
        text = str(role).strip()
        if _looks_like_job_title(text):
            fallback.append(text)
            continue
        words = [part for part in text.replace(",", " ").split() if part]
        short = " ".join(words[:3]).strip()
        if _looks_like_job_title(short):
            fallback.append(short)
    return fallback[:5] or ["Operations Manager", "IT Manager", "Founder"]


_PRODUCT_WORDS = (
    "software",
    "system",
    "platform",
    "saas",
    "edtech",
    "app",
    "solution",
    "solutions",
    "technology",
    "digital",
    "offline",
    "management",
)


_COUNTRY_NAMES = (
    ("ethiopia", "Ethiopia"),
    ("united states", "United States"),
    ("usa", "United States"),
    ("kenya", "Kenya"),
    ("uganda", "Uganda"),
    ("rwanda", "Rwanda"),
)


def _search_place(profile: CustomerProfile) -> str:
    location = (profile.location or "").strip()
    if not location:
        return ""
    low = location.lower()
    if "ethiopia" in low:
        return "Ethiopia"
    for needle, name in _COUNTRY_NAMES:
        if needle in low:
            return name
    parts = [part.strip() for part in location.split(",") if part.strip()]
    return parts[-1] if parts else location


def _locations(profile: CustomerProfile) -> list[str]:
    location = (profile.location or "").strip()
    found: list[str] = []
    low = location.lower()
    for needle, name in _COUNTRY_NAMES:
        if needle in low and name not in found:
            found.append(name)
    if found:
        if "Ethiopia" in found:
            found = ["Ethiopia", *[name for name in found if name != "Ethiopia"]]
        return found[:3]
    place = _search_place(profile)
    return [place] if place else []


def _buyer_words(profile: CustomerProfile) -> str:
    if is_school_profile(profile):
        return "school"
    industry = (profile.industry or "").strip()
    return industry.split("/")[0].strip() if industry else "organization"


def _buyer_org_types(profile: CustomerProfile) -> list[str]:
    blob = " ".join(
        [
            profile.industry or "",
            profile.product_description or "",
            " ".join(str(role) for role in profile.target_roles),
        ]
    ).lower()
    types: list[str] = []
    if is_school_profile(profile) or "school" in blob or "principal" in blob:
        types.append("school")
    if "hospital" in blob or "clinic" in blob:
        types.append("hospital")
    if not types:
        types.append(_buyer_words(profile))
    return types


def _clean_query(query: str, profile: CustomerProfile) -> str:
    words = []
    seller_bits = {
        part.lower()
        for part in (profile.company_name or "").replace("/", " ").split()
        if len(part) > 2
    }
    for raw in query.replace("/", " ").split():
        word = raw.strip(" ,.;:").strip()
        if not word:
            continue
        low = word.lower()
        if low in _PRODUCT_WORDS or low in seller_bits:
            continue
        words.append(word)
    deduped: list[str] = []
    seen_words: set[str] = set()
    for word in words:
        key = word.lower()
        if key in seen_words:
            continue
        seen_words.add(key)
        deduped.append(word)
    cleaned = " ".join(deduped).strip()
    place = _search_place(profile)
    if place and place.lower() not in cleaned.lower():
        cleaned = f"{cleaned} {place}".strip()
    return cleaned


def _public_queries(
    profile: CustomerProfile,
    job_titles: list[str],
    planned: list[str] | None = None,
) -> list[str]:
    place = _search_place(profile)
    buyer = _buyer_words(profile)
    role = job_titles[0] if job_titles else "manager"
    defaults = [
        " ".join(part for part in (buyer, place, "directory", role, "contact") if part),
        " ".join(part for part in (buyer, place, role, "news") if part),
        " ".join(part for part in (buyer, place, role) if part),
    ]
    queries: list[str] = []
    seen: set[str] = set()
    for raw in [*(planned or []), *defaults]:
        cleaned = _clean_query(str(raw), profile)
        key = cleaned.lower()
        if len(cleaned.split()) < 2 or key in seen:
            continue
        seen.add(key)
        queries.append(cleaned)
        if len(queries) >= 3:
            break
    return queries or defaults


def _people_search_query(profile: CustomerProfile, job_titles: list[str], planned: str) -> str:
    place = _search_place(profile)
    buyer = _buyer_words(profile)
    if buyer == "school":
        return " ".join(part for part in ("school principal", place) if part)
    role = job_titles[0] if job_titles else "manager"
    query = _clean_query(planned, profile) if planned.strip() else ""
    if not query:
        query = " ".join(part for part in (role, buyer, place) if part)
    if buyer and buyer.lower() not in query.lower():
        query = f"{query} {buyer}".strip()
    if place and place.lower() not in query.lower():
        query = f"{query} {place}".strip()
    return query


def _company_search_query(profile: CustomerProfile) -> str:
    org = _buyer_org_types(profile)[0]
    return " ".join(part for part in (org, _search_place(profile)) if part).strip()


def _company_search_queries(profile: CustomerProfile) -> list[str]:
    place = _search_place(profile)
    queries: list[str] = []
    for org in _buyer_org_types(profile)[:2]:
        query = " ".join(part for part in (org, place) if part).strip()
        if query and query not in queries:
            queries.append(query)
    return queries or [_company_search_query(profile)]


def _linkedin_google_queries(
    profile: CustomerProfile,
    job_titles: list[str],
    people_query: str,
) -> list[str]:
    place = _search_place(profile)
    queries = [f"site:linkedin.com/in {people_query}".strip()]
    roles = " ".join(str(role) for role in profile.target_roles).lower()
    extras: list[str] = []
    if "principal" in roles or "school" in roles:
        extras.append(" ".join(part for part in ("school principal", place) if part))
    if "hospital" in roles:
        extras.append(" ".join(part for part in ("hospital administrator", place) if part))
    if job_titles:
        extras.append(" ".join(part for part in (job_titles[0], place) if part))
    for extra in extras:
        query = f"site:linkedin.com/in {extra}".strip()
        if extra and query not in queries:
            queries.append(query)
        if len(queries) >= 3:
            break
    return queries


def _people_from_google(queries: list[str], max_items: int) -> list[dict[str, Any]]:
    rows = search_google_apify(queries, max_items=max_items)
    people: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in rows:
        parsed = parse_linkedin_google_result(item)
        if parsed is None:
            continue
        key = parsed["url"].rstrip("/").lower()
        if key in seen:
            continue
        seen.add(key)
        people.append(parsed)
        if len(people) >= max_items:
            break
    return people


def _accepted(items: list[dict[str, Any]], profile: CustomerProfile) -> list[dict[str, Any]]:
    kept: list[dict[str, Any]] = []
    for item in items:
        accepted = accept_lead(item, profile)
        if accepted is not None:
            kept.append(accepted)
    return kept


def _share_sources(
    people: list[dict[str, Any]],
    companies: list[dict[str, Any]],
    public: list[dict[str, Any]],
    want: int,
) -> list[dict[str, Any]]:
    """Keep LinkedIn people, company pages, and public-web people in the same list."""
    groups = [group for group in (people, companies, public) if group]
    if not groups:
        return []
    if len(groups) == 1:
        return groups[0][:want]
    share = max(1, want // len(groups))
    chosen: list[dict[str, Any]] = []
    for group in groups:
        chosen.extend(group[:share])
    leftover = want - len(chosen)
    for group in groups:
        if leftover <= 0:
            break
        extra = group[share:]
        chosen.extend(extra[:leftover])
        leftover -= min(leftover, len(extra))
    return chosen[:want]


def _fill_page_text(pages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    filled: list[dict[str, Any]] = []
    for page in pages:
        url = str(page.get("url") or "").strip()
        text = " ".join(str(page.get("text") or page.get("description") or "").split())
        if (
            url
            and len(text) < 40
            and not is_blocked_url(url)
            and not is_linkedin_person_url(url)
            and not is_linkedin_company_url(url)
        ):
            try:
                text = fetch_website_text(url, max_chars=1800)
            except AppError:
                text = ""
        if len(text) < 40:
            continue
        filled.append({**page, "text": text[:1800], "description": text[:400]})
    return filled


def _research_companies(
    companies: list[str],
    place: str,
) -> dict[str, list[dict[str, str]]]:
    """Read a small public evidence packet for candidate companies before scoring."""
    evidence: dict[str, list[dict[str, str]]] = {}
    for company in companies[:8]:
        query = " ".join(part for part in (company, place) if part).strip()
        if not query:
            continue
        pages = read_public_pages([query], max_results_per=2)
        packets: list[dict[str, str]] = []
        for page in pages[:2]:
            url = str(page.get("url") or "").strip()
            text = " ".join(str(page.get("text") or page.get("description") or "").split())
            if not url or len(text) < 40:
                continue
            packets.append(
                {
                    "title": str(page.get("title") or url)[:240],
                    "url": url[:500],
                    "excerpt": text[:500],
                }
            )
        evidence[company] = packets
    return evidence


def _best_score(leads: list[Lead]) -> float | None:
    scores = [float(lead.fit_score) for lead in leads if lead.fit_score is not None]
    return max(scores) if scores else None


def _save_candidates(
    db: Session,
    user_id: str,
    run: SearchRun,
    candidates: list[dict[str, Any]],
    excluded_urls: set[str],
    seen_urls: set[str],
    seen_people: set[str],
    saved_leads: list[Lead],
    max_items: int,
) -> None:
    for item in candidates:
        if len(saved_leads) >= max_items:
            break
        url = _normalize(item.get("url") or "")
        person_key = f"{_normalize(item['name'])}|{_normalize(item['company'])}"
        if url and (url in excluded_urls or url in seen_urls):
            continue
        if person_key in seen_people:
            continue
        if url:
            seen_urls.add(url)
        seen_people.add(person_key)
        company = _get_or_create_company(db, user_id, item["company"])
        lead = Lead(
            run_id=run.id,
            company_id=company.id,
            name=item["name"][:120],
            role=item["role"][:150],
            linkedin_url=item["url"][:500],
        )
        db.add(lead)
        db.flush()
        saved_leads.append(lead)


def _pages_from_google(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    pages: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in results:
        url = str(item.get("url") or "").strip()
        identity = url.split("?")[0].rstrip("/").lower()
        if (
            not url
            or identity in seen
            or is_blocked_url(url)
            or is_linkedin_person_url(url)
            or is_linkedin_company_url(url)
        ):
            continue
        seen.add(identity)
        pages.append(
            {
                "title": str(item.get("title") or url),
                "url": url,
                "description": str(item.get("description") or ""),
                "text": str(item.get("description") or ""),
            }
        )
    return _fill_page_text(pages)


def run_lead_search(ctx: JobContext) -> dict[str, Any]:
    run_id = str(ctx.payload["run_id"])
    profile_id = str(ctx.payload["profile_id"])
    user_id = str(ctx.payload["user_id"])
    max_items = int(ctx.payload.get("max_items", 20))

    db = ctx._db
    run = db.get(SearchRun, run_id)
    profile = db.get(CustomerProfile, profile_id)
    if run is None or profile is None:
        raise ValueError("SearchRun or CustomerProfile not found")

    run.status = "running"
    db.commit()

    try:
        ctx.update_progress(15, "planning_search")
        language = (run.search_language or "en").strip().lower()
        plan = call_deepseek_json(
            "Plan a buyer search. Return JSON with keys: "
            "searchQuery (role + customer organization + country, e.g. 'school principal Ethiopia'), "
            "job_titles (max 5 short titles), locations (full country names), "
            "and queries (directory, news, and website searches for buyer people). "
            "Search for customer people and customer organizations only. "
            "searchQuery must include the customer organization type. "
            "Do not include the seller product, software, system, platform, or competitor words. "
            "Use the country as the place, not a small city. "
            "Use the search language when it is am or en.",
            f"Company: {profile.company_name}\nProduct: {profile.product_description}\n"
            f"Summary: {profile.summary}\nValue: {profile.value_proposition}\n"
            f"Industry: {profile.industry}\nLocation: {profile.location}\n"
            f"Search place: {_search_place(profile)}\n"
            f"Target roles: {profile.target_roles}\nPain points: {profile.pain_points}\n"
            f"Search language: {language}",
        )
        planned_locations = [str(item).strip() for item in (plan.get("locations") or []) if str(item).strip()]
        saved_location = profile.location
        if not _search_place(profile) and planned_locations:
            profile.location = planned_locations[0][:150]
        job_titles = _short_titles(profile, [str(t) for t in plan.get("job_titles", [])])
        people_query = _people_search_query(profile, job_titles, str(plan.get("searchQuery") or ""))
        planned_public = [str(q) for q in (plan.get("queries") or plan.get("google_queries") or [])]
        public_queries = _public_queries(profile, job_titles, planned_public)
        company_queries = _company_search_queries(profile)
        company_query = company_queries[0]
        db.add(
            UsageLog(
                user_id=user_id,
                provider="ai",
                operation="search_plan",
                items_pulled=len(public_queries),
            )
        )

        ctx.update_progress(40, "discovering_leads")
        locations = _locations(profile)
        search_errors: list[AppError] = []
        error_lock = Lock()

        def _collect(fn: Any, *args: Any, **kwargs: Any) -> list[dict[str, Any]]:
            try:
                result = fn(*args, **kwargs)
                return result if isinstance(result, list) else []
            except AppError as exc:
                with error_lock:
                    search_errors.append(exc)
                return []

        def _people_job() -> list[dict[str, Any]]:
            return _collect(
                search_people_apify,
                [people_query],
                max_items=max_items,
                current_job_titles=job_titles,
                locations=locations,
            )

        def _company_job() -> list[dict[str, Any]]:
            found: list[dict[str, Any]] = []
            seen_urls: set[str] = set()
            per_query = max(3, min(10, max_items) // max(1, len(company_queries)))
            for query in company_queries:
                for item in _collect(
                    search_companies_apify,
                    query,
                    max_items=per_query,
                    locations=locations,
                ):
                    url = str(item.get("url") or "").rstrip("/").lower()
                    if url and url in seen_urls:
                        continue
                    if url:
                        seen_urls.add(url)
                    found.append(item)
            return found

        with ThreadPoolExecutor(max_workers=3) as pool:
            people_future = pool.submit(_people_job)
            public_future = pool.submit(_collect, read_public_pages, public_queries)
            company_future = pool.submit(_company_job)
            people_items = people_future.result()
            public_pages = public_future.result()
            company_items = company_future.result()

        if not people_items:
            people_items = _collect(
                _people_from_google,
                _linkedin_google_queries(profile, job_titles, people_query),
                max_items,
            )

        if public_pages:
            public_pages = _fill_page_text(public_pages)
        google_items: list[dict[str, Any]] = []
        public_people = extract_people_from_pages(public_pages, profile) if public_pages else []
        if not public_people:
            google_items = _collect(search_google_apify, public_queries, max_items=max_items)
            if not public_pages:
                public_pages = _pages_from_google(google_items)
                public_people = extract_people_from_pages(public_pages, profile) if public_pages else []
            if google_items:
                public_people.extend(extract_public_people(google_items, profile))

        if not people_items and not public_pages and not company_items and search_errors:
            raise search_errors[0]
        db.add(
            UsageLog(
                user_id=user_id,
                provider="apify",
                operation="people_search",
                items_pulled=len(people_items) + len(public_pages) + len(company_items),
            )
        )

        ctx.update_progress(70, "keeping_matching_buyers")
        candidates = _share_sources(
            _accepted(people_items, profile),
            _accepted(company_items, profile),
            _accepted(public_people, profile),
            max_items,
        )

        ctx.update_progress(80, "deduplicating_and_saving")
        excluded_urls = get_excluded_urls(db, user_id, profile_id, run.id)
        seen_urls: set[str] = set()
        seen_people: set[str] = set()
        saved_leads: list[Lead] = []
        _save_candidates(
            db,
            user_id,
            run,
            candidates,
            excluded_urls,
            seen_urls,
            seen_people,
            saved_leads,
            max_items,
        )

        company_evidence: dict[str, list[dict[str, str]]] = {}
        if saved_leads:
            ctx.update_progress(85, "checking_company_evidence")
            company_names = []
            for lead in saved_leads:
                company = db.get(Company, lead.company_id)
                if company and company.name not in company_names:
                    company_names.append(company.name)
            company_evidence = _research_companies(company_names, _search_place(profile))
            db.add(
                UsageLog(
                    user_id=user_id,
                    provider="apify",
                    operation="company_research",
                    items_pulled=sum(len(items) for items in company_evidence.values()),
                )
            )
            ctx.update_progress(90, "scoring_leads")
            score_leads_in_batches(db, user_id, profile, saved_leads, company_evidence)

            best = _best_score(saved_leads)
            if best is not None and best < 70:
                ctx.update_progress(93, "wider_search")
                wider_role = job_titles[1] if len(job_titles) > 1 else (job_titles[0] if job_titles else "manager")
                wider_query = " ".join(
                    part for part in (wider_role, _buyer_words(profile), _search_place(profile)) if part
                )
                wider_people = _collect(
                    search_people_apify,
                    [wider_query],
                    max_items=max_items,
                    current_job_titles=job_titles,
                    locations=locations,
                )
                if not wider_people:
                    wider_people = _collect(
                        _people_from_google,
                        [f"site:linkedin.com/in {wider_query}"],
                        max_items,
                    )
                wider_candidates = _accepted(wider_people, profile)
                before = len(saved_leads)
                _save_candidates(
                    db,
                    user_id,
                    run,
                    wider_candidates,
                    excluded_urls,
                    seen_urls,
                    seen_people,
                    saved_leads,
                    max_items + 10,
                )
                new_leads = saved_leads[before:]
                if new_leads:
                    score_leads_in_batches(db, user_id, profile, new_leads, company_evidence)
                saved_leads.sort(key=lambda lead: float(lead.fit_score or 0), reverse=True)
                extras = saved_leads[max_items:]
                saved_leads = saved_leads[:max_items]
                extra_ids = [lead.id for lead in extras]
                if extra_ids:
                    db.query(LeadEvidence).filter(LeadEvidence.lead_id.in_(extra_ids)).delete(
                        synchronize_session=False
                    )
                    for lead in extras:
                        db.delete(lead)

        profile.location = saved_location
        run.status = "succeeded"
        db.commit()
        return {"run_id": run.id, "leads_saved": len(saved_leads)}
    except Exception:
        db.rollback()
        run = db.get(SearchRun, run_id)
        if run is not None:
            run.status = "failed"
            db.commit()
        raise


job_runner.register("lead_search", run_lead_search)
