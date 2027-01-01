import email
import imaplib
from datetime import UTC, datetime
from email.message import Message as EmailMsg
from email.utils import parsedate_to_datetime, parseaddr
from typing import TypedDict

from app.core.errors import AppError
from app.services.reply_text import clean_reply_text


class ImapReplyItem(TypedDict):
    from_email: str
    message_id: str
    body: str
    raw_body: str
    subject: str
    in_reply_to: str
    references: str
    received_at: datetime | None


def _extract_plain_text(msg: EmailMsg) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain" and not part.get("Content-Disposition"):
                payload = part.get_payload(decode=True)
                if isinstance(payload, bytes):
                    return payload.decode("utf-8", errors="replace").strip()
    else:
        payload = msg.get_payload(decode=True)
        if isinstance(payload, bytes):
            return payload.decode("utf-8", errors="replace").strip()
    return ""


def _message_date(msg: EmailMsg) -> datetime | None:
    raw = str(msg.get("Date") or "").strip()
    if not raw:
        return None
    try:
        value = parsedate_to_datetime(raw)
    except (TypeError, ValueError, IndexError):
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


def fetch_recent_replies_imap(
    *,
    host: str,
    username: str,
    password: str,
    port: int = 993,
    limit: int = 20,
) -> list[ImapReplyItem]:
    """Fetch recent inbox emails over IMAP SSL."""
    if not host or not username or not password:
        raise AppError("mailbox_not_configured", "IMAP credentials are incomplete", status_code=400)

    clean_password = password.replace(" ", "").strip()
    items: list[ImapReplyItem] = []
    try:
        with imaplib.IMAP4_SSL(host, port, timeout=20) as client:
            client.login(username, clean_password)
            client.select("INBOX", readonly=True)
            status_code, data = client.search(None, "ALL")
            if status_code != "OK" or not data or not data[0]:
                return []

            msg_ids = data[0].split()[-limit:]
            for msg_id in msg_ids:
                res_status, msg_data = client.fetch(msg_id, "(RFC822)")
                if res_status != "OK" or not msg_data or not isinstance(msg_data[0], tuple):
                    continue
                raw_bytes = msg_data[0][1]
                parsed = email.message_from_bytes(raw_bytes)
                _, from_email = parseaddr(parsed.get("From", ""))
                external_id = parsed.get("Message-ID", "").strip()
                raw_body = _extract_plain_text(parsed)
                body = clean_reply_text(raw_body)
                if from_email and body:
                    items.append(
                        {
                            "from_email": from_email.lower(),
                            "message_id": external_id,
                            "body": body,
                            "raw_body": raw_body,
                            "subject": str(parsed.get("Subject") or "").strip(),
                            "in_reply_to": str(parsed.get("In-Reply-To") or "").strip(),
                            "references": str(parsed.get("References") or "").strip(),
                            "received_at": _message_date(parsed),
                        }
                    )
    except (OSError, imaplib.IMAP4.error) as exc:
        raise AppError("imap_sync_failed", f"IMAP sync failed: {exc}", status_code=502) from exc

    return items
