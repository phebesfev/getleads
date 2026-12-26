from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError, NotFoundError
from app.core.security import get_current_user
from app.models.customer_profile import CustomerProfile
from app.models.outreach import Contact, Message
from app.models.search import Lead, SearchRun
from app.models.user import User
from app.repositories.base import BaseRepository
from app.schemas.outreach import (
    ContactCreate,
    ContactRead,
    ContactUpdate,
    MessageDraftRequest,
    MessageRead,
    MessageUpdate,
)
from app.services.message_drafter import draft_outreach_message

router = APIRouter(prefix="/contacts", tags=["contacts"])


def _reset_message_approvals(db: Session, contact_id: str) -> None:
    msgs = db.scalars(
        select(Message).where(Message.contact_id == contact_id, Message.status == "draft")
    )
    for msg in msgs:
        msg.is_approved = False
        msg.approved_at = None
        msg.approved_version = None


@router.post("", response_model=ContactRead, status_code=status.HTTP_201_CREATED)
def create_contact(
    body: ContactCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Contact:
    lead = db.scalar(
        select(Lead)
        .join(SearchRun, Lead.run_id == SearchRun.id)
        .where(Lead.id == body.lead_id, SearchRun.user_id == current_user.id)
    )
    if lead is None:
        raise NotFoundError(f"Lead '{body.lead_id}' not found")

    existing = db.scalar(select(Contact).where(Contact.lead_id == lead.id))
    if existing is not None:
        raise AppError("conflict", "Contact already exists for this lead", status_code=409)

    contact = Contact(
        user_id=current_user.id,
        lead_id=lead.id,
        contact_address=body.contact_address.strip(),
        channel=body.channel,
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


@router.get("", response_model=list[ContactRead])
def list_contacts(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Contact]:
    repo = BaseRepository(db, Contact, current_user.id)
    return repo.list_all(limit=limit, offset=offset)


@router.patch("/{contact_id}", response_model=ContactRead)
def update_contact(
    contact_id: str,
    body: ContactUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Contact:
    repo = BaseRepository(db, Contact, current_user.id)
    contact = repo.get_by_id(contact_id)
    if contact is None:
        raise NotFoundError(f"Contact '{contact_id}' not found")

    if body.contact_address is not None and body.contact_address.strip() != contact.contact_address:
        contact.contact_address = body.contact_address.strip()
        _reset_message_approvals(db, contact.id)
    if body.channel is not None:
        contact.channel = body.channel

    db.commit()
    db.refresh(contact)
    return contact


@router.post("/{contact_id}/draft", response_model=MessageRead, status_code=status.HTTP_201_CREATED)
def create_draft(
    contact_id: str,
    body: MessageDraftRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Message:
    repo = BaseRepository(db, Contact, current_user.id)
    contact = repo.get_by_id(contact_id)
    if contact is None:
        raise NotFoundError(f"Contact '{contact_id}' not found")

    lead = db.get(Lead, contact.lead_id)
    run = db.get(SearchRun, lead.run_id) if lead else None
    profile = db.get(CustomerProfile, run.profile_id) if run else None
    if lead is None or profile is None:
        raise NotFoundError("Lead or profile not found")

    subject, text = draft_outreach_message(
        db, current_user.id, profile, lead, body.channel, body.language
    )
    msg = Message(
        contact_id=contact.id,
        channel=body.channel,
        language=body.language,
        subject=subject,
        body=text,
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


@router.patch("/{contact_id}/messages/{message_id}", response_model=MessageRead)
def update_message(
    contact_id: str,
    message_id: str,
    body: MessageUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Message:
    repo = BaseRepository(db, Contact, current_user.id)
    contact = repo.get_by_id(contact_id)
    if contact is None:
        raise NotFoundError(f"Contact '{contact_id}' not found")

    msg = db.scalar(
        select(Message).where(Message.id == message_id, Message.contact_id == contact.id)
    )
    if msg is None:
        raise NotFoundError(f"Message '{message_id}' not found")

    if body.subject is not None:
        msg.subject = body.subject
    if body.body is not None:
        msg.body = body.body
    msg.version += 1
    msg.is_approved = False
    msg.approved_at = None
    msg.approved_version = None
    db.commit()
    db.refresh(msg)
    return msg


@router.post("/{contact_id}/messages/{message_id}/approve", response_model=MessageRead)
def approve_message(
    contact_id: str,
    message_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Message:
    repo = BaseRepository(db, Contact, current_user.id)
    contact = repo.get_by_id(contact_id)
    if contact is None:
        raise NotFoundError(f"Contact '{contact_id}' not found")

    msg = db.scalar(
        select(Message).where(Message.id == message_id, Message.contact_id == contact.id)
    )
    if msg is None:
        raise NotFoundError(f"Message '{message_id}' not found")

    msg.is_approved = True
    msg.approved_version = msg.version
    msg.approved_at = datetime.now(UTC)
    msg.status = "approved"
    db.commit()
    db.refresh(msg)
    return msg