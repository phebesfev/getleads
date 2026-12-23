from typing import Any

from sqlalchemy.orm import Session

from app.connectors.deepseek import call_deepseek_json
from app.models.customer_profile import CustomerProfile
from app.models.search import Lead, LeadEvidence, UsageLog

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
) -> None:
    """Score leads in batches of 10 using 5 capped factors and save LeadEvidence."""
    for start in range(0, len(leads), BATCH_SIZE):
        batch = leads[start : start + BATCH_SIZE]
        lead_inputs = [
            {
                "lead_id": lead.id,
                "name": lead.name,
                "role": lead.role,
                "linkedin_url": lead.linkedin_url,
            }
            for lead in batch
        ]
        response = call_deepseek_json(
            "Score each lead against the customer profile. Return JSON with key 'scores' "
            "(a list of objects with: lead_id, factors {role_fit, company_fit, pain_match, "
            "seniority, reachability} each 0-20, reason, claims [{claim, source_url}], "
            "unknowns [strings]). Only include claims backed by a real source_url.",
            f"Profile: {profile.company_name} | {profile.product_description} | "
            f"Target roles: {profile.target_roles}\nLeads: {lead_inputs}",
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
            data = by_id.get(lead.id, {})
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