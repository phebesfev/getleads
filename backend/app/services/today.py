from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.outreach import Contact, Reply
from app.models.search import Lead, SearchRun
from app.models.settings import UserSettings
from app.services.reply_text import clean_reply_text
from app.schemas.today import (
    BestNextLeadItem,
    FollowUpDueItem,
    ReplyToAnswerItem,
    TodayResponse,
)


def refresh_due_statuses(db: Session, user_id: str) -> int:
    """Promote sent/waiting contacts whose follow_up_at has passed to follow_up_due."""
    user_settings = db.get(UserSettings, user_id)
    max_follow_ups = user_settings.max_follow_ups if user_settings else 3
    now = datetime.now(UTC)

    due_contacts = list(
        db.scalars(
            select(Contact).where(
                Contact.user_id == user_id,
                Contact.status.in_(("sent", "waiting")),
                Contact.follow_up_at.is_not(None),
                Contact.follow_up_at <= now,
                Contact.follow_up_count < max_follow_ups,
            )
        )
    )
    for contact in due_contacts:
        contact.status = "follow_up_due"
    if due_contacts:
        db.commit()
    return len(due_contacts)


def build_today_summary(db: Session, user_id: str) -> TodayResponse:
    refresh_due_statuses(db, user_id)

    # 1. Replies to answer
    replied_rows = db.execute(
        select(Contact, Lead.name)
        .join(Lead, Contact.lead_id == Lead.id)
        .where(Contact.user_id == user_id, Contact.status == "replied")
    ).all()
    replies_to_answer: list[ReplyToAnswerItem] = []
    for contact, lead_name in replied_rows:
        latest_reply = db.scalar(
            select(Reply)
            .where(Reply.contact_id == contact.id)
            .order_by(Reply.received_at.desc())
        )
        if latest_reply is not None:
            replies_to_answer.append(
                ReplyToAnswerItem(
                    contact_id=contact.id,
                    lead_id=contact.lead_id,
                    lead_name=lead_name,
                    contact_address=contact.contact_address,
                    reply_text=clean_reply_text(latest_reply.reply_text) or latest_reply.reply_text,
                    received_at=latest_reply.received_at,
                )
            )

    # 2. Follow-ups due
    due_rows = db.execute(
        select(Contact, Lead.name)
        .join(Lead, Contact.lead_id == Lead.id)
        .where(Contact.user_id == user_id, Contact.status == "follow_up_due")
        .order_by(Contact.follow_up_at.asc())
    ).all()
    follow_ups_due = [
        FollowUpDueItem(
            contact_id=contact.id,
            lead_id=contact.lead_id,
            lead_name=lead_name,
            contact_address=contact.contact_address,
            follow_up_at=contact.follow_up_at,
            follow_up_count=contact.follow_up_count,
        )
        for contact, lead_name in due_rows
    ]

    # 3. Best next uncontacted leads
    contacted_lead_ids = select(Contact.lead_id).where(Contact.user_id == user_id)
    next_leads = list(
        db.scalars(
            select(Lead)
            .join(SearchRun, Lead.run_id == SearchRun.id)
            .where(
                SearchRun.user_id == user_id,
                Lead.id.not_in(contacted_lead_ids),
            )
            .order_by(Lead.fit_score.desc().nulls_last())
            .limit(5)
        )
    )
    best_next_leads = [
        BestNextLeadItem(
            lead_id=lead.id,
            name=lead.name,
            role=lead.role,
            linkedin_url=lead.linkedin_url,
            fit_score=float(lead.fit_score) if lead.fit_score is not None else None,
            fit_reason=lead.fit_reason,
        )
        for lead in next_leads
    ]

    return TodayResponse(
        replies_to_answer=replies_to_answer,
        follow_ups_due=follow_ups_due,
        best_next_leads=best_next_leads,
    )