from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.apify import search_people_apify
from app.connectors.deepseek import call_deepseek_json
from app.models.customer_profile import CustomerProfile
from app.models.search import Company, Lead, SearchRun, UsageLog
from app.services.job_runner import JobContext, job_runner
from app.services.lead_exclusion import get_excluded_urls
from app.services.lead_scoring import score_leads_in_batches


def _normalize(value: str) -> str:
    return value.strip().lower().rstrip("/")


def _get_or_create_company(db: Session, user_id: str, name: str, website: str = "") -> Company:
    norm = _normalize(name) or "unknown"
    existing = db.scalar(
        select(Company).where(Company.user_id == user_id, Company.name_normalized == norm)
    )
    if existing is not None:
        return existing
    company = Company(
        user_id=user_id,
        name=name.strip() or "Unknown",
        website=website,
        name_normalized=norm,
    )
    db.add(company)
    db.flush()
    return company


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
        ctx.update_progress(20, "planning_search")
        plan = call_deepseek_json(
            "Generate 2-3 concise Google/LinkedIn search queries to find target buyers. "
            "Return JSON with key: queries (list of strings).",
            f"Company: {profile.company_name}\nProduct: {profile.product_description}\n"
            f"Industry: {profile.industry}\nLocation: {profile.location}\n"
            f"Target roles: {profile.target_roles}\n"
            f"Target industries: {profile.target_industries}\n"
            f"Target geographies: {profile.target_geographies}\n"
            f"Company size: {profile.company_size or ''}\n"
            f"Extra criteria: {profile.extra_criteria or ''}",
        )
        queries = [str(q) for q in plan.get("queries", [])][:3] or [
            f"site:linkedin.com/in {r}" for r in profile.target_roles[:2]
        ]
        db.add(
            UsageLog(
                user_id=user_id,
                provider="ai",
                operation="search_plan",
                items_pulled=len(queries),
            )
        )

        ctx.update_progress(50, "discovering_leads")
        keyword_parts = [
            *profile.target_industries,
            *( [profile.extra_criteria] if profile.extra_criteria else [] ),
        ]
        raw_items = search_people_apify(
            keyword_parts,
            max_items=max_items,
            current_job_titles=profile.target_roles or None,
            locations=profile.target_geographies or None,
            company_size=profile.company_size,
        )
        db.add(
            UsageLog(
                user_id=user_id,
                provider="apify",
                operation="people_search",
                items_pulled=len(raw_items),
            )
        )

        ctx.update_progress(80, "deduplicating_and_saving")
        excluded_urls = get_excluded_urls(db, user_id, profile_id, run.id)
        seen_urls: set[str] = set()
        saved_leads: list[Lead] = []
        for item in raw_items:
            url = _normalize(str(item.get("url") or item.get("linkedin_url") or ""))
            if url and (url in excluded_urls or url in seen_urls):
                continue
            if url:
                seen_urls.add(url)

            company_name = str(item.get("company") or "Unknown")
            company = _get_or_create_company(db, user_id, company_name)
            lead = Lead(
                run_id=run.id,
                company_id=company.id,
                name=str(item.get("name") or item.get("title") or "Unknown")[:120],
                role=str(item.get("role") or "")[:150],
                linkedin_url=str(item.get("url") or item.get("linkedin_url") or "")[:500],
            )
            db.add(lead)
            db.flush()
            saved_leads.append(lead)

        if saved_leads:
            ctx.update_progress(90, "scoring_leads")
            score_leads_in_batches(db, user_id, profile, saved_leads)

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
