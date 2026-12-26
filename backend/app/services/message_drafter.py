from sqlalchemy.orm import Session

from app.connectors.gemini import call_gemini_json
from app.models.customer_profile import CustomerProfile
from app.models.search import Lead, UsageLog

BANNED_PHRASES = ("act now", "limited time offer", "guaranteed roi", "100% free")


def draft_outreach_message(
    db: Session,
    user_id: str,
    profile: CustomerProfile,
    lead: Lead,
    channel: str,
    language: str,
) -> tuple[str, str]:
    """Generate an outreach subject and body, logging AI usage."""
    data = call_gemini_json(
        f"Write a concise, respectful {channel} outreach message in {language}. "
        "Do not invent metrics or use hype/spam phrases. "
        "Return JSON with keys: subject (string), body (string).",
        f"Sender company: {profile.company_name}\n"
        f"Value proposition: {profile.value_proposition}\n"
        f"Recipient: {lead.name} ({lead.role})\n"
        f"Fit reason: {lead.fit_reason or 'Relevant role'}",
    )
    db.add(
        UsageLog(
            user_id=user_id,
            provider="ai",
            operation="message_draft",
            items_pulled=1,
        )
    )

    subject = str(data.get("subject", "")).strip()[:255]
    body = str(data.get("body", "")).strip()
    lowered = body.lower()
    for phrase in BANNED_PHRASES:
        if phrase in lowered:
            body = body.replace(phrase, "").strip()
    return subject, body