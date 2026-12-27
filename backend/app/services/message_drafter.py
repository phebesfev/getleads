from sqlalchemy.orm import Session

from app.connectors.gemini import call_gemini_json
from app.models.customer_profile import CustomerProfile
from app.models.search import Lead, UsageLog
from app.services.insights import get_relevant_insights

BANNED_PHRASES = ("act now", "limited time offer", "guaranteed roi", "100% free")

def _format_insights_block(db: Session, user_id: str, channel: str) -> str:
    items = get_relevant_insights(db, user_id, channel=channel, limit=5)
    if not items:
        return ""
    lines = [f"- [{item.category} / {item.outcome}] {item.observation}" for item in items]
    return "\n\nPast outreach lessons to apply:\n" + "\n".join(lines)

def draft_outreach_message(
    db: Session,
    user_id: str,
    profile: CustomerProfile,
    lead: Lead,
    channel: str,
    language: str,
) -> tuple[str, str]:
    """Generate an outreach subject and body, logging AI usage."""
    insights_block = _format_insights_block(db, user_id, channel)
    data = call_gemini_json(
        f"Write a concise, respectful {channel} outreach message in {language}. "
        "Do not invent metrics or use hype/spam phrases. "
        "Return JSON with keys: subject (string), body (string).",
        f"Sender company: {profile.company_name}\n"
        f"Value proposition: {profile.value_proposition}\n"
        f"Recipient: {lead.name} ({lead.role})\n"
        f"Fit reason: {lead.fit_reason or 'Relevant role'}"
        f"{insights_block}",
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


def draft_follow_up_message(
    db: Session,
    user_id: str,
    profile: CustomerProfile,
    lead: Lead,
    previous_subject: str,
    previous_body: str,
    follow_up_number: int,
    channel: str,
    language: str,
) -> tuple[str, str]:
    """Generate a follow-up draft based on the earlier message, logging AI usage."""
    insights_block = _format_insights_block(db, user_id, channel)
    data = call_gemini_json(
        f"Write a brief, polite follow-up #{follow_up_number} {channel} message in {language} "
        "referencing the earlier outreach without being pushy. "
        "Do not invent metrics or use hype/spam phrases. "
        "Return JSON with keys: subject (string), body (string).",
        f"Sender company: {profile.company_name}\n"
        f"Recipient: {lead.name} ({lead.role})\n"
        f"Earlier subject: {previous_subject}\n"
        f"Earlier body: {previous_body}"
        f"{insights_block}",
    )
    db.add(
        UsageLog(
            user_id=user_id,
            provider="ai",
            operation="follow_up_draft",
            items_pulled=1,
        )
    )

    subject = str(data.get("subject", "")).strip()[:255] or f"Re: {previous_subject}"[:255]
    body = str(data.get("body", "")).strip()
    lowered = body.lower()
    for phrase in BANNED_PHRASES:
        if phrase in lowered:
            body = body.replace(phrase, "").strip()
    return subject, body