from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.outreach import Contact
from app.models.search import DoNotContact, Lead


def normalize_identifier(value: str) -> str:
    return value.strip().lower().rstrip("/")


def get_excluded_urls(
    db: Session,
    user_id: str,
    profile_id: str,
    current_run_id: str,
) -> set[str]:
    """Skip do-not-contact addresses and people already contacted."""
    excluded: set[str] = set()

    dnc_rows = db.scalars(
        select(DoNotContact.contact_address).where(DoNotContact.user_id == user_id)
    )
    for addr in dnc_rows:
        norm = normalize_identifier(addr)
        if norm:
            excluded.add(norm)

    contacted_urls = db.scalars(
        select(Lead.linkedin_url)
        .join(Contact, Contact.lead_id == Lead.id)
        .where(
            Contact.user_id == user_id,
            Contact.status != "draft",
        )
    )
    for url in contacted_urls:
        norm = normalize_identifier(url or "")
        if norm:
            excluded.add(norm)

    contacted_addresses = db.scalars(
        select(Contact.contact_address).where(
            Contact.user_id == user_id,
            Contact.status != "draft",
        )
    )
    for addr in contacted_addresses:
        norm = normalize_identifier(addr or "")
        if norm:
            excluded.add(norm)

    return excluded
