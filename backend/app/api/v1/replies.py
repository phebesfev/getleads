from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.connectors.imap import fetch_recent_replies_imap
from app.core.crypto import decrypt_secret
from app.core.database import get_db
from app.core.errors import AppError, NotFoundError
from app.core.security import get_current_user
from app.models.outreach import Contact, Message, Reply
from app.models.search import DoNotContact
from app.models.settings import UserSettings
from app.models.user import User
from app.repositories.base import BaseRepository
from app.schemas.outreach import (
    ReplyClassifySuggestion,
    ReplyConfirmRequest,
    ReplyCreate,
    ReplyRead,
    ReplySyncResult,
)
from app.services.reply_classifier import suggest_reply_outcome
from app.services.reply_match import reply_belongs_to_conversation
from app.services.reply_text import clean_reply_text

router = APIRouter(prefix="/replies", tags=["replies"])


def _record_reply(
    db: Session,
    contact: Contact,
    *,
    reply_text: str,
    channel: str,
    asks_to_stop: bool = False,
    external_message_id: str | None = None,
) -> Reply:
    reply = Reply(
        contact_id=contact.id,
        reply_text=clean_reply_text(reply_text) or reply_text.strip(),
        channel=channel,
        asks_to_stop=asks_to_stop,
        external_message_id=external_message_id,
    )
    db.add(reply)
    # BR-03: a recorded reply cancels pending follow-ups
    contact.status = "replied"
    contact.follow_up_at = None
    return reply


@router.post("", response_model=ReplyRead, status_code=status.HTTP_201_CREATED)
def create_reply(
    body: ReplyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Reply:
    repo = BaseRepository(db, Contact, current_user.id)
    contact = repo.get_by_id(body.contact_id)
    if contact is None:
        raise NotFoundError(f"Contact '{body.contact_id}' not found")

    reply = _record_reply(
        db,
        contact,
        reply_text=body.reply_text,
        channel=body.channel,
        asks_to_stop=body.asks_to_stop,
    )
    db.commit()
    db.refresh(reply)
    return reply


@router.get("", response_model=list[ReplyRead])
def list_replies(
    contact_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Reply]:
    stmt = (
        select(Reply)
        .join(Contact, Reply.contact_id == Contact.id)
        .where(Contact.user_id == current_user.id)
        .order_by(Reply.received_at.desc())
        .offset(offset)
        .limit(limit)
    )
    if contact_id is not None:
        stmt = stmt.where(Reply.contact_id == contact_id)
    replies = list(db.scalars(stmt))
    for reply in replies:
        reply.reply_text = clean_reply_text(reply.reply_text) or reply.reply_text
    return replies


@router.post("/sync", response_model=ReplySyncResult)
def sync_replies(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReplySyncResult:
    user_settings = db.get(UserSettings, current_user.id)
    if user_settings is None or not user_settings.smtp_host or not user_settings.smtp_username:
        raise AppError("mailbox_not_configured", "Mailbox settings are incomplete", status_code=400)

    imap_host = user_settings.smtp_host.replace("smtp.", "imap.", 1)
    password = decrypt_secret(user_settings.smtp_password_encrypted)
    items = fetch_recent_replies_imap(
        host=imap_host,
        username=user_settings.smtp_username,
        password=password,
    )

    synced = 0
    skipped = 0
    for item in items:
        contact = db.scalar(
            select(Contact).where(
                Contact.user_id == current_user.id,
                func.lower(Contact.contact_address) == item["from_email"],
            )
        )
        if contact is None:
            continue

        sent_messages = list(
            db.scalars(
                select(Message).where(
                    Message.contact_id == contact.id,
                    Message.status == "sent",
                )
            )
        )
        if not reply_belongs_to_conversation(item, sent_messages):
            continue

        ext_id = item["message_id"] or None
        if ext_id is not None:
            exists = db.scalar(
                select(Reply).where(
                    Reply.contact_id == contact.id,
                    Reply.external_message_id == ext_id,
                )
            )
            if exists is not None:
                skipped += 1
                continue

        reply = _record_reply(
            db,
            contact,
            reply_text=clean_reply_text(item["body"]) or item["body"],
            channel="email",
            external_message_id=ext_id,
        )
        if item.get("received_at") is not None:
            reply.received_at = item["received_at"]
        synced += 1

    db.commit()
    return ReplySyncResult(synced=synced, skipped_duplicates=skipped)

def _get_owned_reply(db: Session, reply_id: str, user_id: str) -> tuple[Reply, Contact]:
    row = db.execute(
        select(Reply, Contact)
        .join(Contact, Reply.contact_id == Contact.id)
        .where(Reply.id == reply_id, Contact.user_id == user_id)
    ).first()
    if row is None:
        raise NotFoundError(f"Reply '{reply_id}' not found")
    return row[0], row[1]


@router.post("/{reply_id}/suggest", response_model=ReplyClassifySuggestion)
def suggest_reply_classification(
    reply_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReplyClassifySuggestion:
    reply, _ = _get_owned_reply(db, reply_id, current_user.id)
    outcome, reason = suggest_reply_outcome(
        db,
        current_user.id,
        clean_reply_text(reply.reply_text) or reply.reply_text,
    )
    return ReplyClassifySuggestion(suggested_outcome=outcome, reason=reason)


@router.post("/{reply_id}/confirm", response_model=ReplyRead)
def confirm_reply_classification(
    reply_id: str,
    body: ReplyConfirmRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Reply:
    reply, contact = _get_owned_reply(db, reply_id, current_user.id)
    reply.outcome = body.outcome

    if body.outcome == "unsubscribe":
        reply.asks_to_stop = True
        contact.status = "do_not_contact"
        contact.follow_up_at = None
        addr = contact.contact_address.strip().lower()
        if addr:
            exists = db.scalar(
                select(DoNotContact).where(
                    DoNotContact.user_id == current_user.id,
                    func.lower(DoNotContact.contact_address) == addr,
                )
            )
            if exists is None:
                db.add(
                    DoNotContact(
                        user_id=current_user.id,
                        contact_address=contact.contact_address.strip(),
                        reason="Unsubscribed via reply",
                    )
                )

    db.commit()
    db.refresh(reply)
    return reply