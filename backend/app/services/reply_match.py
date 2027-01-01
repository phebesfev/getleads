from datetime import UTC, datetime
from typing import Any

from app.models.outreach import Message


def normalize_subject(value: str) -> str:
    text = " ".join((value or "").split()).lower()
    while True:
        for prefix in ("re:", "fw:", "fwd:"):
            if text.startswith(prefix):
                text = text[len(prefix) :].strip()
                break
        else:
            return text


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


def reply_belongs_to_conversation(item: dict[str, Any], sent_messages: list[Message]) -> bool:
    """Keep a reply only when it answers a message we already sent to this contact."""
    if not sent_messages:
        return False

    refs = f"{item.get('in_reply_to') or ''} {item.get('references') or ''}"
    sent_ids = [msg.outbound_message_id for msg in sent_messages if msg.outbound_message_id]
    if sent_ids and any(message_id in refs for message_id in sent_ids):
        return True

    reply_subject = normalize_subject(str(item.get("subject") or ""))
    sent_subjects = {normalize_subject(msg.subject) for msg in sent_messages if msg.subject}
    reply_at = item.get("received_at")
    sent_times = [msg.sent_at for msg in sent_messages if msg.sent_at]
    earliest = min(sent_times) if sent_times else None
    after_send = earliest is None or reply_at is None or _aware(reply_at) >= _aware(earliest)

    if reply_subject and reply_subject in sent_subjects and after_send:
        return True

    raw = " ".join(str(item.get("raw_body") or item.get("body") or "").split()).lower()
    if not raw or not after_send:
        return False
    for msg in sent_messages:
        snippet = " ".join((msg.body or "").split()).lower()[:90]
        if len(snippet) >= 40 and snippet in raw:
            return True
    return False
