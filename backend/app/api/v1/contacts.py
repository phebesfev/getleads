import csv
import io
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.afromessage import send_sms_afromessage
from app.connectors.smtp import send_email_smtp
from app.core.crypto import decrypt_secret
from app.core.database import get_db
from app.core.errors import AppError, NotFoundError
from app.core.security import get_current_user
from app.models.customer_profile import CustomerProfile
from app.models.outreach import Contact, Message, Reply
from app.models.search import Lead, SearchRun
from app.models.settings import UserSettings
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
from app.services.message_drafter import draft_follow_up_message, draft_outreach_message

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


@router.get("/{contact_id}/messages", response_model=list[MessageRead])
def list_contact_messages(
    contact_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Message]:
    repo = BaseRepository(db, Contact, current_user.id)
    contact = repo.get_by_id(contact_id)
    if contact is None:
        raise NotFoundError(f"Contact '{contact_id}' not found")
    return list(
        db.scalars(
            select(Message)
            .where(Message.contact_id == contact.id, Message.status == "sent")
            .order_by(Message.sent_at.asc(), Message.created_at.asc())
        )
    )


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


@router.post("/{contact_id}/messages/{message_id}/send", response_model=MessageRead)
def send_message(
    contact_id: str,
    message_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Message:
    repo = BaseRepository(db, Contact, current_user.id)
    contact = repo.get_by_id(contact_id)
    if contact is None:
        raise NotFoundError(f"Contact '{contact_id}' not found")
    if not contact.contact_address:
        raise AppError("missing_address", "Contact has no email address", status_code=400)

    msg = db.scalar(
        select(Message).where(Message.id == message_id, Message.contact_id == contact.id)
    )
    if msg is None:
        raise NotFoundError(f"Message '{message_id}' not found")
    if msg.status == "sent":
        raise AppError("already_sent", "Message has already been sent", status_code=409)
    if not msg.is_approved or msg.approved_version != msg.version:
        raise AppError(
            "not_approved",
            "Message must be approved at its current version before sending (BR-01)",
            status_code=400,
        )

    user_settings = db.get(UserSettings, current_user.id)
    follow_up_days = user_settings.follow_up_days if user_settings else 5

    if msg.channel == "sms":
        try:
            send_sms_afromessage(to_phone=contact.contact_address, body=msg.body)
        except Exception:
            msg.status = "failed"
            db.commit()
            raise
    else:
        if user_settings is None or not user_settings.smtp_host or not user_settings.sender_email:
            raise AppError(
                "mailbox_not_configured", "Configure SMTP settings first", status_code=400
            )

        try:
            outbound_id = send_email_smtp(
                host=user_settings.smtp_host,
                port=user_settings.smtp_port,
                username=user_settings.smtp_username,
                password=decrypt_secret(user_settings.smtp_password_encrypted),
                use_tls=user_settings.smtp_use_tls,
                from_name=user_settings.sender_name,
                from_email=user_settings.sender_email,
                to_email=contact.contact_address,
                subject=msg.subject,
                body=msg.body,
            )
            if outbound_id:
                msg.outbound_message_id = outbound_id
        except Exception:
            msg.status = "failed"
            db.commit()
            raise

    prior_sent = db.scalar(
        select(Message).where(Message.contact_id == contact.id, Message.status == "sent")
    )
    if prior_sent is not None:
        contact.follow_up_count += 1

    now = datetime.now(UTC)
    msg.status = "sent"
    msg.sent_at = now
    contact.status = "sent"
    contact.follow_up_at = now + timedelta(days=follow_up_days)
    db.commit()
    db.refresh(msg)
    return msg


@router.post(
    "/{contact_id}/follow-up",
    response_model=MessageRead,
    status_code=status.HTTP_201_CREATED,
)
def create_follow_up_draft(
    contact_id: str,
    body: MessageDraftRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Message:
    repo = BaseRepository(db, Contact, current_user.id)
    contact = repo.get_by_id(contact_id)
    if contact is None:
        raise NotFoundError(f"Contact '{contact_id}' not found")

    has_reply = (
        contact.status == "replied"
        or db.scalar(select(Reply).where(Reply.contact_id == contact.id)) is not None
    )
    if has_reply:
        raise AppError(
            "reply_already_received",
            "Cannot draft follow-up after a reply (BR-02)",
            status_code=400,
        )

    user_settings = db.get(UserSettings, current_user.id)
    max_follow_ups = user_settings.max_follow_ups if user_settings else 3
    if contact.follow_up_count >= max_follow_ups:
        raise AppError(
            "max_follow_ups_reached",
            "Maximum follow-up limit reached (BR-02)",
            status_code=400,
        )

    previous_msg = db.scalar(
        select(Message)
        .where(Message.contact_id == contact.id, Message.status == "sent")
        .order_by(Message.sent_at.desc())
    )
    if previous_msg is None:
        raise AppError(
            "no_prior_message",
            "Send an initial message before drafting a follow-up",
            status_code=400,
        )

    lead = db.get(Lead, contact.lead_id)
    run = db.get(SearchRun, lead.run_id) if lead else None
    profile = db.get(CustomerProfile, run.profile_id) if run else None
    if lead is None or profile is None:
        raise NotFoundError("Lead or profile not found")

    subject, text = draft_follow_up_message(
        db,
        current_user.id,
        profile,
        lead,
        previous_msg.subject,
        previous_msg.body,
        contact.follow_up_count + 1,
        body.channel,
        body.language,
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



@router.get("/export")
def export_contacts_csv(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    rows = db.execute(
        select(Contact, Lead.name)
        .join(Lead, Contact.lead_id == Lead.id)
        .where(Contact.user_id == current_user.id)
        .order_by(Contact.created_at.desc())
    ).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "contact_id",
            "lead_id",
            "lead_name",
            "contact_address",
            "channel",
            "status",
            "follow_up_count",
            "follow_up_at",
            "created_at",
        ]
    )
    for contact, lead_name in rows:
        writer.writerow(
            [
                contact.id,
                contact.lead_id,
                lead_name,
                contact.contact_address,
                contact.channel,
                contact.status,
                contact.follow_up_count,
                contact.follow_up_at.isoformat() if contact.follow_up_at else "",
                contact.created_at.isoformat(),
            ]
        )

    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="contacts.csv"'},
    )