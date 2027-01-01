from typing import Any

from sqlalchemy.orm import Session

from app.connectors.deepseek import call_deepseek_json
from app.models.customer_profile import CustomerProfile
from app.models.search import Company, Lead, LeadEvidence, UsageLog

FACTOR_KEYS = ("role_fit", "company_fit", "pain_match", "seniority", "reachability")
BATCH_SIZE = 10


def _clamp_factors(raw: dict[str, Any]) -> dict[str, int]:
    return {
        key: max(0, min(20, int(raw.get(key, 0) or 0)))
        for key in FACTOR_KEYS
    }


def _filter_claims(raw_claims: Any) -> list[dict[str, str]]:
    if not isinstance(raw_claims, list):
        return []
    valid: list[dict[str, str]] = []
    for item in raw_claims:
        if not isinstance(item, dict):
            continue
        claim = str(item.get("claim", "")).strip()
        source_url = str(item.get("source_url", "")).strip()
        if claim and source_url.startswith(("http://", "https://")):
            valid.append({"claim": claim, "source_url": source_url})
    return valid


def score_leads_in_batches(
    db: Session,
    user_id: str,
    profile: CustomerProfile,
    leads: list[Lead],
    company_evidence: dict[str, list[dict[str, str]]] | None = None,
) -> None:
    """Score leads in batches of 10 using 5 capped factors and save LeadEvidence."""
    evidence = company_evidence or {}
    for start in range(0, len(leads), BATCH_SIZE):
        batch = leads[start : start + BATCH_SIZE]
        company_ids = {lead.company_id for lead in batch}
        companies = {
            company.id: company.name
            for company in db.query(Company).filter(Company.id.in_(company_ids))
        } if batch else {}
        lead_inputs = [
            {
                "lead_id": lead.id,
                "name": lead.name,
                "role": lead.role,
                "company": companies.get(lead.company_id, ""),
                "linkedin_url": lead.linkedin_url,
                "company_evidence": evidence.get(companies.get(lead.company_id, ""), [])[:2],
            }
            for lead in batch
        ]
        response = call_deepseek_json(
            "Score each lead against the customer profile. Return JSON with key 'scores' "
            "(a list of objects with: lead_id, factors {role_fit, company_fit, pain_match, "
            "seniority, reachability} each 0-20, reason, claims [{claim, source_url}], "
            "unknowns [strings]). Only include claims backed by a real source_url. "
            "Use the company evidence when it is present. Do not treat missing public "
            "information as proof that the company lacks a system. "
            "Give a low score to software vendors, articles, and people who are not the target buyer.",
            f"Seller: {profile.company_name}\nProduct: {profile.product_description}\n"
            f"Summary: {profile.summary}\nValue: {profile.value_proposition}\n"
            f"Industry: {profile.industry}\nLocation: {profile.location}\n"
            f"Target roles: {profile.target_roles}\nPain points: {profile.pain_points}\n"
            f"Leads: {lead_inputs}",
        )
        db.add(
            UsageLog(
                user_id=user_id,
                provider="ai",
                operation="lead_scoring",
                items_pulled=len(batch),
            )
        )

        by_id = {
            str(item.get("lead_id", "")): item
            for item in response.get("scores", [])
            if isinstance(item, dict)
        }
        for lead in batch:
            data = by_id.get(lead.id)
            if not data:
                continue
            factors = _clamp_factors(data.get("factors", {}))
            total_score = sum(factors.values())
            lead.fit_score = total_score
            lead.fit_reason = str(data.get("reason", "")).strip() or None

            evidence = LeadEvidence(
                lead_id=lead.id,
                factors=factors,
                claims=_filter_claims(data.get("claims")),
                unknowns=[str(u) for u in data.get("unknowns", []) if str(u).strip()],
            )
            db.add(evidence)