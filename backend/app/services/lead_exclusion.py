from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.search import DoNotContact, Lead, SearchRun


def normalize_identifier(value: str) -> str:
    return value.strip().lower().rstrip("/")


def get_excluded_urls(
    db: Session,
    user_id: str,
    profile_id: str,
    current_run_id: str,
) -> set[str]:
    """Return normalized URLs/addresses from do_not_contact and earlier runs for this profile."""
    excluded: set[str] = set()

    dnc_rows = db.scalars(
        select(DoNotContact.contact_address).where(DoNotContact.user_id == user_id)
    )
    for addr in dnc_rows:
        norm = normalize_identifier(addr)
        if norm:
            excluded.add(norm)

    earlier_leads = db.scalars(
        select(Lead.linkedin_url)
        .join(SearchRun, Lead.run_id == SearchRun.id)
        .where(
            SearchRun.user_id == user_id,
            SearchRun.profile_id == profile_id,
            SearchRun.id != current_run_id,
        )
    )
    for url in earlier_leads:
        norm = normalize_identifier(url)
        if norm:
            excluded.add(norm)

    return excluded