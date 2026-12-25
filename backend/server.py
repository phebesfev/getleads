"""GetLeads backend - stdlib only (no pip packages)."""

from __future__ import annotations
import hashlib
import json
import logging
import mimetypes
import os
import re
import secrets
import smtplib
import threading
import time
import imaplib
from email import message_from_string
from email.message import EmailMessage
from email.utils import formataddr, parseaddr
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from uuid import uuid4
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger("getleads")
ROOT = Path(__file__).resolve().parent
import store  # noqa: E402  - local SQLite persistence

def load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key, val = key.strip(), val.strip().strip('"').strip("'")
        os.environ.setdefault(key, val)
load_env(ROOT / ".env")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip(
    "/"
)
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
LLM_WORK_PROVIDER = os.getenv("LLM_WORK_PROVIDER", "deepseek").strip().lower()
LLM_GUIDE_PROVIDER = os.getenv("LLM_GUIDE_PROVIDER", "openai").strip().lower()
CONTACT_READY_MIN_SCORE = int(os.getenv("CONTACT_READY_MIN_SCORE", "70"))
WEAK_FIT_THRESHOLD = int(os.getenv("WEAK_FIT_THRESHOLD", str(CONTACT_READY_MIN_SCORE)))
MAX_WIDEN_ROUNDS = int(os.getenv("MAX_WIDEN_ROUNDS", "1"))
APIFY_TOKEN = os.getenv("APIFY_API_TOKEN", "")
SEARCH_ACTOR = os.getenv(
    "APIFY_LINKEDIN_SEARCH_ACTOR", "harvestapi/linkedin-profile-search"
)
COMPANY_SEARCH_ACTOR = os.getenv(
    "APIFY_LINKEDIN_COMPANY_ACTOR", "harvestapi/linkedin-company-search"
)
PROFILE_ACTOR = os.getenv(
    "APIFY_LINKEDIN_PROFILE_ACTOR", "harvestapi/linkedin-profile-scraper"
)
GOOGLE_RESEARCH_ACTOR = os.getenv(
    "APIFY_GOOGLE_RESEARCH_ACTOR", "apify/rag-web-browser"
)
SCRAPER_MODE = os.getenv("APIFY_PROFILE_SCRAPER_MODE", "Short")
DEFAULT_MAX = int(os.getenv("APIFY_DEFAULT_MAX_ITEMS", "20"))
MAX_COMPANY_RESEARCH = int(os.getenv("MAX_COMPANY_RESEARCH", "6"))
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174",
    ).split(",")
    if o.strip()
]
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
AUTH_EMAIL = os.getenv("AUTH_EMAIL", "admin@getleads.io")
AUTH_PASSWORD = os.getenv("AUTH_PASSWORD", "getleads")
AUTH_NAME = os.getenv("AUTH_NAME", "Admin")
SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT", "587") or "587")
SMTP_USER = os.getenv("SMTP_USER", "").strip()
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = (os.getenv("SMTP_FROM", "").strip() or SMTP_USER)
SMTP_TLS = os.getenv("SMTP_TLS", "1").strip().lower() not in {"0", "false", "no"}


def _resolve_frontend_dist() -> Path:
    explicit = os.getenv("FRONTEND_DIST", "").strip()
    if explicit:
        return Path(explicit)
    bundled = ROOT / "static"
    if bundled.is_dir():
        return bundled
    local_build = ROOT.parent / "frontend" / "dist"
    if local_build.is_dir():
        return local_build
    return bundled


FRONTEND_DIST = _resolve_frontend_dist()
DATA_DIR = Path(
    os.getenv("DATA_DIR")
    or os.getenv("RAILWAY_VOLUME_MOUNT_PATH")
    or str(ROOT / "data")
)
DB_PATH = Path(os.getenv("SQLITE_PATH", str(DATA_DIR / "getleads.db")))
_HEADCOUNT = {
    "1-10": ["B"],
    "11-50": ["C"],
    "51-200": ["D"],
    "201-500": ["E"],
    "501-1000": ["F"],
    "11-200": ["C", "D"],
    "51-500": ["D", "E"],
}
EVIDENCE_ONLY = """
HARD RULES - do not lie, do not assume:
- Only state facts supported by the provided source text or structured fields.
- If something is not evidenced, leave it empty / null / "" or list it under unknowns / fit_gaps.
- Never invent: company size / headcount, revenue, budget, employee counts, location details,
  phone/email, funding, tech stack, "I noticed…", or personal details.
- Typical SME bands like "11-50", "11-100", "51-200" are FORBIDDEN unless the source
  explicitly states that size (or the human already filled company_size).
- Prefer "unknown" over a plausible guess. A missing field is better than a wrong one.
""".strip()
_HEADCOUNT_MENTION_RE = re.compile(
    r"(\d+\s*[-–to]{1,3}\s*\d+|\d+\+)\s*(employees|people|staff|team members)\b"
    r"|(?:team of|staff of|employs|headcount(?:\s+of)?)\s+\d+",
    re.I,
)
_lock = threading.Lock()
_runs: dict[str, dict[str, Any]] = {}
_icp_jobs: dict[str, dict[str, Any]] = {}

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

def list_saved_icps() -> list[dict[str, Any]]:
    return store.list_saved_icps()

def get_saved_icp(icp_id: str) -> dict[str, Any] | None:
    return store.get_saved_icp(icp_id)

def save_icp(body: dict[str, Any]) -> dict[str, Any]:
    icp = body.get("icp") or {}
    if not icp.get("company_name") or not icp.get("product_description"):
        raise ValueError("company_name and product_description required")
    name = (body.get("name") or "").strip() or f"{icp.get('company_name')} ICP"
    website_url = body.get("website_url") or icp.get("website_url")
    now = _now()
    item = {
        "id": str(uuid4()),
        "name": name,
        "website_url": website_url,
        "company_summary": body.get("company_summary") or "",
        "icp_rationale": body.get("icp_rationale") or "",
        "customer_org_types": body.get("customer_org_types")
        or icp.get("customer_org_types")
        or [],
        "pain_points": body.get("pain_points") or icp.get("pain_points") or [],
        "contact_phones": body.get("contact_phones") or [],
        "icp": icp,
        "created_at": now,
        "updated_at": now,
    }
    return store.put_saved_icp(item)

def update_saved_icp(icp_id: str, body: dict[str, Any]) -> dict[str, Any] | None:
    existing = store.get_saved_icp(icp_id)
    if not existing:
        return None
    icp = body.get("icp") or existing.get("icp") or {}
    if body.get("name"):
        existing["name"] = str(body["name"]).strip()
    if "website_url" in body:
        existing["website_url"] = body.get("website_url")
    if "company_summary" in body:
        existing["company_summary"] = body.get("company_summary") or ""
    if "icp_rationale" in body:
        existing["icp_rationale"] = body.get("icp_rationale") or ""
    if "customer_org_types" in body:
        existing["customer_org_types"] = body.get("customer_org_types") or []
    if "pain_points" in body:
        existing["pain_points"] = body.get("pain_points") or []
    if "contact_phones" in body:
        existing["contact_phones"] = body.get("contact_phones") or []
    if body.get("icp"):
        existing["icp"] = icp
    existing["updated_at"] = _now()
    return store.put_saved_icp(existing)

def delete_saved_icp(icp_id: str) -> bool:
    return store.delete_saved_icp(icp_id)
KB_CATEGORIES = {
    "tone_length",
    "angle_selection",
    "personalization",
    "objection_handling",
    "channel_fit",
    "formatting",
    "content",
    "other",
}
OUTCOMES = {
    "interested",
    "objection",
    "not_now",
    "wrong_person",
    "booked",
    "no_reply",
    "other",
}

def list_knowledge(limit: int | None = None) -> list[dict[str, Any]]:
    return store.list_knowledge(limit=limit)

def get_knowledge(entry_id: str) -> dict[str, Any] | None:
    return store.get_knowledge(entry_id)

def add_knowledge(body: dict[str, Any]) -> dict[str, Any]:
    observation = (body.get("observation") or "").strip()
    if not observation:
        raise ValueError("observation is required")
    category = (body.get("category") or "other").strip().lower().replace(" ", "_")
    if category not in KB_CATEGORIES:
        category = "other"
    now = _now()
    item = {
        "id": str(uuid4()),
        "observation": observation,
        "category": category,
        "example_do": (body.get("example_do") or "").strip() or None,
        "example_dont": (body.get("example_dont") or "").strip() or None,
        "outcome": (body.get("outcome") or "").strip() or None,
        "source": (body.get("source") or "manual").strip() or "manual",
        "prospect_name": (body.get("prospect_name") or "").strip() or None,
        "prospect_title": (body.get("prospect_title") or "").strip() or None,
        "prospect_company": (body.get("prospect_company") or "").strip() or None,
        "channel": (body.get("channel") or "").strip() or None,
        "our_message": (body.get("our_message") or "").strip() or None,
        "reply_text": (body.get("reply_text") or "").strip() or None,
        "tags": [str(t).strip() for t in (body.get("tags") or []) if str(t).strip()],
        "created_at": now,
        "updated_at": now,
    }
    return store.put_knowledge(item)

def delete_knowledge(entry_id: str) -> bool:
    return store.delete_knowledge(entry_id)

def _kb_prompt_block(limit: int = 12) -> str:
    entries = list_knowledge(limit=limit)
    if not entries:
        return "No learnings yet. Prefer short, specific, human outreach."
    lines = []
    for entry in entries:
        line = f"- [{entry.get('category')}|outcome={entry.get('outcome') or 'n/a'}] {entry.get('observation')}"
        if entry.get("example_do"):
            line += f" | Do: {entry['example_do']}"
        if entry.get("example_dont"):
            line += f" | Don't: {entry['example_dont']}"
        if entry.get("our_message"):
            line += f" | First message that worked/failed: {str(entry['our_message'])[:180]}"
        lines.append(line)
    return "\n".join(lines)

def _normalize_draft_language(value: Any) -> str:
    raw = str(value or "english").strip().lower()
    if raw in {"am", "amharic", "አማርኛ"}:
        return "amharic"
    return "english"


def _outreach_language_rules(language: str) -> list[str]:
    if language == "amharic":
        return [
            "Write message and subject fully in Amharic (Ethiopic/Fidel script).",
            "Keep official person, company, and product names as given.",
            "Keep angle and checklist short and in English for the salesperson.",
            "Never use em dashes (—) or en dashes (–). Use a comma, period, or plain hyphen (-).",
        ]
    return [
        "Write message and subject in clear natural English.",
        "Never use em dashes (—) or en dashes (–). Use a comma, period, or plain hyphen (-).",
    ]


def _sanitize_outreach_text(text: str) -> str:
    """Strip typographic dashes that look stiff in cold outreach."""
    cleaned = (
        str(text or "")
        .replace("\u2014", " - ")  # em dash
        .replace("\u2013", " - ")  # en dash
        .replace("\u2212", "-")  # minus
    )
    cleaned = re.sub(r"[ \t]+\-[ \t]+", " - ", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    return cleaned.strip()


def compose_outreach(body: dict[str, Any]) -> dict[str, Any]:
    prospect = body.get("prospect") or {}
    icp = body.get("icp") or {}
    channel = (
        (body.get("channel") or prospect.get("recommended_channel") or "linkedin")
        .strip()
        .lower()
    )
    if channel not in ("linkedin", "email", "phone", "sms"):
        channel = "linkedin"
    language = _normalize_draft_language(
        body.get("language") or body.get("draft_language")
    )
    notes = (body.get("notes") or "").strip()
    existing = (body.get("existing_message") or "").strip()
    kb = _kb_prompt_block()
    prompt = {
        "channel": channel,
        "language": language,
        "product": {
            "company_name": icp.get("company_name"),
            "product_description": icp.get("product_description"),
            "pain_points": icp.get("pain_points") or [],
        },
        "prospect": {
            "name": prospect.get("name"),
            "title": prospect.get("title"),
            "company": prospect.get("company"),
            "location": prospect.get("location"),
            "fit_reason": prospect.get("fit_reason"),
            "talking_points": prospect.get("talking_points") or [],
            "opener": prospect.get("opener"),
            "sales_strategy": prospect.get("sales_strategy") or {},
            "recommended_channel": prospect.get("recommended_channel"),
        },
        "writer_notes": notes or None,
        "existing_draft": existing or None,
        "knowledge_base": kb,
        "rules": [
            EVIDENCE_ONLY,
            "Write for a human to copy-paste. Do not invent facts about the prospect.",
            "Use knowledge_base learnings heavily when present.",
            "LinkedIn: 40-80 words, one concrete hook, soft ask.",
            "Email: short subject + 60-110 word body, one CTA.",
            "Phone/SMS: 20-40 second script or 1-2 short SMS lines.",
            "No hype, no fake familiarity, no multi-paragraph pitches.",
            "Ban: 'I noticed', invented headcount/revenue, assumed company size, fake personal details.",
            "If a detail is unknown, write around the role/org type without inventing numbers.",
            *_outreach_language_rules(language),
        ],
    }
    raw = openai_guide_chat(
        [
            {
                "role": "system",
                "content": (
                    "You write cold outreach for sales reps. Never invent facts. "
                    "Never use em dashes or en dashes. "
                    "Return ONLY JSON with keys: "
                    "channel, subject (string|null), message, angle, checklist (array of short strings)."
                ),
            },
            {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)},
        ],
        temperature=0.35,
    )
    data = extract_json(raw)
    if not isinstance(data, dict):
        raise ValueError("Compose failed: invalid model response")
    message = _sanitize_outreach_text((data.get("message") or "").strip())
    if not message:
        message = _sanitize_outreach_text(
            (prospect.get("opener") or "").strip()
            or "Hi - quick note about something relevant to your role."
        )
    subject = None
    if channel == "email":
        subject = _sanitize_outreach_text((data.get("subject") or "").strip()) or None
    return {
        "channel": data.get("channel") or channel,
        "language": language,
        "subject": subject,
        "message": message,
        "angle": _sanitize_outreach_text((data.get("angle") or "").strip()) or None,
        "checklist": [
            _sanitize_outreach_text(str(x))
            for x in (data.get("checklist") or [])
            if str(x).strip()
        ][:5],
        "used_knowledge_count": len(list_knowledge(limit=12)),
    }

def learn_from_reply(body: dict[str, Any]) -> dict[str, Any]:
    reply = (body.get("reply_text") or body.get("reply") or "").strip()
    if not reply:
        raise ValueError("reply_text is required")
    outcome = (body.get("outcome") or "other").strip().lower().replace(" ", "_")
    if outcome not in OUTCOMES:
        outcome = "other"
    our_message = (body.get("our_message") or "").strip()
    prospect = body.get("prospect") or {}
    channel = (body.get("channel") or "").strip().lower() or None
    prompt = {
        "outcome": outcome,
        "their_reply": reply,
        "our_message": our_message or None,
        "prospect": {
            "name": prospect.get("name"),
            "title": prospect.get("title"),
            "company": prospect.get("company"),
        },
        "channel": channel,
        "task": (
            "Extract one reusable sales learning for future cold outreach. "
            "Be concrete. Prefer pattern over anecdote."
        ),
    }
    raw = openai_guide_chat(
        [
            {
                "role": "system",
                "content": (
                    "You turn outreach reply outcomes into durable playbook memories. "
                    "Return ONLY JSON with keys: observation, category, example_do, example_dont, tags. "
                    f"category must be one of: {', '.join(sorted(KB_CATEGORIES))}."
                ),
            },
            {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)},
        ],
        temperature=0.2,
    )
    data = extract_json(raw)
    if not isinstance(data, dict):
        raise ValueError("Learning failed: invalid model response")
    entry = add_knowledge(
        {
            "observation": data.get("observation")
            or f"Outcome={outcome}: reply indicated this path.",
            "category": data.get("category") or "other",
            "example_do": data.get("example_do"),
            "example_dont": data.get("example_dont"),
            "outcome": outcome,
            "source": "reply",
            "prospect_name": prospect.get("name"),
            "prospect_title": prospect.get("title"),
            "prospect_company": prospect.get("company"),
            "channel": channel,
            "our_message": our_message or None,
            "reply_text": reply,
            "tags": data.get("tags") or [],
        }
    )
    contact = None
    if prospect.get("name") or prospect.get("linkedin_url"):
        status_map = {
            "interested": "interested",
            "booked": "booked",
            "objection": "replied",
            "not_now": "replied",
            "wrong_person": "closed",
            "no_reply": "awaiting_reply",
            "other": "replied",
        }
        try:
            contact = upsert_contact(
                {
                    "name": prospect.get("name"),
                    "title": prospect.get("title"),
                    "company": prospect.get("company"),
                    "linkedin_url": prospect.get("linkedin_url"),
                    "email": prospect.get("email"),
                    "phone": prospect.get("phone"),
                    "channel": channel,
                    "status": status_map.get(outcome, "replied"),
                    "first_message": our_message or None,
                    "reply_text": reply if reply != "(no reply)" else None,
                }
            )
        except Exception as exc:
            log.warning("Could not sync contact from reply: %s", exc)
    return {"learning": entry, "outcome": outcome, "contact": contact}
CONTACT_STATUSES = {
    "drafted",
    "contacted",
    "awaiting_reply",
    "follow_up_due",
    "replied",
    "interested",
    "booked",
    "closed",
    "do_not_contact",
}

def _norm_company(value: str | None) -> str:
    return re.sub(r"\s+", " ", (value or "").strip().lower())

def _norm_linkedin(url: str | None) -> str:
    raw = (url or "").strip().lower()
    if not raw:
        return ""
    raw = raw.split("?")[0].rstrip("/")
    raw = (
        raw.replace("https://www.", "https://")
        .replace("http://www.", "https://")
        .replace("http://", "https://")
    )
    return raw

def _person_key(
    name: str | None, company: str | None, linkedin: str | None = None
) -> str:
    li = _norm_linkedin(linkedin)
    if li:
        return f"li:{li}"
    return f"nc:{_norm_company(name)}|{_norm_company(company)}"

def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None

def _refresh_contact_status(item: dict[str, Any]) -> dict[str, Any]:
    """Flip awaiting_reply → follow_up_due when the follow-up date has passed."""
    status = (item.get("status") or "").strip()
    if status in ("awaiting_reply", "contacted", "follow_up_due"):
        due = _parse_iso(item.get("follow_up_at"))
        now = datetime.now(timezone.utc)
        if due and due <= now and status != "follow_up_due":
            item["status"] = "follow_up_due"
        elif status == "contacted":
            item["status"] = "awaiting_reply"
    return item

def _save_contact_row(item: dict[str, Any]) -> dict[str, Any]:
    return store.put_contact(
        item,
        company_norm=_norm_company(item.get("company")),
        linkedin_norm=_norm_linkedin(item.get("linkedin_url")),
    )

def _email_address(value: str | None) -> str:
    _name, address = parseaddr(value or "")
    return address.strip().lower()


def _plain_body(message: Any) -> str:
    if message.is_multipart():
        for part in message.walk():
            if part.get_content_type() != "text/plain":
                continue
            if "attachment" in (part.get("Content-Disposition") or "").lower():
                continue
            payload = part.get_payload(decode=True)
            if isinstance(payload, bytes):
                return payload.decode(part.get_content_charset() or "utf-8", "replace").strip()
            if isinstance(payload, str):
                return payload.strip()
        return ""
    payload = message.get_payload(decode=True)
    if isinstance(payload, bytes):
        return payload.decode(message.get_content_charset() or "utf-8", "replace").strip()
    return payload.strip() if isinstance(payload, str) else ""


def _store_reply(sender: str, text: str) -> None:
    own = _email_address(SMTP_FROM)
    if not sender or sender == own or "@" not in sender or not text:
        return
    for item in store.list_contacts():
        if _email_address(item.get("email")) != sender:
            continue
        if (item.get("reply_text") or "").strip() == text:
            return
        update_contact(str(item["id"]), {"reply_text": text, "status": "replied", "channel": "email"})
        log.info("Saved an email reply from %s", sender)
        return


def _read_reply_file(raw: str) -> None:
    message = message_from_string(raw)
    _store_reply(_email_address(message.get("From")), _plain_body(message))


_last_imap_check = 0.0


def sync_email_replies() -> None:
    """Attach mailbox replies to the matching person. Sent mail from this app is ignored."""
    inbox = DATA_DIR / "inbox"
    seen = inbox / "seen"
    inbox.mkdir(parents=True, exist_ok=True)
    seen.mkdir(parents=True, exist_ok=True)
    for path in inbox.glob("*.eml"):
        try:
            _read_reply_file(path.read_text(encoding="utf-8", errors="replace"))
            path.replace(seen / path.name)
        except Exception as exc:
            log.warning("Could not read %s: %s", path.name, exc)
    global _last_imap_check
    host = os.getenv("IMAP_HOST", "").strip()
    user = os.getenv("IMAP_USER", "").strip()
    password = os.getenv("IMAP_PASSWORD", "")
    if not (host and user and password) or time.time() - _last_imap_check < 60:
        return
    _last_imap_check = time.time()
    port = int(os.getenv("IMAP_PORT", "993") or "993")
    use_ssl = os.getenv("IMAP_SSL", "1").strip().lower() not in {"0", "false", "no"}
    client = imaplib.IMAP4_SSL(host, port, timeout=15) if use_ssl else imaplib.IMAP4(host, port, timeout=15)
    try:
        client.login(user, password)
        client.select("INBOX")
        status, data = client.search(None, "UNSEEN")
        numbers = data[0].split() if status == "OK" and data and data[0] else []
        for number in numbers:
            fetched, payload = client.fetch(number, "(RFC822)")
            if fetched != "OK" or not payload or not isinstance(payload[0], tuple):
                continue
            raw = payload[0][1]
            if isinstance(raw, bytes):
                _read_reply_file(raw.decode("utf-8", "replace"))
                client.store(number, "+FLAGS", "\\Seen")
    except Exception as exc:
        log.warning("Inbox check failed: %s", exc)
    finally:
        try:
            client.logout()
        except Exception:
            pass


def list_contacts() -> list[dict[str, Any]]:
    sync_email_replies()
    items = []
    for item in store.list_contacts():
        before = item.get("status")
        refreshed = _refresh_contact_status(dict(item))
        if refreshed.get("status") != before:
            _save_contact_row(refreshed)
        items.append(dict(refreshed))

    def sort_key(x: dict[str, Any]) -> tuple:
        due = x.get("status") == "follow_up_due"
        return (
            0 if due else 1,
            x.get("follow_up_at") or "9999",
            x.get("updated_at") or "",
        )
    items.sort(key=sort_key)
    return items

def get_contact(contact_id: str) -> dict[str, Any] | None:
    item = store.get_contact(contact_id)
    if not item:
        return None
    refreshed = _refresh_contact_status(dict(item))
    if refreshed.get("status") != item.get("status"):
        _save_contact_row(refreshed)
    return dict(refreshed)

def find_contact_match(body: dict[str, Any]) -> dict[str, Any] | None:
    key = _person_key(body.get("name"), body.get("company"), body.get("linkedin_url"))
    li = _norm_linkedin(body.get("linkedin_url"))
    for item in store.list_contacts():
        if (
            _person_key(item.get("name"), item.get("company"), item.get("linkedin_url"))
            == key
        ):
            return dict(item)
        if li and _norm_linkedin(item.get("linkedin_url")) == li:
            return dict(item)
    return None

def upsert_contact(body: dict[str, Any]) -> dict[str, Any]:
    name = (body.get("name") or "").strip()
    if not name and not body.get("linkedin_url"):
        raise ValueError("name or linkedin_url required")
    now = _now()
    status = (body.get("status") or "contacted").strip().lower().replace(" ", "_")
    if status not in CONTACT_STATUSES:
        status = "contacted"
    existing = store.get_contact(str(body["id"])) if body.get("id") else None
    if not existing:
        existing = find_contact_match(body)
    follow_days = body.get("follow_up_days")
    try:
        follow_days_i = (
            int(follow_days) if follow_days is not None else store.get_follow_up_days()
        )
    except (TypeError, ValueError):
        follow_days_i = store.get_follow_up_days()
    follow_days_i = max(1, min(60, follow_days_i))
    contacted_at = body.get("contacted_at") or (existing or {}).get("contacted_at")
    if status in ("contacted", "awaiting_reply", "follow_up_due") and not contacted_at:
        contacted_at = now
    follow_up_at = body.get("follow_up_at")
    if not follow_up_at and status in ("contacted", "awaiting_reply", "drafted"):
        base = _parse_iso(contacted_at) or datetime.now(timezone.utc)
        follow_up_at = (base + timedelta(days=follow_days_i)).isoformat()
    if status in ("replied", "interested", "booked", "closed", "do_not_contact"):
        follow_up_at = (
            body.get("follow_up_at")
            if "follow_up_at" in body
            else (existing or {}).get("follow_up_at")
        )
    if status == "contacted":
        status = "awaiting_reply"
    item = {
        "id": (existing or {}).get("id") or str(uuid4()),
        "name": name or (existing or {}).get("name") or "Unknown",
        "title": (body.get("title") or (existing or {}).get("title") or "").strip()
        or None,
        "company": (
            body.get("company") or (existing or {}).get("company") or ""
        ).strip()
        or None,
        "linkedin_url": (
            body.get("linkedin_url") or (existing or {}).get("linkedin_url") or ""
        ).strip()
        or None,
        "email": (body.get("email") or (existing or {}).get("email") or "").strip()
        or None,
        "phone": (body.get("phone") or (existing or {}).get("phone") or "").strip()
        or None,
        "channel": (
            body.get("channel") or (existing or {}).get("channel") or "linkedin"
        ).strip(),
        "status": status,
        "first_message": (
            body.get("first_message") or (existing or {}).get("first_message") or ""
        ).strip()
        or None,
        "last_message": (
            body.get("last_message")
            or body.get("first_message")
            or (existing or {}).get("last_message")
            or ""
        ).strip()
        or None,
        "reply_text": (
            body.get("reply_text")
            if "reply_text" in body
            else (existing or {}).get("reply_text")
        ),
        "notes": (
            body.get("notes") if "notes" in body else (existing or {}).get("notes")
        ),
        "contacted_at": contacted_at,
        "follow_up_at": follow_up_at,
        "follow_up_count": int((existing or {}).get("follow_up_count") or 0),
        "run_id": body.get("run_id") or (existing or {}).get("run_id"),
        "prospect_index": body.get("prospect_index")
        if body.get("prospect_index") is not None
        else (existing or {}).get("prospect_index"),
        "created_at": (existing or {}).get("created_at") or now,
        "updated_at": now,
    }
    if body.get("bump_follow_up"):
        item["follow_up_count"] = int(item.get("follow_up_count") or 0) + 1
        base = datetime.now(timezone.utc)
        item["follow_up_at"] = (base + timedelta(days=follow_days_i)).isoformat()
        item["status"] = "awaiting_reply"
        if body.get("last_message"):
            item["last_message"] = body.get("last_message")
    return _save_contact_row(item)

def update_contact(contact_id: str, body: dict[str, Any]) -> dict[str, Any] | None:
    existing = store.get_contact(contact_id)
    if not existing:
        return None
    merged = {
        **existing,
        **{k: v for k, v in body.items() if k != "id"},
        "id": contact_id,
    }
    return upsert_contact(merged)

def delete_contact(contact_id: str) -> bool:
    return store.delete_contact(contact_id)

def exclusion_sets() -> dict[str, set[str]]:
    """People already seen/contacted. Other people at the same company remain eligible."""
    people: set[str] = set()
    companies: set[str] = set()
    linkedins: set[str] = set()
    for item in store.list_contacts():
        people.add(
            _person_key(item.get("name"), item.get("company"), item.get("linkedin_url"))
        )
        li = _norm_linkedin(item.get("linkedin_url"))
        if li:
            linkedins.add(li)
        co = _norm_company(item.get("company"))
        if co:
            companies.add(co)
    with _lock:
        run_vals = list(_runs.values())
    for run in run_vals:
        for p in run.get("prospects") or []:
            if not isinstance(p, dict):
                continue
            people.add(
                _person_key(p.get("name"), p.get("company"), p.get("linkedin_url"))
            )
            li = _norm_linkedin(p.get("linkedin_url"))
            if li:
                linkedins.add(li)
            co = _norm_company(p.get("company"))
            if co:
                companies.add(co)
    for run in store.list_runs():
        if run.get("id") in {r.get("id") for r in run_vals}:
            continue
        for p in run.get("prospects") or []:
            if not isinstance(p, dict):
                continue
            people.add(
                _person_key(p.get("name"), p.get("company"), p.get("linkedin_url"))
            )
            li = _norm_linkedin(p.get("linkedin_url"))
            if li:
                linkedins.add(li)
            co = _norm_company(p.get("company"))
            if co:
                companies.add(co)
    return {"people": people, "companies": companies, "linkedins": linkedins}

def icp_signature(icp: dict[str, Any]) -> str:
    """Stable fingerprint for the targeting criteria, independent of batch size."""
    scalar_keys = ("company_name", "product_description", "company_size", "extra_criteria")
    list_keys = ("target_roles", "target_industries", "target_geographies", "customer_org_types", "pain_points", "opportunity_gaps")
    normalized: dict[str, Any] = {}
    for key in scalar_keys:
        normalized[key] = " ".join(str(icp.get(key) or "").casefold().split())
    for key in list_keys:
        values = [" ".join(str(v).casefold().split()) for v in _as_str_list(icp.get(key))]
        normalized[key] = sorted(v for v in values if v)
    encoded = json.dumps(normalized, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()

def prior_icp_exclusion_sets(icp: dict[str, Any], current_run_id: str = "") -> dict[str, set[str]]:
    """Collect people returned by previous runs with the same targeting criteria."""
    signature = icp_signature(icp)
    with _lock:
        runs = {str(item.get("id")): item for item in _runs.values() if item.get("id")}
    for item in store.list_runs():
        if item.get("id") and str(item.get("id")) not in runs:
            runs[str(item["id"])] = item
    people: set[str] = set()
    linkedins: set[str] = set()
    for run_id, run in runs.items():
        if run_id == current_run_id:
            continue
        prior_icp = run.get("icp") if isinstance(run.get("icp"), dict) else {}
        if run.get("icp_signature") != signature and icp_signature(prior_icp) != signature:
            continue
        for prospect in run.get("prospects") or []:
            if not isinstance(prospect, dict):
                continue
            key = _person_key(prospect.get("name"), prospect.get("company"), prospect.get("linkedin_url"))
            if key:
                people.add(key)
            linked = _norm_linkedin(prospect.get("linkedin_url"))
            if linked:
                linkedins.add(linked)
    return {"people": people, "linkedins": linkedins}

def filter_excluded_profiles(
    profiles: list[dict[str, Any]],
    *,
    additional_exclusions: dict[str, set[str]] | None = None,
) -> tuple[list[dict[str, Any]], int]:
    excl = exclusion_sets()
    additional_exclusions = additional_exclusions or {"people": set(), "linkedins": set()}
    kept: list[dict[str, Any]] = []
    skipped = 0
    for raw in profiles:
        if not isinstance(raw, dict):
            continue
        norm = normalize_profile(raw)
        li = _norm_linkedin(norm.get("linkedinUrl"))
        key = _person_key(
            norm.get("fullName"), norm.get("company"), norm.get("linkedinUrl")
        )
        if li and (li in excl["linkedins"] or li in additional_exclusions.get("linkedins", set())):
            skipped += 1
            continue
        if key in excl["people"] or key in additional_exclusions.get("people", set()):
            skipped += 1
            continue
        kept.append(raw)
    return kept, skipped

def compose_follow_up(body: dict[str, Any]) -> dict[str, Any]:
    contact = body.get("contact") or {}
    if body.get("contact_id") and not contact.get("name"):
        saved = get_contact(str(body["contact_id"]))
        if saved:
            contact = {**saved, **contact}
    channel = (
        (body.get("channel") or contact.get("channel") or "linkedin").strip().lower()
    )
    if channel not in ("linkedin", "email", "phone", "sms"):
        channel = "linkedin"
    language = _normalize_draft_language(
        body.get("language") or body.get("draft_language")
    )
    first = (
        body.get("first_message")
        or contact.get("first_message")
        or contact.get("last_message")
        or ""
    ).strip()
    days_waiting = body.get("days_waiting")
    if days_waiting is None and contact.get("contacted_at"):
        started = _parse_iso(contact.get("contacted_at"))
        if started:
            days_waiting = max(0, (datetime.now(timezone.utc) - started).days)
    days_waiting = int(days_waiting or store.get_follow_up_days())
    follow_n = int(contact.get("follow_up_count") or 0) + 1
    prompt = {
        "channel": channel,
        "language": language,
        "follow_up_number": follow_n,
        "days_since_first_touch": days_waiting,
        "prospect": {
            "name": contact.get("name"),
            "title": contact.get("title"),
            "company": contact.get("company"),
        },
        "first_message": first or None,
        "knowledge_base": _kb_prompt_block(8),
        "rules": [
            EVIDENCE_ONLY,
            "Write a short follow-up. Do not invent new facts about the prospect.",
            "Acknowledge the prior note without guilt-tripping.",
            "One soft CTA. No 'just bumping this'.",
            "LinkedIn: 30-60 words. Email: short subject + 40-80 word body.",
            "If follow_up_number >= 3, offer an easy out / permission to close.",
            *_outreach_language_rules(language),
        ],
    }
    raw = openai_guide_chat(
        [
            {
                "role": "system",
                "content": (
                    "You write polite follow-up outreach. Never invent facts. "
                    "Never use em dashes or en dashes. "
                    "Return ONLY JSON with keys: channel, subject (string|null), message, angle, checklist."
                ),
            },
            {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)},
        ],
        temperature=0.35,
    )
    data = extract_json(raw)
    if not isinstance(data, dict):
        raise ValueError("Follow-up compose failed")
    message = _sanitize_outreach_text((data.get("message") or "").strip())
    if not message:
        message = _sanitize_outreach_text(
            f"Hi {(contact.get('name') or '').split(' ')[0] or 'there'} - "
            "wanted to resurface my earlier note in case it got buried. "
            "Happy to share a short example if useful, or close the loop either way."
        )
    subject = None
    if channel == "email":
        subject = _sanitize_outreach_text((data.get("subject") or "").strip()) or None
    return {
        "channel": data.get("channel") or channel,
        "language": language,
        "subject": subject,
        "message": message,
        "angle": _sanitize_outreach_text((data.get("angle") or "").strip()) or None,
        "checklist": [
            _sanitize_outreach_text(str(x))
            for x in (data.get("checklist") or [])
            if str(x).strip()
        ][:5],
        "follow_up_number": follow_n,
        "days_waiting": days_waiting,
    }
ICP_FLOW_STEPS = [
    {"id": "validate", "label": "Checking your website link"},
    {"id": "fetch", "label": "Opening and reading the site"},
    {"id": "extract", "label": "Pulling out what you sell"},
    {"id": "buyers", "label": "Figuring out who buys from you"},
    {"id": "research", "label": "Scanning Google for who needs this"},
    {"id": "draft", "label": "Drafting your ideal customer profile"},
    {"id": "ready", "label": "Ready for your review"},
]

def _http_json(
    method: str,
    url: str,
    body: Any | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 120,
) -> Any:
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        err = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code} {url}: {err[:500]}") from e

def _provider_configured(provider: str) -> bool:
    p = (provider or "").lower()
    if p == "openai":
        return bool(OPENAI_API_KEY) and not OPENAI_API_KEY.startswith("sk-your")
    if p == "deepseek":
        return bool(DEEPSEEK_API_KEY) and not DEEPSEEK_API_KEY.startswith("sk-your")
    return False

def llm_chat(
    messages: list[dict[str, str]],
    *,
    temperature: float = 0.3,
    provider: str | None = None,
    purpose: str = "work",
) -> str:
    """Call OpenAI-compatible chat. purpose=work|guide picks default provider."""
    preferred = (
        provider or (LLM_GUIDE_PROVIDER if purpose == "guide" else LLM_WORK_PROVIDER)
    ).lower()
    order = [preferred]
    for alt in ("openai", "deepseek"):
        if alt not in order:
            order.append(alt)
    last_err: Exception | None = None
    for name in order:
        if not _provider_configured(name):
            continue
        try:
            if name == "openai":
                data = _http_json(
                    "POST",
                    f"{OPENAI_BASE_URL}/chat/completions",
                    {
                        "model": OPENAI_MODEL,
                        "messages": messages,
                        "temperature": temperature,
                    },
                    {"Authorization": f"Bearer {OPENAI_API_KEY}"},
                    timeout=180,
                )
            else:
                data = _http_json(
                    "POST",
                    f"{DEEPSEEK_BASE_URL}/chat/completions",
                    {
                        "model": DEEPSEEK_MODEL,
                        "messages": messages,
                        "temperature": temperature,
                    },
                    {"Authorization": f"Bearer {DEEPSEEK_API_KEY}"},
                    timeout=180,
                )
            return data["choices"][0]["message"]["content"] or ""
        except Exception as exc:
            last_err = exc
            log.warning("LLM provider %s failed: %s", name, exc)
    raise ValueError(
        str(last_err)
        if last_err
        else "No LLM configured. Set OPENAI_API_KEY and/or DEEPSEEK_API_KEY."
    )

def deepseek_chat(messages: list[dict[str, str]], temperature: float = 0.3) -> str:
    """Backward-compatible helper → work provider (usually DeepSeek)."""
    return llm_chat(messages, temperature=temperature, purpose="work")

def openai_guide_chat(messages: list[dict[str, str]], temperature: float = 0.3) -> str:
    """Outreach / contact-readiness guidance (usually OpenAI)."""
    return llm_chat(messages, temperature=temperature, purpose="guide")

def extract_json(text: str) -> Any:
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
    text = re.sub(r"\s*```$", "", text)
    candidates: list[str] = [text]
    match = re.search(r"(\{[\s\S]*\}|\[[\s\S]*\])", text)
    if match:
        candidates.append(match.group(1))
    else:
        opened = re.search(r"(\{[\s\S]*|\[[\s\S]*)", text)
        if opened:
            candidates.append(opened.group(1))
    last_error: json.JSONDecodeError | None = None
    seen: set[str] = set()
    for raw in candidates:
        for variant in (raw, _repair_json_text(raw)):
            if not variant or variant in seen:
                continue
            seen.add(variant)
            try:
                return json.loads(variant)
            except json.JSONDecodeError as exc:
                last_error = exc
            salvaged = _truncate_json_value(variant)
            if salvaged and salvaged not in seen:
                seen.add(salvaged)
                try:
                    return json.loads(salvaged)
                except json.JSONDecodeError as exc:
                    last_error = exc
    if last_error:
        raise last_error
    raise json.JSONDecodeError("No JSON found", text, 0)

def _repair_json_text(text: str) -> str:
    return re.sub(r",\s*([}\]])", r"\1", text.strip())

def _truncate_json_value(text: str) -> str:
    """Close a cut-off model reply at the last complete JSON value."""
    start = 0
    while start < len(text) and text[start] not in "{[":
        start += 1
    if start >= len(text):
        return ""
    opener = text[start]
    depth = 0
    in_str = False
    esc = False
    last_item = None
    for index, char in enumerate(text[start:], start):
        if in_str:
            if esc:
                esc = False
            elif char == "\\":
                esc = True
            elif char == '"':
                in_str = False
            continue
        if char == '"':
            in_str = True
            continue
        if char in "{[":
            depth += 1
            continue
        if char in "}]":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
            if depth == 1 and opener == "[" and char == "}":
                last_item = index
            if depth < 0:
                break
    if opener == "[" and last_item is not None:
        return _repair_json_text(text[start : last_item + 1] + "]")
    return ""

def normalize_website_url(raw: str) -> str:
    url = (raw or "").strip()
    if not url:
        raise ValueError("Website URL is required")
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Enter a valid website URL")
    return url

def strip_html(html: str) -> str:
    text = re.sub(r"(?is)<(script|style|noscript).*?>.*?</\1>", " ", html)
    text = re.sub(r"(?is)<[^>]+>", " ", text)
    text = re.sub(r"&\w+;", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text

def _content_from_web_fetch_item(item: dict[str, Any]) -> str:
    """Build usable text from apify/web-fetch output (SPA-friendly)."""
    parts: list[str] = []
    meta = item.get("metadata") or {}
    if isinstance(meta, dict):
        title = meta.get("title")
        desc = meta.get("description")
        if title:
            parts.append(str(title))
        if desc:
            parts.append(str(desc))
        graph = (
            (meta.get("jsonLd") or {}).get("@graph")
            if isinstance(meta.get("jsonLd"), dict)
            else None
        )
        if isinstance(graph, list):
            for node in graph[:12]:
                if not isinstance(node, dict):
                    continue
                for key in ("name", "description", "featureList", "knowsAbout"):
                    val = node.get(key)
                    if isinstance(val, str) and val.strip():
                        parts.append(val.strip())
                    elif isinstance(val, list):
                        parts.extend(str(x) for x in val if str(x).strip())
    body = item.get("markdown") or item.get("text") or item.get("html") or ""
    if body:
        if "<" in str(body)[:200] and "</" in str(body):
            body = strip_html(str(body))
        parts.append(str(body).strip())
    text = "\n\n".join(p for p in parts if p)
    return text[:16000]

def fetch_website_text(url: str, on_progress: Any | None = None) -> str:
    """Fetch site with Apify JS rendering (required for React/SPAs)."""

    def progress(msg: str) -> None:
        if on_progress:
            on_progress(msg)

    def run_browser_fetch(render_wait_ms: int, wait_secs: int) -> list[dict[str, Any]]:
        return apify_run_actor(
            "apify/web-fetch",
            {"url": url, "formats": ["markdown", "text"], "wait": render_wait_ms},
            wait_secs=wait_secs,
            on_progress=progress,
            task_label="Website rendering",
        )
    if APIFY_TOKEN and not APIFY_TOKEN.startswith("apify_api_your"):
        try:
            progress("Opening your site in Apify’s browser (usually 30–60 seconds)…")
            items = run_browser_fetch(6000, 90)
            if items:
                content = _content_from_web_fetch_item(
                    items[0] if isinstance(items[0], dict) else {}
                )
                log.info("Apify web-fetch returned %s chars for %s", len(content), url)
                if len(content) >= 80:
                    progress(
                        f"Got {len(content):,} characters from the page - analyzing next…"
                    )
                    return content
                progress(
                    "First pass was thin - giving the page more time to finish loading…"
                )
                items = run_browser_fetch(12000, 100)
                if items:
                    content = _content_from_web_fetch_item(
                        items[0] if isinstance(items[0], dict) else {}
                    )
                    if len(content) >= 40:
                        progress(
                            f"Got {len(content):,} characters on retry - analyzing next…"
                        )
                        return content
            raise RuntimeError("Apify returned empty page content")
        except Exception as exc:
            log.warning("Apify web-fetch failed: %s", exc)
            progress("Browser fetch hit an issue - trying a simple download as backup…")
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
        },
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        raw = resp.read(600_000).decode("utf-8", errors="replace")
    return strip_html(raw)[:12000]

def _set_icp_job(job_id: str, **fields: Any) -> None:
    with _lock:
        job = _icp_jobs.get(job_id)
        if not job:
            return
        # Never resurrect a cancelled job with later progress/complete writes.
        if job.get("status") == "cancelled" and fields.get("status") != "cancelled":
            return
        job.update(fields)
        job["updated_at"] = _now()

def _as_str_list(val: Any) -> list[str]:
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    if isinstance(val, str) and val.strip():
        return [p.strip() for p in re.split(r"[,;\n]", val) if p.strip()]
    return []
_PHONE_RE = re.compile(
    r"(?:\+|00)?[\d][\d\s\-().]{6,}\d",
)

def _extract_phones_from_text(text: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for match in _PHONE_RE.findall(text or ""):
        cleaned = re.sub(r"[^\d+]", "", match)
        if len(re.sub(r"\D", "", cleaned)) < 8:
            continue
        if cleaned in seen:
            continue
        seen.add(cleaned)
        found.append(re.sub(r"\s+", " ", match).strip())
        if len(found) >= 5:
            break
    return found

def _extract_email_from_profile(raw: dict[str, Any]) -> str | None:
    emails = raw.get("emails")
    if isinstance(emails, list):
        for item in emails:
            if isinstance(item, str) and "@" in item:
                return item.strip()
            if isinstance(item, dict):
                for key in ("email", "address", "value"):
                    val = item.get(key)
                    if isinstance(val, str) and "@" in val:
                        return val.strip()
    for key in ("email", "workEmail", "emailAddress"):
        val = raw.get(key)
        if isinstance(val, str) and "@" in val:
            return val.strip()
    return None

def _extract_phone_from_profile(raw: dict[str, Any]) -> str | None:
    candidates: list[Any] = [
        raw.get("mobileNumber"),
        raw.get("phone"),
        raw.get("phoneNumber"),
        raw.get("phoneNumbers"),
        raw.get("phones"),
    ]
    for key in ("currentPosition", "currentPositions", "experience"):
        block = raw.get(key)
        items = (
            block
            if isinstance(block, list)
            else [block]
            if isinstance(block, dict)
            else []
        )
        for item in items[:3]:
            if not isinstance(item, dict):
                continue
            company = (
                item.get("company") if isinstance(item.get("company"), dict) else {}
            )
            candidates.append(company.get("phone") if company else None)
            candidates.append(item.get("phone"))
    for cand in candidates:
        if isinstance(cand, list):
            for x in cand:
                phones = _extract_phones_from_text(str(x))
                if phones:
                    return phones[0]
        elif cand:
            phones = _extract_phones_from_text(str(cand))
            if phones:
                return phones[0]
    return None

def _language_guidance(
    language: str = "both", *, output_language: str = "English"
) -> str:
    selected = str(language or "both").strip().lower()
    if selected not in {"english", "amharic", "both"}:
        selected = "both"
    labels = {"english": "English", "amharic": "Amharic", "both": "English and Amharic"}
    return (
        "Language support: understand English and Amharic content, including mixed-language text. "
        f"Write user-facing structured fields and explanations in {output_language}. "
        "Preserve official company, product, and person names. Search language preference: "
        f"{labels[selected]}. For both, include useful query variants in English and Amharic, "
        "using natural local job-title and organization terms. Do not penalize a prospect because "
        "their profile is written in the other supported language. Translate meaning faithfully; "
        "do not guess missing facts."
    )

def _chain_extract_product(
    url: str, page_text: str, *, language: str = "both"
) -> dict[str, Any]:
    """Step 1: what is sold / to whom (product-agnostic)."""
    prompt = f"""You analyze product websites for B2B sales.
From the page, extract what is sold and the problem it solves.
{EVIDENCE_ONLY}
{_language_guidance(language)}
Website: {url}
Content:
\"\"\"
{page_text[:9000]}
\"\"\"
Return ONLY JSON:
- company_name
- company_summary (1-2 sentences grounded in the page)
- product_description (2-4 sentences: what it is + core outcomes - only if on the page)
- primary_problem_solved (string; "" if unclear)
- product_category (short label from evidence, else "")
- end_users (who uses it day to day - only if stated/strongly implied by product copy)
- economic_buyers (who typically pays / signs - only if stated; else "")
- evidence_quotes (1-3 short phrases copied from the page)
"""
    return extract_json(
        deepseek_chat(
            [
                {
                    "role": "system",
                    "content": "Respond with JSON only. No markdown. Never invent facts not on the page.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
        )
    )

def _chain_infer_buyers(
    product: dict[str, Any], *, page_text: str = "", language: str = "both"
) -> dict[str, Any]:
    """Step 2: which organizations need this product (generic, not one vertical)."""
    size_hint = (
        "Page explicitly mentions headcount/team size - you may set company_size to that band only."
        if page_states_headcount(page_text)
        else 'Page does NOT state employee/team size - company_size MUST be "".'
    )
    prompt = f"""You map a product/service to the organizations that genuinely need it.
Think: "Who has the problem this solves?" - not every company with a CEO.
For SERVICE businesses (websites, marketing, software build, consulting, logistics, etc.):
prefer BUYERS who are MISSING the capability you sell (opportunity gaps), not companies that already have a polished version of it.
For custom software / AI development services specifically:
- Treat software companies, AI consultancies, and product startups as providers or peers by default, not buyers. Include them only when there is evidence they need external delivery capacity for a defined project.
- Prefer organizations with an observable operational workflow matching the demonstrated work (email intake/data entry, document review/compliance, or a stated automation/product build initiative).
- A role such as Founder or CTO does not establish buying need. Lack of an in-house capability is unknown unless a source explicitly says so.
- Keep distinct use cases as separate search angles; do not combine legal, investment, and SaaS into a generic tech buyer segment without evidence.
Example: website agency → hotels/clinics/schools that operate without a real website (phone/Facebook/Maps only).
Example: school software → schools still on paper/Excel, not schools that already run a competing SIS.
{EVIDENCE_ONLY}
{_language_guidance(language)}
{size_hint}
Product analysis:
{json.dumps(product, ensure_ascii=False)}
Return ONLY JSON:
- customer_org_types (array): concrete org types that need this. Be specific. Only if product evidence supports them.
- why_they_need_it (string)
- opportunity_gaps (array): observable gaps that mean they need you (e.g. "no website", "no online booking", "manual attendance"). Keep grounded in the product.
- target_industries (2-4 industries aligned to those org types; omit if unknown)
- target_roles (3-6 buyer/influencer titles inside those orgs)
- target_geographies (ONLY countries/regions evidenced on the product page; else []. Full country names. Never guess.)
- company_size ("" unless the page explicitly states buyer/employee size - never invent 11-50 / 11-100)
- disqualifiers (array): who looks similar but should NOT be targeted (often: orgs that already have the solution)
- pain_points (array): buying triggers / operational pains grounded in the product
- qualification_signals (array): public evidence to verify before scoring a prospect as a strong buyer
- search_hints (array): 2-4 LinkedIn people-search phrases mixing role + org type + geography
- google_queries (array): 2-4 Google search queries that would surface those orgs / gaps in the market
  (lists, directories, "best X in Y", "X without website", industry associations). Prefer queries that work when local websites are sparse.
"""
    return extract_json(
        deepseek_chat(
            [
                {
                    "role": "system",
                    "content": (
                        "Respond with JSON only. Prefer organizations that need the product/service "
                        "(especially those missing the capability). Treat software/AI service providers as competitors or peers unless a specific external-capacity need is evidenced. "
                        "Do not invent company size or geography."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
        )
    )

def _google_query_items(query: str, max_results_per: int) -> tuple[str, list[dict[str, Any]], str]:
    try:
        items = apify_run_actor(
            GOOGLE_RESEARCH_ACTOR,
            {
                "query": query,
                "maxResults": max_results_per,
                "outputFormats": ["markdown"],
            },
            wait_secs=60,
            task_label="Google research",
        )
        return query, items or [], ""
    except Exception as exc:
        log.warning("Google research failed for %r: %s", query, exc)
        return query, [], str(exc)

def google_research(
    queries: list[str],
    *,
    max_results_per: int = 3,
    on_progress: Any | None = None,
    max_queries: int = 4,
) -> dict[str, Any]:
    """Google Search via Apify rag-web-browser. Queries run together."""
    clean = [q.strip() for q in queries if isinstance(q, str) and q.strip()][:max_queries]
    if not clean:
        return {"queries": [], "notes": "", "snippets": []}
    if not APIFY_TOKEN or APIFY_TOKEN.startswith("apify_api_your"):
        return {"queries": clean, "notes": "", "snippets": [], "skipped": "no_apify"}
    if on_progress:
        on_progress(f"Google research: {len(clean)} searches at once.")
    fetched: list[tuple[str, list[dict[str, Any]], str]] = []
    workers = min(4, len(clean))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        fetched = list(pool.map(lambda query: _google_query_items(query, max_results_per), clean))
    snippets: list[dict[str, Any]] = []
    note_parts: list[str] = []
    for query, items, error in fetched:
        if error:
            note_parts.append(f"### Query: {query}\n(search failed: {error})")
            continue
        chunk_bits: list[str] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            text = str(
                item.get("markdown")
                or item.get("text")
                or item.get("content")
                or ""
            ).strip()
            if not text:
                continue
            crawl = item.get("crawl") if isinstance(item.get("crawl"), dict) else {}
            meta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
            url = str(
                item.get("url")
                or crawl.get("loadedUrl")
                or meta.get("url")
                or ""
            )
            title = str(meta.get("title") or item.get("title") or url or "result")
            clipped = text[:3500]
            snippets.append(
                {"query": query, "title": title, "url": url, "text": clipped}
            )
            chunk_bits.append(f"**{title}**\n{url}\n{clipped}")
        note_parts.append(
            f"### Query: {query}\n"
            + ("\n\n".join(chunk_bits) if chunk_bits else "(no usable results)")
        )
    notes = "\n\n".join(note_parts)[:14000]
    return {"queries": clean, "notes": notes, "snippets": snippets}

_BLOCKED_PUBLIC_HOSTS = (
    "facebook.com",
    "instagram.com",
    "tiktok.com",
    "twitter.com",
    "x.com",
    "linkedin.com",
    "lnkd.in",
)
_EMAIL_RE = re.compile(r"[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}", re.I)

def _page_host(url: str) -> str:
    try:
        host = urllib.parse.urlparse(url).netloc.lower()
    except Exception:
        return ""
    if host.startswith("www."):
        host = host[4:]
    return host

def _is_public_source_url(url: str) -> bool:
    raw = (url or "").strip()
    if not raw.startswith(("http://", "https://")):
        return False
    host = _page_host(raw)
    if not host:
        return False
    return not any(
        host == blocked or host.endswith("." + blocked)
        for blocked in _BLOCKED_PUBLIC_HOSTS
    )

def _linkedin_profile_url(value: Any) -> str:
    raw = str(value or "").strip()
    host = _page_host(raw)
    if host == "linkedin.com" or host.endswith(".linkedin.com") or host == "lnkd.in":
        return raw
    return ""

def public_source_queries(icp: dict[str, Any]) -> list[dict[str, str]]:
    """One directory query, one news query, and one website query for this search."""
    roles = _as_str_list(icp.get("target_roles"))
    orgs = _as_str_list(icp.get("customer_org_types")) or _as_str_list(
        icp.get("target_industries")
    )
    geos = _as_str_list(icp.get("target_geographies"))
    role = roles[0] if roles else "manager"
    org = orgs[0] if orgs else "company"
    geo = geos[0] if geos else ""
    planned = [
        ("directory", (org, geo, "directory", role, "contact")),
        ("news", (org, geo, role, "news")),
        ("website", (org, geo, role)),
    ]
    seen: set[str] = set()
    queries: list[dict[str, str]] = []
    for kind, parts in planned:
        query = " ".join(part for part in parts if str(part).strip())
        query = " ".join(query.split())
        key = query.lower()
        if len(query.split()) < 2 or key in seen:
            continue
        seen.add(key)
        queries.append({"kind": kind, "query": query})
    return queries[:3]

def _public_pages_from_research(
    result: dict[str, Any], queries: list[dict[str, str]]
) -> list[dict[str, str]]:
    kind_by_query = {item["query"].lower(): item["kind"] for item in queries}
    pages: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    for snippet in result.get("snippets") or []:
        if not isinstance(snippet, dict):
            continue
        url = str(snippet.get("url") or "").strip()
        if not _is_public_source_url(url):
            continue
        identity = url.split("?")[0].rstrip("/").lower()
        if identity in seen_urls:
            continue
        text = " ".join(str(snippet.get("text") or "").split())[:1800]
        if len(text) < 40:
            continue
        seen_urls.add(identity)
        query = str(snippet.get("query") or "").strip().lower()
        kind = kind_by_query.get(query, "website")
        if kind not in ("directory", "news", "website"):
            kind = "website"
        pages.append(
            {
                "url": url,
                "title": str(snippet.get("title") or url)[:240],
                "text": text,
                "kind": kind,
            }
        )
        if len(pages) >= 9:
            break
    return pages

def _text_has(text: str, value: str) -> bool:
    needle = " ".join((value or "").split()).lower()
    if len(needle) < 2:
        return False
    return needle in " ".join((text or "").split()).lower()

def _quote_around(text: str, name: str, quote: str) -> str:
    clean_quote = " ".join((quote or "").split())
    if clean_quote and _text_has(text, clean_quote[:80]):
        return clean_quote[:400]
    lowered = text.lower()
    idx = lowered.find(name.lower())
    if idx < 0:
        return ""
    start = max(0, idx - 80)
    end = min(len(text), idx + len(name) + 160)
    return " ".join(text[start:end].split())[:400]

def accept_public_person(
    item: dict[str, Any], pages_by_url: dict[str, dict[str, str]]
) -> dict[str, Any] | None:
    """Keep a person only when the page itself prints the name and the company."""
    if not isinstance(item, dict):
        return None
    url = str(item.get("page_url") or item.get("url") or "").strip()
    page = pages_by_url.get(url)
    if page is None:
        wanted = url.split("?")[0].rstrip("/").lower()
        for key, candidate in pages_by_url.items():
            if key.split("?")[0].rstrip("/").lower() == wanted:
                page = candidate
                url = key
                break
    if not page or not _is_public_source_url(url):
        return None
    text = page.get("text") or ""
    name = " ".join(str(item.get("name") or "").split())
    company = " ".join(str(item.get("company") or "").split())
    if len(name.split()) < 2 or not company or name.lower() == company.lower():
        return None
    if not _text_has(text, name) or not _text_has(text, company):
        return None
    email = str(item.get("email") or "").strip()
    if not email or email.lower() not in text.lower() or not _EMAIL_RE.fullmatch(email):
        email = ""
    phone = ""
    requested_phone = str(item.get("phone") or "").strip()
    digits = re.sub(r"\D", "", requested_phone)
    if len(digits) >= 8 and digits in re.sub(r"\D", "", text):
        phone = requested_phone
    quote = _quote_around(text, name, str(item.get("quote") or ""))
    kind = page.get("kind") if page.get("kind") in ("directory", "news", "website") else "website"
    return {
        "fullName": name,
        "headline": " ".join(str(item.get("title") or "").split())[:160],
        "companyName": company,
        "location": " ".join(str(item.get("location") or "").split())[:160],
        "about": quote,
        "email": email,
        "phone": phone,
        "sourceKind": kind,
        "sourceUrl": url,
        "sourceTitle": page.get("title") or url,
        "discoverySource": "public_web",
        "companyResearch": [
            {
                "title": page.get("title") or url,
                "url": url,
                "query": kind,
                "excerpt": quote or text[:400],
            }
        ],
    }

def extract_public_people(pages: list[dict[str, str]]) -> list[dict[str, Any]]:
    if not pages:
        return []
    packed = [
        {
            "url": page["url"],
            "title": page["title"],
            "source_kind": page["kind"],
            "text": page["text"],
        }
        for page in pages
    ]
    prompt = f"""Extract people named on these public pages.
{EVIDENCE_ONLY}
Rules:
- Keep a person only when the page prints both the person's name and the company they work for.
- Do not invent a company, a title, an email, or a phone number.
- Leave email and phone empty unless that exact value is printed on the same page.
- Skip Facebook, Instagram, TikTok, X, and LinkedIn profile pages. Those are not in this packet.
- quote must be the sentence on the page that names the person.
Return ONLY a JSON array. Each item:
name, title, company, location, email, phone, quote, page_url
Pages:
{json.dumps(packed, ensure_ascii=False)}
"""
    try:
        data = extract_json(
            deepseek_chat(
                [
                    {
                        "role": "system",
                        "content": (
                            "Respond with a JSON array only. Copy names and companies from the pages. "
                            "An empty array is correct when no person is named with a company."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.1,
            )
        )
    except Exception as exc:
        log.warning("Public people extraction failed: %s", exc)
        return []
    if isinstance(data, dict):
        data = data.get("people") or data.get("prospects") or []
    if not isinstance(data, list):
        return []
    pages_by_url = {page["url"]: page for page in pages}
    kept: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in data:
        if not isinstance(item, dict):
            continue
        profile = accept_public_person(item, pages_by_url)
        if not profile:
            continue
        key = _person_key(profile.get("fullName"), profile.get("companyName"), None)
        if not key or key in seen:
            continue
        seen.add(key)
        kept.append(profile)
    return kept

def collect_public_people(
    icp: dict[str, Any], on_progress: Any | None = None
) -> tuple[list[dict[str, Any]], str]:
    """Search websites, directories, and news. Failure here does not stop LinkedIn."""
    queries = public_source_queries(icp)
    if not queries:
        return [], "Public web search had no usable query."
    if on_progress:
        on_progress("Searching websites, directories, and news together with LinkedIn.")
    try:
        result = google_research(
            [item["query"] for item in queries],
            max_results_per=3,
            on_progress=on_progress,
            max_queries=len(queries),
        )
    except Exception as exc:
        log.warning("Public web search failed: %s", exc)
        return [], f"Public web search failed: {exc}"
    if result.get("skipped"):
        return [], "Public web search was skipped because search access is not configured."
    pages = _public_pages_from_research(result, queries)
    if not pages:
        return [], "Public web search returned no usable website, directory, or news page."
    people = extract_public_people(pages)
    log.info("Public pages %s, named people kept %s", len(pages), len(people))
    if not people:
        return [], "Public pages were read, but none named a person together with their company."
    return people, ""

def _merge_source_profiles(
    linkedin_profiles: list[dict[str, Any]], public_profiles: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Keep LinkedIn and public-web people. The same person is one row."""
    ordered = [raw for raw in linkedin_profiles if isinstance(raw, dict)]
    by_name_company: dict[str, dict[str, Any]] = {}
    for raw in ordered:
        norm = normalize_profile(raw)
        key = f"{_norm_company(norm.get('fullName'))}|{_norm_company(norm.get('company'))}"
        if key != "|":
            by_name_company.setdefault(key, raw)
    for raw in public_profiles:
        if not isinstance(raw, dict):
            continue
        norm = normalize_profile(raw)
        key = f"{_norm_company(norm.get('fullName'))}|{_norm_company(norm.get('company'))}"
        host = by_name_company.get(key) if key != "|" else None
        if host is None:
            ordered.append(raw)
            if key != "|":
                by_name_company[key] = raw
            continue
        research = list(host.get("companyResearch") or [])
        research.extend(raw.get("companyResearch") or [])
        host["companyResearch"] = research[:4]
        if not host.get("sourceUrl"):
            host["sourceKind"] = raw.get("sourceKind")
            host["sourceUrl"] = raw.get("sourceUrl")
            host["sourceTitle"] = raw.get("sourceTitle")
        if not _extract_email_from_profile(host) and raw.get("email"):
            host["email"] = raw.get("email")
        if not _extract_phone_from_profile(host) and raw.get("phone"):
            host["phone"] = raw.get("phone")
    return ordered

def _company_research_key(name: Any) -> str:
    value = str(name or "").strip().lower()
    return " ".join(re.findall(r"[a-z0-9]+", value)) or value

def research_candidate_companies(
    icp: dict[str, Any],
    profiles: list[dict[str, Any]],
    *,
    cache: dict[str, list[dict[str, Any]]] | None = None,
    max_companies: int = MAX_COMPANY_RESEARCH,
    on_progress: Any | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Gather a small, source-linked evidence packet for candidate companies."""
    cache = cache if cache is not None else {}
    candidates: list[tuple[str, str, str]] = []
    seen = set(cache)
    for profile in profiles:
        normalized = normalize_profile(profile)
        company = str(normalized.get("company") or "").strip()
        key = _company_research_key(company)
        if not company or not key or key in seen or len(seen) >= max_companies:
            continue
        seen.add(key)
        location = str(normalized.get("location") or "").strip()
        candidates.append((key, company, location))
    signals = (
        _as_str_list(icp.get("qualification_signals"))
        + _as_str_list(icp.get("opportunity_gaps"))
        + _as_str_list(icp.get("pain_points"))
    )
    context = " ".join(dict.fromkeys(s.strip() for s in signals if s.strip()))[:180]
    queries = {
        key: f'"{company}" {context} {location}'.strip()
        for key, company, location in candidates
    }
    if on_progress and queries:
        on_progress(f"Checking public evidence for {len(queries)} companies at once.")
    result = google_research(
        list(queries.values()),
        max_results_per=2,
        on_progress=on_progress,
        max_queries=len(queries) or 1,
    )
    grouped: dict[str, list[dict[str, Any]]] = {}
    for item in result.get("snippets", []):
        url = str(item.get("url") or "").strip()
        if not url.startswith(("https://", "http://")):
            continue
        query = str(item.get("query") or "")
        grouped.setdefault(query, []).append({
            "title": str(item.get("title") or "")[:240],
            "url": url[:1000],
            "query": query[:300],
            "excerpt": str(item.get("text") or "")[:700],
        })
    for key, query in queries.items():
        cache[key] = grouped.get(query, [])[:2]
    for profile in profiles:
        normalized = normalize_profile(profile)
        key = _company_research_key(normalized.get("company"))
        existing = profile.get("companyResearch") if isinstance(profile.get("companyResearch"), list) else []
        extra = cache.get(key) or []
        if not existing and key not in cache:
            continue
        merged: list[dict[str, Any]] = []
        seen_urls: set[str] = set()
        for item in [*existing, *extra]:
            if not isinstance(item, dict):
                continue
            url = str(item.get("url") or "")
            if url and url in seen_urls:
                continue
            if url:
                seen_urls.add(url)
            merged.append(item)
        profile["companyResearch"] = merged[:4]
    return cache

def synthesize_market_research(
    product: dict[str, Any],
    buyers: dict[str, Any],
    research: dict[str, Any],
    *,
    language: str = "both",
) -> dict[str, Any]:
    """Turn Google notes into concrete opportunity signals + search angles."""
    notes = (research or {}).get("notes") or ""
    if len(notes) < 40:
        return {
            "opportunity_gaps": _as_str_list(buyers.get("opportunity_gaps")),
            "example_organizations": [],
            "linkedin_search_angles": _as_str_list(buyers.get("search_hints"))[:4],
            "google_followups": [],
            "market_summary": "",
        }
    prompt = f"""You turn web research into a B2B prospecting brief for THIS seller.
{_language_guidance(language)}
Rules:
- Prefer opportunity gaps (who is missing the capability this seller provides).
- Only name organizations if they appear in the research notes - never invent brand names.
- If Ethiopia / local markets: accept sparse websites; use directories, Maps mentions, associations, news.
- Do not invent headcount or emails.
Seller product:
{json.dumps(product, ensure_ascii=False)}
Buyer map:
{json.dumps(buyers, ensure_ascii=False)}
Google research notes:
\"\"\"
{notes[:12000]}
\"\"\"
Return ONLY JSON:
- market_summary (2-3 sentences: who needs this and why, grounded in notes)
- opportunity_gaps (array): gaps that mean a prospect needs the seller
- example_organizations (array of {{"name": "", "why_relevant": "", "source_hint": ""}}): only if named in notes
- linkedin_search_angles (array): 2-4 people-search phrases (role + org type + geo)
- google_followups (array): 1-3 extra Google queries worth running later
- disqualifiers (array): who already has the solution / bad fits
"""
    data = extract_json(
        deepseek_chat(
            [
                {
                    "role": "system",
                    "content": (
                        "Respond with JSON only. Ground every org name in the research notes. "
                        "Empty arrays beat invented leads."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
        )
    )
    return data if isinstance(data, dict) else {}

def _default_google_queries(
    product: dict[str, Any], buyers: dict[str, Any]
) -> list[str]:
    """Fallback Google queries when the LLM omits google_queries."""
    orgs = _as_str_list(buyers.get("customer_org_types"))
    geos = _as_str_list(buyers.get("target_geographies")) or _as_str_list(
        product.get("target_geographies")
    )
    gaps = _as_str_list(buyers.get("opportunity_gaps"))
    org = orgs[0] if orgs else "businesses"
    geo = geos[0] if geos else ""
    gap = gaps[0] if gaps else "no website"
    category = str(product.get("product_category") or product.get("company_name") or "service")
    queries = [
        f"{org} {geo} directory list".strip(),
        f"{org} {geo} {gap}".strip(),
        f"best {org} in {geo}".strip() if geo else f"{org} association list",
        f"{category} customers {org} {geo}".strip(),
    ]
    return [q for q in queries if len(q.split()) >= 2][:4]

def _chain_draft_icp(
    url: str,
    product: dict[str, Any],
    buyers: dict[str, Any],
    *,
    page_text: str = "",
    language: str = "both",
    market: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Step 3: assemble final ICP for prospecting."""
    size_hint = (
        "You may copy an evidenced company_size from the buyer map / page."
        if page_states_headcount(page_text)
        else 'company_size MUST be "" - the page never stated headcount.'
    )
    market = market or {}
    prompt = f"""Merge product + buyer analysis + web research into a sales ICP.
Website: {url}
{EVIDENCE_ONLY}
{_language_guidance(language)}
{size_hint}
Product:
{json.dumps(product, ensure_ascii=False)}
Buyer map:
{json.dumps(buyers, ensure_ascii=False)}
Market research synthesis (from Google; may be empty):
{json.dumps(market, ensure_ascii=False)}
Rules:
- ICP must point at organizations that need this product/service, not vanity titles.
- For services, prioritize opportunity gaps (missing capability) over orgs that already bought a competitor.
- For custom software / AI development, software vendors and AI consultancies are not buyer segments by default; require evidence of a specific project or external capacity need.
- Keep unrelated use cases in separate qualification/search angles. Do not assume a company lacks AI, engineering, or operational capability because public profiles do not mention it.
- Encode unknown capability or pain as a qualification question, never as an asserted prospect fact.
- Keep roles inside those customer org types.
- Geographies only from evidence on the site / buyer map / research - else [].
- extra_criteria should encode org type + pains + opportunity gaps + disqualifiers; include observable qualification_signals.
- Never fill company_size with a default SME band.
- icp_rationale should explain the gap-based targeting in plain language (useful for demos/judges).
Return ONLY JSON:
- company_summary, company_name, product_description
- target_roles, target_industries, target_geographies
- company_size ("" unless evidenced), extra_criteria, icp_rationale, confidence (0-100)
- customer_org_types, pain_points, opportunity_gaps, qualification_signals
"""
    return extract_json(
        deepseek_chat(
            [
                {
                    "role": "system",
                    "content": "Respond with JSON only. No markdown. Empty fields beat invented ones.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
        )
    )

def create_icp_job(website_url: str, search_language: str = "both") -> dict[str, Any]:
    job_id = str(uuid4())
    job = {
        "id": job_id,
        "status": "running",
        "step": "validate",
        "step_label": ICP_FLOW_STEPS[0]["label"],
        "steps": ICP_FLOW_STEPS,
        "detail": "Making sure the link looks right…",
        "result": None,
        "error": None,
        "created_at": _now(),
        "updated_at": _now(),
    }
    with _lock:
        _icp_jobs[job_id] = job
    threading.Thread(
        target=_run_icp_job, args=(job_id, website_url, search_language), daemon=True
    ).start()
    return job

def get_icp_job(job_id: str) -> dict[str, Any] | None:
    with _lock:
        job = _icp_jobs.get(job_id)
        return dict(job) if job else None

def cancel_icp_job(job_id: str) -> dict[str, Any] | None:
    with _lock:
        job = _icp_jobs.get(job_id)
        if not job:
            return None
        if job.get("status") == "running":
            job.update(
                {
                    "status": "cancelled",
                    "detail": "Cancelled - you can start again anytime.",
                    "error": None,
                    "updated_at": _now(),
                }
            )
        return dict(job)

def _icp_job_cancelled(job_id: str) -> bool:
    with _lock:
        job = _icp_jobs.get(job_id) or {}
        return job.get("status") == "cancelled"

def _run_icp_job(job_id: str, website_url: str, search_language: str = "both") -> None:
    try:
        _set_icp_job(
            job_id,
            step="validate",
            step_label="Checking your website link",
            detail="Making sure the link looks right…",
        )
        url = normalize_website_url(website_url)
        time.sleep(0.4)
        if _icp_job_cancelled(job_id):
            return
        _set_icp_job(
            job_id,
            step="fetch",
            step_label="Opening and reading the site",
            detail=f"Loading {url} in a real browser (usually 30–60s for JavaScript sites)…",
        )
        def on_fetch_progress(msg: str) -> None:
            if _icp_job_cancelled(job_id):
                return
            _set_icp_job(
                job_id,
                step="fetch",
                step_label="Opening and reading the site",
                detail=msg,
            )
        page_text = fetch_website_text(url, on_progress=on_fetch_progress)
        if _icp_job_cancelled(job_id):
            return
        if len(page_text) < 40:
            raise RuntimeError(
                "Could not read enough content from that website. "
                "If it’s a JavaScript app, try again in a moment or use the homepage URL."
            )
        _set_icp_job(
            job_id,
            step="extract",
            step_label="Pulling out what you sell",
            detail=f"Scanned about {len(page_text):,} characters from the page…",
        )
        product = _chain_extract_product(url, page_text, language=search_language)
        phones = _extract_phones_from_text(page_text)
        if _icp_job_cancelled(job_id):
            return
        _set_icp_job(
            job_id,
            step="buyers",
            step_label="Figuring out who buys from you",
            detail="Mapping who has the problem your product solves…",
        )
        buyers = _chain_infer_buyers(
            product, page_text=page_text, language=search_language
        )
        if _icp_job_cancelled(job_id):
            return
        _set_icp_job(
            job_id,
            step="research",
            step_label="Scanning Google for who needs this",
            detail="Running Google searches for organizations that match the gap…",
        )
        def on_research_progress(msg: str) -> None:
            if _icp_job_cancelled(job_id):
                return
            _set_icp_job(
                job_id,
                step="research",
                step_label="Scanning Google for who needs this",
                detail=msg,
            )
        google_queries = _as_str_list(buyers.get("google_queries")) or _default_google_queries(
            product, buyers
        )
        research = google_research(
            google_queries, max_results_per=3, on_progress=on_research_progress
        )
        if _icp_job_cancelled(job_id):
            return
        market = synthesize_market_research(
            product, buyers, research, language=search_language
        )
        if _icp_job_cancelled(job_id):
            return
        _set_icp_job(
            job_id,
            step="draft",
            step_label="Drafting your ideal customer profile",
            detail="Writing a first ICP draft for you to refine…",
        )
        data = _chain_draft_icp(
            url,
            product,
            buyers,
            page_text=page_text,
            language=search_language,
            market=market,
        )
        if _icp_job_cancelled(job_id):
            return
        if not isinstance(data, dict):
            raise RuntimeError("Failed to build ICP from website")
        customer_orgs = _as_str_list(data.get("customer_org_types")) or _as_str_list(
            buyers.get("customer_org_types")
        )
        pains = _as_str_list(data.get("pain_points")) or _as_str_list(
            buyers.get("pain_points")
        )
        gaps = (
            _as_str_list(data.get("opportunity_gaps"))
            or _as_str_list(market.get("opportunity_gaps"))
            or _as_str_list(buyers.get("opportunity_gaps"))
        )
        extra = data.get("extra_criteria") or ""
        if customer_orgs and "organizations that need" not in extra.lower():
            extra = (
                (extra + " " if extra else "")
                + "Prioritize organizations like: "
                + ", ".join(customer_orgs[:6])
                + "."
            ).strip()
        if gaps:
            extra = (
                (extra + " " if extra else "")
                + "Opportunity gaps (prefer orgs missing these): "
                + "; ".join(gaps[:5])
                + "."
            ).strip()
        if pains:
            extra = (
                (extra + " " if extra else "")
                + "Likely needs: "
                + "; ".join(pains[:4])
                + "."
            ).strip()
        disq = _as_str_list(market.get("disqualifiers")) or _as_str_list(
            buyers.get("disqualifiers")
        )
        if disq:
            extra = (
                (extra + " " if extra else "")
                + "Avoid: "
                + "; ".join(disq[:4])
                + "."
            ).strip()
        example_orgs = market.get("example_organizations") or []
        if not isinstance(example_orgs, list):
            example_orgs = []
        result = {
            "website_url": url,
            "company_summary": data.get("company_summary")
            or product.get("company_summary")
            or "",
            "icp_rationale": data.get("icp_rationale")
            or market.get("market_summary")
            or "",
            "confidence": data.get("confidence"),
            "customer_org_types": customer_orgs,
            "pain_points": pains,
            "opportunity_gaps": gaps,
            "market_summary": market.get("market_summary") or "",
            "example_organizations": example_orgs[:8],
            "google_queries_used": research.get("queries") or google_queries,
            "contact_phones": phones,
            "icp": {
                "company_name": data.get("company_name")
                or product.get("company_name")
                or "",
                "product_description": data.get("product_description")
                or product.get("product_description")
                or "",
                "target_roles": _as_str_list(data.get("target_roles")),
                "target_industries": _as_str_list(data.get("target_industries")),
                "target_geographies": _as_str_list(data.get("target_geographies")),
                "company_size": sanitize_company_size(
                    data.get("company_size") or buyers.get("company_size") or "",
                    page_text=page_text,
                    require_page_evidence=True,
                ),
                "extra_criteria": extra,
                "customer_org_types": customer_orgs,
                "pain_points": pains,
                "opportunity_gaps": gaps,
                "search_language": search_language
                if search_language in {"english", "amharic", "both"}
                else "both",
            },
        }
        if _icp_job_cancelled(job_id):
            return
        _set_icp_job(
            job_id,
            status="completed",
            step="ready",
            step_label="Ready for your review",
            detail="ICP draft is ready - review and tweak anything that looks off.",
            result=result,
            error=None,
        )
    except Exception as exc:
        if _icp_job_cancelled(job_id):
            return
        log.exception("ICP job %s failed", job_id)
        _set_icp_job(job_id, status="failed", error=str(exc), detail=str(exc))

def define_icp_from_website(
    website_url: str, search_language: str = "both"
) -> dict[str, Any]:
    job = create_icp_job(website_url, search_language)
    job_id = job["id"]
    while True:
        current = get_icp_job(job_id)
        if not current:
            raise RuntimeError("ICP job disappeared")
        if current["status"] == "completed":
            return current["result"]
        if current["status"] == "failed":
            raise RuntimeError(current.get("error") or "ICP job failed")
        time.sleep(0.5)

def apify_actor_path(actor_id: str) -> str:
    """Apify REST expects username~actorName (not URL-encoded slash)."""
    return actor_id.strip().replace("/", "~")

def apify_run_actor(
    actor_id: str,
    run_input: dict[str, Any],
    wait_secs: int = 300,
    on_progress: Any | None = None,
    task_label: str = "Apify task",
) -> list[dict]:
    """Start an Apify actor and poll until done so UI progress stays alive."""
    if not APIFY_TOKEN or APIFY_TOKEN.startswith("apify_api_your"):
        raise ValueError("APIFY_API_TOKEN is not set")
    actor = apify_actor_path(actor_id)
    token_q = urllib.parse.quote(APIFY_TOKEN)
    log.info("Starting Apify actor %s (poll up to %ss)", actor, wait_secs)
    if on_progress:
        on_progress(f"Starting {task_label.lower()} in Apify.")
    # Do NOT block on waitForFinish - a stuck HTTP wait looks like a hang in the UI.
    start = _http_json(
        "POST",
        f"https://api.apify.com/v2/acts/{actor}/runs?token={token_q}",
        run_input,
        timeout=60,
    )
    run = start.get("data") or start
    run_id = (run.get("id") or "").strip()
    if not run_id:
        raise RuntimeError(f"Apify did not return a run id: {run}")
    deadline = time.time() + max(30, wait_secs)
    last_status = (run.get("status") or "READY").upper()
    started = time.time()
    while time.time() < deadline:
        status = (run.get("status") or "").upper()
        elapsed = int(time.time() - started)
        if on_progress:
            if status in ("READY", "PENDING"):
                on_progress(f"Queued in Apify’s browser pool… {elapsed}s (normal)")
            elif status == "RUNNING":
                tip = (
                    "almost there"
                    if elapsed >= 45
                    else "typical for JavaScript sites"
                    if elapsed >= 20
                    else "normal"
                )
                on_progress(f"Rendering in a real browser… {elapsed}s ({tip})")
            else:
                on_progress(f"{task_label}: {status.lower()}… {elapsed}s")
        if status in ("SUCCEEDED", "SUCCEEDED_AND_WARNINGS"):
            break
        if status in ("FAILED", "ABORTED", "TIMED-OUT"):
            raise RuntimeError(f"Apify run {status}: {run.get('statusMessage') or run}")
        time.sleep(2.5)
        run = _http_json(
            "GET",
            f"https://api.apify.com/v2/actor-runs/{run_id}?token={token_q}",
            timeout=30,
        )
        run = run.get("data") or run
        last_status = (run.get("status") or last_status).upper()
    else:
        raise RuntimeError(
            f"Apify run timed out after {wait_secs}s (last status={last_status}). "
            "Try again - JavaScript-heavy sites sometimes need a second pass."
        )
    dataset_id = (run.get("defaultDatasetId") or "").strip()
    if not dataset_id:
        return []
    if on_progress:
        on_progress(f"Downloading results from {task_label.lower()}.")
    items = _http_json(
        "GET",
        f"https://api.apify.com/v2/datasets/{dataset_id}/items?token={token_q}&format=json",
        timeout=120,
    )
    return items if isinstance(items, list) else []

def map_headcount(size: str | None) -> list[str]:
    if not size:
        return []
    key = size.strip()
    if key in _HEADCOUNT:
        return _HEADCOUNT[key]
    for known, codes in _HEADCOUNT.items():
        if known in key:
            return codes
    return []

def page_states_headcount(page_text: str) -> bool:
    return bool(_HEADCOUNT_MENTION_RE.search(page_text or ""))

def sanitize_company_size(
    value: Any, *, page_text: str = "", require_page_evidence: bool = False
) -> str:
    """Keep size only when it looks like an explicit band; drop guesses unless evidenced."""
    raw = str(value or "").strip()
    if not raw:
        return ""
    if require_page_evidence and not page_states_headcount(page_text):
        return ""
    soft = raw.lower().strip()
    if soft in {
        "smb",
        "sme",
        "startup",
        "start-up",
        "mid-market",
        "midmarket",
        "enterprise",
        "small",
        "medium",
        "large",
    }:
        return ""
    band_m = re.search(r"(\d+)\s*[-–-]\s*(\d+)", raw)
    if band_m:
        return f"{band_m.group(1)}-{band_m.group(2)}"
    plus_m = re.search(r"(\d+)\s*\+", raw)
    if plus_m:
        return f"{plus_m.group(1)}+"
    return ""

def strip_assumed_headcount(
    apify_search: dict[str, Any], icp: dict[str, Any]
) -> dict[str, Any]:
    """Never apply LinkedIn headcount filters unless ICP company_size was set on purpose."""
    out = dict(apify_search or {})
    size = sanitize_company_size(icp.get("company_size") or "")
    if not size:
        out.pop("companyHeadcount", None)
    else:
        mapped = map_headcount(size)
        if mapped:
            out["companyHeadcount"] = mapped
        else:
            out.pop("companyHeadcount", None)
    return out

def refine_icp(
    icp: dict[str, Any],
    *,
    market_notes: str = "",
    example_orgs: list[Any] | None = None,
) -> dict[str, Any]:
    size = sanitize_company_size(icp.get("company_size") or "")
    language = icp.get("search_language") or "both"
    orgs_blob = json.dumps(example_orgs or [], ensure_ascii=False)[:2000]
    prompt = f"""You prepare a LinkedIn people search that finds people inside organizations which need this product/service.
{EVIDENCE_ONLY}
{_language_guidance(language)}
Return ONLY JSON:
summary, must_have, nice_to_have, search_queries (2-4), exclusion_notes,
google_queries (1-3 Google searches that widen discovery when LinkedIn is thin),
apify_search object with:
  searchQuery (role + customer-org-type + geography, e.g. "school principal Ethiopia" or "hotel owner Addis Ababa"),
  currentJobTitles (max 5),
  locations (full country names),
  companyHeadcount (ONLY if ICP company_size is non-empty; else omit or []). Codes: B 1-10, C 11-50, D 51-200, E 201-500, F 501-1000, G 1001-5000
Rules:
- Optimize for customer organizations that would buy/adopt - especially those with opportunity gaps.
- For custom software or AI services, treat software/AI providers as peers or competitors unless public evidence shows a defined project or external delivery need.
- Do not turn missing public information into a claim that the company lacks a capability. Use observable qualification signals and preserve unknowns.
- If the ICP mixes unrelated use cases, search one coherent buyer segment per query; do not blend them into a generic tech search.
- searchQuery MUST include the customer org type or industry when relevant.
- Prefer titles that own the problem / budget for this product category.
- Do not broaden geography beyond the ICP.
- Exclude lookalike orgs that already have the solution (see extra_criteria / disqualifiers).
- If company_size is empty, do NOT invent companyHeadcount. Leave it out.
- If example organizations are listed, bias search_queries toward similar roles/org types (do not require exact company name matches on LinkedIn).
- Build search_queries in the selected search language. For "both", include natural English and Amharic variants; keep apify_search.searchQuery as the strongest single query.
ICP:
company: {icp.get("company_name")}
product: {icp.get("product_description")}
roles: {icp.get("target_roles")}
industries: {icp.get("target_industries")}
geographies: {icp.get("target_geographies")}
company_size: {size or "(unknown - do not invent)"}
customer_org_types: {icp.get("customer_org_types")}
pain_points: {icp.get("pain_points")}
opportunity_gaps: {icp.get("opportunity_gaps")}
extra: {icp.get("extra_criteria")}
Example organizations from Google research (may be empty):
{orgs_blob}
Market notes (may be empty):
\"\"\"
{(market_notes or "")[:4000]}
\"\"\"
Learnings from past successful / failed talks (apply when refining search angles):
{_kb_prompt_block(8)}
"""
    content = deepseek_chat(
        [
            {
                "role": "system",
                "content": (
                    "Respond with JSON only. Match prospects to organizations that need the product "
                    "(gap-based when selling a service). Never invent headcount. "
                    "Use past talk learnings to bias search toward what worked."
                ),
            },
            {"role": "user", "content": prompt},
        ]
    )
    brief = extract_json(content)
    if not isinstance(brief, dict):
        return {}
    apify_search = (
        brief.get("apify_search") if isinstance(brief.get("apify_search"), dict) else {}
    )
    brief["apify_search"] = strip_assumed_headcount(
        apify_search, {**icp, "company_size": size}
    )
    return brief

def normalize_profile(raw: dict[str, Any]) -> dict[str, Any]:
    first = raw.get("firstName") or ""
    last = raw.get("lastName") or ""
    name = raw.get("fullName") or f"{first} {last}".strip() or None
    company = raw.get("companyName") or raw.get("company")
    title = raw.get("headline") or raw.get("jobTitle")
    current = raw.get("currentPosition") or raw.get("currentPositions")
    position_description = ""
    company_industry = raw.get("industry") or ""
    company_description = ""
    if isinstance(current, list) and current:
        pos = current[0] or {}
        company = (
            company or pos.get("companyName") or (pos.get("company") or {}).get("name")
        )
        title = pos.get("position") or pos.get("title") or title
        company_info = (
            pos.get("company") if isinstance(pos.get("company"), dict) else {}
        )
        position_description = pos.get("description") or ""
        company_industry = company_info.get("industry") or company_industry
        company_description = company_info.get("description") or ""
    elif isinstance(current, dict):
        company = company or current.get("companyName")
        title = current.get("position") or title
        company_info = (
            current.get("company") if isinstance(current.get("company"), dict) else {}
        )
        position_description = current.get("description") or ""
        company_industry = company_info.get("industry") or company_industry
        company_description = company_info.get("description") or ""
    location = raw.get("addressWithCountry") or raw.get("location")
    if isinstance(location, dict):
        location = (
            location.get("linkedinText")
            or (location.get("parsed") or {}).get("text")
            or location.get("countryFull")
        )
    return {
        "fullName": name,
        "headline": title,
        "company": company,
        "location": location,
        "linkedinUrl": _linkedin_profile_url(
            raw.get("linkedinUrl") or raw.get("profileUrl") or raw.get("url")
        )
        or None,
        "phone": _extract_phone_from_profile(raw),
        "email": _extract_email_from_profile(raw),
        "sourceKind": raw.get("sourceKind") or "",
        "sourceUrl": raw.get("sourceUrl") or "",
        "sourceTitle": raw.get("sourceTitle") or "",
        "leadKind": raw.get("leadKind") or "",
        "website": raw.get("website") or "",
        "industry": company_industry
        if not isinstance(company_industry, dict)
        else company_industry.get("name"),
        "profileSummary": (raw.get("about") or raw.get("summary") or "")[:1200],
        "currentRoleDescription": str(position_description)[:1000],
        "companyDescription": str(company_description)[:1000],
        "companyResearch": raw.get("companyResearch") or [],
    }
_FIT_BREAKDOWN_MAX = {
    "role_authority": 25,
    "product_use_case": 35,
    "industry_market": 20,
    "geography": 10,
    "evidence_quality": 10,
}

def _validated_fit_breakdown(value: Any) -> tuple[dict[str, int], int]:
    raw_breakdown = value if isinstance(value, dict) else {}
    breakdown: dict[str, int] = {}
    for factor, maximum in _FIT_BREAKDOWN_MAX.items():
        try:
            score = round(float(raw_breakdown.get(factor, 0)))
        except (TypeError, ValueError):
            score = 0
        breakdown[factor] = max(0, min(maximum, score))
    return breakdown, sum(breakdown.values())

def _compact_profile_for_score(raw: dict[str, Any]) -> dict[str, Any]:
    row = normalize_profile(raw)
    row.pop("phone", None)
    research = []
    for item in (row.get("companyResearch") or [])[:2]:
        if not isinstance(item, dict):
            continue
        research.append({
            "title": item.get("title"),
            "url": item.get("url"),
            "excerpt": str(item.get("excerpt") or "")[:500],
        })
    row["companyResearch"] = research
    return row

def _prospect_from_score(
    item: dict[str, Any], raw: dict[str, Any]
) -> dict[str, Any]:
    norm = normalize_profile(raw) if raw else {}
    breakdown, score = _validated_fit_breakdown(item.get("fit_breakdown"))
    return {
        "name": item.get("name") or norm.get("fullName"),
        "title": item.get("title") or norm.get("headline"),
        "company": item.get("company") or norm.get("company"),
        "linkedin_url": item.get("linkedin_url") or norm.get("linkedinUrl"),
        "location": item.get("location") or norm.get("location"),
        "phone": norm.get("phone"),
        "email": norm.get("email"),
        "fit_score": score,
        "fit_reason": item.get("fit_reason"),
        "fit_breakdown": breakdown,
        "fit_evidence": _as_str_list(item.get("fit_evidence")),
        "fit_gaps": _as_str_list(item.get("fit_gaps")),
        "company_research": norm.get("companyResearch") or [],
        "source_kind": norm.get("sourceKind") or "",
        "source_url": norm.get("sourceUrl") or "",
        "source_title": norm.get("sourceTitle") or "",
        "lead_kind": norm.get("leadKind") or "",
        "website": norm.get("website") or "",
        "raw": raw,
    }

def _unscored_prospect(raw: dict[str, Any]) -> dict[str, Any]:
    norm = normalize_profile(raw)
    return {
        "name": norm.get("fullName"),
        "title": norm.get("headline"),
        "company": norm.get("company"),
        "linkedin_url": norm.get("linkedinUrl"),
        "location": norm.get("location"),
        "phone": norm.get("phone"),
        "email": norm.get("email"),
        "fit_score": None,
        "fit_reason": "Profile found. The fit score could not be read, so review this person manually.",
        "fit_breakdown": {},
        "fit_evidence": [],
        "fit_gaps": ["Fit score unavailable"],
        "company_research": norm.get("companyResearch") or [],
        "source_kind": norm.get("sourceKind") or "",
        "source_url": norm.get("sourceUrl") or "",
        "source_title": norm.get("sourceTitle") or "",
        "lead_kind": norm.get("leadKind") or "",
        "website": norm.get("website") or "",
        "raw": raw,
    }

def _score_profile_batch(
    icp: dict[str, Any], profiles: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    compact = [_compact_profile_for_score(p) for p in profiles]
    language = icp.get("search_language") or "both"
    prompt = f"""Evaluate each person against the ICP and score buying fit conservatively. A person may come from LinkedIn or from a public website, directory, or news page. A row with leadKind company is a LinkedIn company page, not a person: score that organization as the buyer, keep the company name as the name, and do not invent an employee. Use only the printed evidence.
{EVIDENCE_ONLY}
{_language_guidance(language, output_language="English")}
Return ONLY a JSON array. For each profile include:
name, title, company, linkedin_url, location,
fit_breakdown (object with integer scores for role_authority 0-25, product_use_case 0-35, industry_market 0-20, geography 0-10, evidence_quality 0-10),
fit_evidence (array of 1-3 short facts directly supported by the profile - quote/paraphrase only what is there),
fit_gaps (array of 0-3 important unknowns or mismatches - prefer listing unknowns over inventing answers),
fit_reason (one or two sentences explaining the strongest evidence and the main caveat).
Company research packets are search leads, not automatically verified facts. Confirm that each source is about the exact company using its name, location, industry, and profile description. Use only relevant, source-supported statements; leave the use case unknown when sources are ambiguous or unrelated. The application retains the source URLs alongside the prospect.
Scoring rules (product-agnostic):
- The app will sum fit_breakdown; do not invent a separate inflated total.
- role_authority: can this person influence buying/adoption of THIS product category inside their org?
- product_use_case: does their organization look like it has the problem the product solves OR the opportunity gap in the ICP?
  Prefer customer org types + opportunity_gaps (e.g. website agency → hotel/clinic without a real web presence).
  A fancy title at an unrelated company scores low here. Orgs that already clearly have the solution score lower for service sellers.
- For custom software / AI development services, software vendors and AI consultancies are not buyers by default. Score them low unless there is evidence of a defined external project, delivery-capacity gap, outsourcing need, or relevant operational workflow.
- A missing mention of AI, engineering staff, budget, or manual work is unknown, not evidence that the capability/problem is absent. Never assert "no in-house AI team" or similar without a source.
- A strong fit requires both a relevant role and evidence of a relevant use case or qualification signal; CEO/founder title plus geography alone is not enough.
- industry_market: match ICP industries / customer_org_types. Generic "tech/SaaS" is adjacent unless the use case is clearly there.
- geography: current location vs target geographies. If location missing, score low and note the gap - do not assume.
- evidence_quality: specificity of profile evidence; sparse profiles score lower (common in some markets - note the gap, don't invent).
- Never invent budgets, headcount, company size, or product need. If ICP company_size is empty, do not judge size.
- Strong matches work at organizations that would buy this product AND hold a relevant role.
ICP:
company: {icp.get("company_name")}
product: {icp.get("product_description")}
roles: {icp.get("target_roles")}
industries: {icp.get("target_industries")}
geographies: {icp.get("target_geographies")}
company_size: {sanitize_company_size(icp.get("company_size") or "") or "(unknown - do not assume)"}
customer_org_types: {icp.get("customer_org_types")}
pain_points: {icp.get("pain_points")}
opportunity_gaps: {icp.get("opportunity_gaps")}
extra: {icp.get("extra_criteria")}
Learnings from past talks (weight profiles that match what worked before):
{_kb_prompt_block(8)}
Profiles (including linked candidate-company research packets where available):
{json.dumps(compact, ensure_ascii=False)}
"""
    content = deepseek_chat(
        [
            {
                "role": "system",
                "content": "Respond with a JSON array only. No markdown. Do not invent facts; put unknowns in fit_gaps. Prefer profiles that match proven talk patterns when evidence supports it.",
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
    )
    data = extract_json(content)
    if not isinstance(data, list):
        data = data.get("prospects", []) if isinstance(data, dict) else []
    out = []
    for i, item in enumerate(data):
        if not isinstance(item, dict):
            continue
        raw = profiles[i] if i < len(profiles) else {}
        out.append(_prospect_from_score(item, raw))
    if len(out) < len(profiles):
        for raw in profiles[len(out) :]:
            out.append(_unscored_prospect(raw))
    return out

def score_prospects(
    icp: dict[str, Any], profiles: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    if not profiles:
        return []
    batches = [profiles[i : i + 4] for i in range(0, len(profiles), 4)]

    def score_once(batch: list[dict[str, Any]]) -> list[dict[str, Any]]:
        try:
            return _score_profile_batch(icp, batch)
        except Exception as exc:
            log.warning("Score batch failed for %s profiles: %s", len(batch), exc)
            try:
                return _score_profile_batch(icp, batch)
            except Exception as retry_exc:
                log.warning("Score batch retry failed: %s", retry_exc)
                return [_unscored_prospect(profile) for profile in batch]

    if len(batches) == 1:
        scored = score_once(batches[0])
    else:
        with ThreadPoolExecutor(max_workers=min(3, len(batches))) as pool:
            scored_batches = list(pool.map(score_once, batches))
        scored = [prospect for batch in scored_batches for prospect in batch]
    scored.sort(key=lambda prospect: prospect.get("fit_score") or 0, reverse=True)
    return scored

def _heuristic_contact_gate(prospect: dict[str, Any]) -> dict[str, Any]:
    """LeadFlow-style readiness checks before AI guidance."""
    missing: list[str] = []
    score = int(prospect.get("fit_score") or 0)
    has_identity = bool(
        prospect.get("name") and (prospect.get("title") or prospect.get("company"))
    )
    has_company = bool(prospect.get("company"))
    has_channel = bool(
        prospect.get("linkedin_url") or prospect.get("phone") or prospect.get("email")
    )
    has_evidence = bool(prospect.get("fit_evidence"))
    if not has_identity:
        missing.append("Clear name + role/company")
    if not has_company:
        missing.append("Current company / school / org")
    if score < CONTACT_READY_MIN_SCORE:
        missing.append(f"Fit score at least {CONTACT_READY_MIN_SCORE} (now {score})")
    if not has_channel:
        missing.append("A contact channel (LinkedIn, phone, or email)")
    if not has_evidence:
        missing.append("Concrete profile evidence for personalization")
    if prospect.get("fit_gaps"):
        if score < CONTACT_READY_MIN_SCORE + 10:
            for gap in _as_str_list(prospect.get("fit_gaps"))[:2]:
                missing.append(f"Unresolved: {gap}")
    return {
        "has_identity": has_identity,
        "has_company": has_company,
        "has_channel": has_channel,
        "has_evidence": has_evidence,
        "fit_ok": score >= CONTACT_READY_MIN_SCORE,
        "missing_info": missing,
        "contact_ready": len(missing) == 0,
    }

def build_contact_playbooks(
    icp: dict[str, Any], prospects: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """OpenAI (guide) drafts how to contact - only when enough info exists (LeadFlow pattern)."""
    if not prospects:
        return prospects
    gated = []
    for p in prospects:
        gate = _heuristic_contact_gate(p)
        gated.append({**p, "contact_gate": gate})
    payload = []
    for p in gated:
        payload.append(
            {
                "name": p.get("name"),
                "title": p.get("title"),
                "company": p.get("company"),
                "location": p.get("location"),
                "linkedin_url": p.get("linkedin_url"),
                "phone": p.get("phone"),
                "email": p.get("email"),
                "fit_score": p.get("fit_score"),
                "fit_reason": p.get("fit_reason"),
                "fit_evidence": p.get("fit_evidence"),
                "fit_gaps": p.get("fit_gaps"),
                "contact_gate": p.get("contact_gate"),
            }
        )
    language = icp.get("search_language") or "both"
    prompt = f"""You are a B2B sales coach (LeadFlow-style contact enrichment + fit guidance).
For each prospect, decide if we have ENOUGH information to contact them now.
If not ready, do NOT invent facts - list what to research next.
If ready, explain the best channel and how to open the conversation.
{EVIDENCE_ONLY}
{_language_guidance(language, output_language="English")}
Seller ICP:
company: {icp.get("company_name")}
product: {icp.get("product_description")}
roles: {icp.get("target_roles")}
industries: {icp.get("target_industries")}
geographies: {icp.get("target_geographies")}
customer_org_types: {icp.get("customer_org_types")}
pain_points: {icp.get("pain_points")}
extra: {icp.get("extra_criteria")}
Learnings from past talks (reuse angles/tones that worked; avoid what failed):
{_kb_prompt_block(8)}
Prospects JSON:
{json.dumps(payload, ensure_ascii=False)}
Return ONLY a JSON array aligned 1:1 with prospects. Each item:
{{
  "contact_ready": boolean,
  "readiness_score": 0-100,
  "sales_readiness": "ready"|"nurture"|"research_more",
  "recommended_channel": "linkedin"|"phone"|"email"|"wait",
  "missing_info": string[],
  "recommended_next_steps": string[],
  "sales_strategy": {{
    "recommended_approach": string,
    "key_value_propositions": string[],
    "primary_pain_points_to_address": string[],
    "decision_maker_focus": string,
    "timeline_considerations": string
  }},
  "talking_points": string[],
  "opener": string  // short first message for the recommended channel; empty if not ready
}}
Rules:
- If contact_gate.contact_ready is false, set contact_ready=false and sales_readiness="research_more".
- Never invent phone/email. Only recommend channels that exist on the prospect.
- Prefer LinkedIn when phone/email are missing.
- Write the opener in Amharic when search_language is amharic. When it is both, provide concise English and Amharic opener versions. Keep other structured guidance in English.
- Opener must reference real evidence from fit_evidence / role / org - no generic spam.
- Ban fake familiarity: no "I noticed", no invented metrics, no assumed company size or student/employee counts.
- Talking points must be grounded in profile evidence or stated product pains - not guesses.
"""
    try:
        content = openai_guide_chat(
            [
                {
                    "role": "system",
                    "content": "Respond with a JSON array only. No markdown. Do not invent facts about the prospect.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.25,
        )
        guides = extract_json(content)
        if not isinstance(guides, list):
            guides = []
    except Exception as exc:
        log.warning("Contact playbook guidance failed: %s", exc)
        guides = []
    out: list[dict[str, Any]] = []
    for i, p in enumerate(gated):
        gate = p.get("contact_gate") or {}
        guide = guides[i] if i < len(guides) and isinstance(guides[i], dict) else {}
        ready = bool(guide.get("contact_ready", gate.get("contact_ready")))
        if not gate.get("contact_ready"):
            ready = False
        channel = guide.get("recommended_channel") or (
            "wait" if not ready else "linkedin"
        )
        if channel == "phone" and not p.get("phone"):
            channel = (
                "linkedin"
                if p.get("linkedin_url")
                else ("email" if p.get("email") else "wait")
            )
        if channel == "email" and not p.get("email"):
            channel = (
                "linkedin"
                if p.get("linkedin_url")
                else ("phone" if p.get("phone") else "wait")
            )
        if channel == "linkedin" and not p.get("linkedin_url"):
            channel = (
                "email"
                if p.get("email")
                else ("phone" if p.get("phone") else "wait")
            )
        missing = _as_str_list(guide.get("missing_info")) or _as_str_list(
            gate.get("missing_info")
        )
        strategy = (
            guide.get("sales_strategy")
            if isinstance(guide.get("sales_strategy"), dict)
            else {}
        )
        out.append(
            {
                **{k: v for k, v in p.items() if k != "contact_gate" and k != "raw"},
                "raw": p.get("raw"),
                "contact_ready": ready,
                "readiness_score": guide.get("readiness_score"),
                "sales_readiness": guide.get("sales_readiness")
                or ("ready" if ready else "research_more"),
                "recommended_channel": channel if ready else "wait",
                "missing_info": missing,
                "recommended_next_steps": _as_str_list(
                    guide.get("recommended_next_steps")
                ),
                "sales_strategy": {
                    "recommended_approach": strategy.get("recommended_approach"),
                    "key_value_propositions": _as_str_list(
                        strategy.get("key_value_propositions")
                    ),
                    "primary_pain_points_to_address": _as_str_list(
                        strategy.get("primary_pain_points_to_address")
                    ),
                    "decision_maker_focus": strategy.get("decision_maker_focus"),
                    "timeline_considerations": strategy.get("timeline_considerations"),
                },
                "talking_points": _as_str_list(guide.get("talking_points")),
                "opener": (guide.get("opener") or "") if ready else "",
            }
        )
    out.sort(
        key=lambda x: (x.get("contact_ready") is True, x.get("fit_score") or 0),
        reverse=True,
    )
    return out

def build_search_input(icp: dict[str, Any], brief: dict[str, Any]) -> dict[str, Any]:
    apify_search = brief.get("apify_search") or {}
    roles = apify_search.get("currentJobTitles") or icp.get("target_roles") or []
    locations = apify_search.get("locations") or icp.get("target_geographies") or []
    search_query = apify_search.get("searchQuery")
    if not search_query:
        queries = brief.get("search_queries") or []
        search_query = queries[0] if queries else None
    if not search_query:
        org = (_as_str_list(icp.get("customer_org_types")) or [""])[0]
        role = roles[0] if roles else "decision maker"
        geo = locations[0] if locations else ""
        search_query = " ".join(x for x in [role, org, geo] if x).strip() or role
    max_items = int(icp.get("max_items") or DEFAULT_MAX)
    size = sanitize_company_size(icp.get("company_size") or "")
    headcount = map_headcount(size) if size else []
    run_input: dict[str, Any] = {
        "profileScraperMode": SCRAPER_MODE,
        "searchQuery": search_query,
        "maxItems": max_items,
        "currentJobTitles": [r for r in roles if r][:5],
        "locations": [g for g in locations if g],
    }
    if headcount:
        run_input["companyHeadcount"] = headcount
    return {k: v for k, v in run_input.items() if v not in (None, [], "")}

def build_company_search_input(icp: dict[str, Any], brief: dict[str, Any]) -> dict[str, Any]:
    """Search LinkedIn company pages, separate from personal profiles."""
    apify_search = brief.get("apify_search") or {}
    locations = apify_search.get("locations") or icp.get("target_geographies") or []
    orgs = _as_str_list(icp.get("customer_org_types")) or _as_str_list(
        icp.get("target_industries")
    )
    org = orgs[0] if orgs else ""
    geo = locations[0] if locations else ""
    search_query = " ".join(part for part in (org, geo) if str(part).strip()).strip()
    if not search_query:
        search_query = str(apify_search.get("searchQuery") or "").strip()
    company_max = min(int(icp.get("max_items") or DEFAULT_MAX), 10)
    run_input: dict[str, Any] = {
        "scraperMode": "short",
        "searchQuery": search_query,
        "maxItems": max(1, company_max),
        "locations": [place for place in locations if place],
    }
    return {k: v for k, v in run_input.items() if v not in (None, [], "")}

def linkedin_company_profiles(items: list[Any]) -> list[dict[str, Any]]:
    """Turn LinkedIn company pages into leads. Personal /in/ profiles are skipped."""
    profiles: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in items or []:
        if not isinstance(raw, dict):
            continue
        url = str(raw.get("linkedinUrl") or raw.get("url") or "").strip()
        if "/in/" in url.lower():
            continue
        name = " ".join(str(raw.get("name") or raw.get("companyName") or "").split())
        if len(name) < 2:
            continue
        key = _norm_linkedin(url) or _norm_company(name)
        if not key or key in seen:
            continue
        seen.add(key)
        location = raw.get("location") or raw.get("locations")
        if isinstance(location, dict):
            location = (
                location.get("linkedinText")
                or (location.get("parsed") or {}).get("text")
                or location.get("countryFull")
                or ""
            )
        elif isinstance(location, list) and location:
            first = location[0] if isinstance(location[0], dict) else {}
            parsed = first.get("parsed") if isinstance(first.get("parsed"), dict) else {}
            location = parsed.get("text") or first.get("city") or ""
        else:
            location = str(location or "")
        industry = raw.get("industry") or raw.get("industries") or ""
        if isinstance(industry, list):
            industry = ", ".join(str(part) for part in industry if str(part).strip())
        elif isinstance(industry, dict):
            industry = industry.get("name") or ""
        description = " ".join(
            str(raw.get("description") or raw.get("summary") or raw.get("tagline") or "").split()
        )[:1200]
        if isinstance(raw.get("employeeCount"), int):
            description = f"{description} LinkedIn employee count: {raw['employeeCount']}".strip()
        website = str(raw.get("website") or "").strip()
        if website and not website.startswith(("http://", "https://")):
            website = ""
        phone = str(raw.get("phone") or "").strip()
        email = ""
        email_match = _EMAIL_RE.search(description)
        if email_match:
            email = email_match.group(0)
        research = []
        if url:
            research.append(
                {
                    "title": name,
                    "url": url,
                    "query": "linkedin_company",
                    "excerpt": description[:400] or str(industry),
                }
            )
        if website:
            research.append(
                {
                    "title": f"{name} website",
                    "url": website,
                    "query": "company_website",
                    "excerpt": description[:400],
                }
            )
        profiles.append(
            {
                "fullName": name,
                "headline": "Company account",
                "companyName": name,
                "location": " ".join(str(location).split())[:160],
                "linkedinUrl": url,
                "about": description,
                "industry": str(industry)[:160],
                "website": website,
                "phone": phone,
                "email": email,
                "leadKind": "company",
                "discoverySource": "linkedin_company",
                "sourceKind": "linkedin_company",
                "sourceUrl": url,
                "sourceTitle": name,
                "companyResearch": research[:2],
            }
        )
    return profiles

def _prospect_fit(p: dict[str, Any]) -> int:
    try:
        return int(p.get("fit_score") or 0)
    except (TypeError, ValueError):
        return 0

def _strong_lead_count(
    prospects: list[dict[str, Any]], threshold: int = WEAK_FIT_THRESHOLD
) -> int:
    return sum(1 for p in prospects if _prospect_fit(p) >= threshold)

def _needs_stronger_leads(
    prospects: list[dict[str, Any]],
    *,
    want: int,
    threshold: int = WEAK_FIT_THRESHOLD,
) -> bool:
    """True when the batch is too weak - widen research for better matches."""
    if not prospects:
        return True
    best = max((_prospect_fit(p) for p in prospects), default=0)
    if best < threshold:
        return True
    min_strong = max(1, min(3, want // 2 or 1))
    return _strong_lead_count(prospects, threshold) < min_strong

def widen_search_strategy(
    icp: dict[str, Any],
    brief: dict[str, Any],
    weak_prospects: list[dict[str, Any]],
    *,
    language: str = "both",
    round_num: int = 1,
) -> dict[str, Any]:
    """Propose alternate Google + LinkedIn angles when first-pass fits are weak."""
    sample = [
        {
            "name": p.get("name"),
            "title": p.get("title"),
            "company": p.get("company"),
            "fit_score": p.get("fit_score"),
            "fit_reason": p.get("fit_reason"),
            "fit_gaps": p.get("fit_gaps"),
        }
        for p in (weak_prospects or [])[:8]
    ]
    prompt = f"""The first prospecting pass returned weak fits (under {WEAK_FIT_THRESHOLD}/100).
Propose an alternate, better-targeted second-pass strategy to find stronger buyers for this offer.
{_language_guidance(language)}
Round: {round_num}
ICP:
company: {icp.get("company_name")}
product: {icp.get("product_description")}
roles: {icp.get("target_roles")}
org_types: {icp.get("customer_org_types")}
geographies: {icp.get("target_geographies")}
opportunity_gaps: {icp.get("opportunity_gaps")}
extra: {icp.get("extra_criteria")}
Previous brief summary: {brief.get("summary")}
Previous searchQuery: {(brief.get("apify_search") or {}).get("searchQuery")}
Previous search_queries: {brief.get("search_queries")}
Weak / middling results (learn what to avoid or re-angle):
{json.dumps(sample, ensure_ascii=False)}
Treat observed result evidence as constraints: do not repeat software/AI vendors that appear self-sufficient, and do not infer missing capability from silence. Seek public qualification signals tied to a defined project or operational workflow. Prefer a coherent buyer segment over broadening titles or geography.
Return ONLY JSON:
- reason (1 sentence: why the first pass was weak)
- google_queries (2-3 NEW Google queries that surface better org types / gaps)
- search_queries (2-3 NEW LinkedIn people-search phrases)
- apify_search: {{
    searchQuery (different angle than before),
    currentJobTitles (max 5, may swap adjacent buyer titles),
    locations (stay within ICP geos)
  }}
- avoid_notes (what not to chase again)
"""
    data = extract_json(
        deepseek_chat(
            [
                {
                    "role": "system",
                    "content": (
                        "Respond with JSON only. Change the search angle meaningfully. "
                        "Do not invent geography or headcount. Prefer opportunity-gap buyers."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.35,
        )
    )
    if not isinstance(data, dict):
        return {}
    apify_search = (
        data.get("apify_search") if isinstance(data.get("apify_search"), dict) else {}
    )
    data["apify_search"] = strip_assumed_headcount(apify_search, icp)
    return data

def _profile_key(p: dict[str, Any]) -> str:
    return str(
        p.get("linkedinUrl")
        or p.get("linkedin_url")
        or p.get("id")
        or p.get("publicIdentifier")
        or ""
    )

def _merge_unique_profiles(
    existing: list[dict[str, Any]], extra: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    seen = {_profile_key(p) for p in existing if _profile_key(p)}
    out = list(existing)
    for p in extra:
        key = _profile_key(p) or str(id(p))
        if key in seen:
            continue
        seen.add(key)
        out.append(p)
    return out

def _merge_prospects_by_fit(
    batches: list[list[dict[str, Any]]], *, limit: int
) -> list[dict[str, Any]]:
    by_key: dict[str, dict[str, Any]] = {}
    for batch in batches:
        for p in batch or []:
            key = str(
                p.get("linkedin_url") or p.get("name") or ""
            ).strip().lower() or str(id(p))
            prev = by_key.get(key)
            if not prev or _prospect_fit(p) >= _prospect_fit(prev):
                by_key[key] = p
    merged = list(by_key.values())
    merged.sort(key=lambda x: _prospect_fit(x), reverse=True)
    return merged[:limit]

def _run_for_store(run: dict[str, Any]) -> dict[str, Any]:
    """Persist run without bulky raw Apify blobs."""
    out = dict(run)
    cleaned = []
    for p in run.get("prospects") or []:
        if isinstance(p, dict):
            cleaned.append({k: v for k, v in p.items() if k != "raw"})
        else:
            cleaned.append(p)
    out["prospects"] = cleaned
    return out

def _persist_run(run: dict[str, Any]) -> None:
    try:
        store.put_run(_run_for_store(run))
    except Exception as exc:
        log.warning("Could not persist run %s: %s", run.get("id"), exc)

def _set_run_progress(run_id: str, step: str, detail: str) -> None:
    with _lock:
        run = _runs.get(run_id)
        if not run:
            return
        run["progress"] = {"step": step, "detail": detail, "updated_at": _now()}
        run["updated_at"] = _now()
        _persist_run(run)

def execute_run(run_id: str) -> None:
    with _lock:
        run = _runs.get(run_id)
        if not run:
            stored = store.get_run(run_id)
            if not stored:
                return
            _runs[run_id] = stored
            run = stored
        run["status"] = "running"
        run["progress"] = {
            "step": "plan",
            "detail": "Preparing a search across websites, directories, news, and LinkedIn.",
            "updated_at": _now(),
        }
        run["updated_at"] = _now()
        icp = run["icp"]
        exclude_previous_for_icp = bool(run.get("exclude_previous_for_icp"))
        _persist_run(run)
    prior_exclusions = {"people": set(), "linkedins": set()}
    try:
        if exclude_previous_for_icp:
            prior_exclusions = prior_icp_exclusion_sets(icp, current_run_id=run_id)
        gaps_ready = _as_str_list(icp.get("opportunity_gaps"))
        if gaps_ready:
            _set_run_progress(
                run_id,
                "plan",
                "Using the customer profile you already reviewed. Preparing websites, directories, news, and LinkedIn.",
            )
            run_market = {
                "market_summary": "",
                "opportunity_gaps": gaps_ready,
                "example_organizations": icp.get("example_organizations")
                if isinstance(icp.get("example_organizations"), list)
                else [],
            }
            run_research = {"notes": str(icp.get("extra_criteria") or "")}
        else:
            _set_run_progress(
                run_id,
                "research",
                "Google research: finding organizations with the opportunity gap your offer fills.",
            )
            run_google_queries = _as_str_list(icp.get("google_queries")) or _default_google_queries(
                {
                    "company_name": icp.get("company_name"),
                    "product_description": icp.get("product_description"),
                    "product_category": icp.get("product_description") or "",
                },
                {
                    "customer_org_types": icp.get("customer_org_types"),
                    "target_geographies": icp.get("target_geographies"),
                    "opportunity_gaps": icp.get("opportunity_gaps"),
                },
            )
            run_research = google_research(
                run_google_queries[:3],
                max_results_per=2,
                on_progress=lambda msg: _set_run_progress(run_id, "research", msg),
            )
            run_market = synthesize_market_research(
                {
                    "company_name": icp.get("company_name"),
                    "product_description": icp.get("product_description"),
                    "product_category": "",
                },
                {
                    "customer_org_types": icp.get("customer_org_types"),
                    "opportunity_gaps": icp.get("opportunity_gaps"),
                    "pain_points": icp.get("pain_points"),
                    "target_geographies": icp.get("target_geographies"),
                    "search_hints": icp.get("target_roles"),
                },
                run_research,
                language=str(icp.get("search_language") or "both"),
            )
            _set_run_progress(
                run_id,
                "plan",
                "Matching your ICP and market research to websites, directories, news, and LinkedIn.",
            )
        merged_gaps = _as_str_list(icp.get("opportunity_gaps")) or _as_str_list(
            run_market.get("opportunity_gaps")
        )
        if merged_gaps:
            icp = {**icp, "opportunity_gaps": merged_gaps}
        brief = refine_icp(
            icp,
            market_notes=str(run_market.get("market_summary") or "")
            + "\n"
            + str(run_research.get("notes") or "")[:3000],
            example_orgs=run_market.get("example_organizations")
            if isinstance(run_market.get("example_organizations"), list)
            else [],
        )
        log.info("ICP brief: %s", str(brief.get("summary", ""))[:120])
        _set_run_progress(
            run_id,
            "discover",
            "Searching websites, directories, news, LinkedIn people, and LinkedIn company pages together.",
        )
        search_input = build_search_input(icp, brief)
        company_input = build_company_search_input(icp, brief)
        want = int(search_input.get("maxItems") or DEFAULT_MAX)
        linkedin_box: dict[str, Any] = {"profiles": [], "error": ""}
        company_box: dict[str, Any] = {"profiles": [], "error": ""}

        def _linkedin_job() -> None:
            found: list[dict] = []
            try:
                urls = [u for u in (icp.get("linkedin_profile_urls") or []) if u]
                if urls:
                    found.extend(
                        apify_run_actor(
                            PROFILE_ACTOR,
                            {
                                "profileScraperMode": "Profile details no email ($4 per 1k)",
                                "queries": urls,
                            },
                            on_progress=lambda msg: _set_run_progress(run_id, "discover", msg),
                            task_label="LinkedIn profile lookup",
                        )
                    )
                run_input = dict(search_input)
                excl = exclusion_sets()
                pad = min(30, len(excl["people"]) + len(excl["linkedins"]))
                run_input["maxItems"] = want + pad
                found.extend(
                    apify_run_actor(
                        SEARCH_ACTOR,
                        run_input,
                        on_progress=lambda msg: _set_run_progress(run_id, "discover", msg),
                        task_label="LinkedIn people search",
                    )
                )
            except Exception as exc:
                log.warning("LinkedIn search failed: %s", exc)
                linkedin_box["error"] = str(exc)
            linkedin_box["profiles"] = found

        def _company_job() -> None:
            if not company_input.get("searchQuery") and not company_input.get("locations"):
                company_box["error"] = "LinkedIn company search had no usable query."
                return
            try:
                items = apify_run_actor(
                    COMPANY_SEARCH_ACTOR,
                    company_input,
                    on_progress=lambda msg: _set_run_progress(run_id, "discover", msg),
                    task_label="LinkedIn company search",
                )
                company_box["profiles"] = linkedin_company_profiles(items or [])
            except Exception as exc:
                log.warning("LinkedIn company search failed: %s", exc)
                company_box["error"] = str(exc)

        with ThreadPoolExecutor(max_workers=3) as pool:
            public_future = pool.submit(
                collect_public_people,
                icp,
                lambda msg: _set_run_progress(run_id, "discover", msg),
            )
            linkedin_future = pool.submit(_linkedin_job)
            company_future = pool.submit(_company_job)
            public_profiles, public_warning = public_future.result()
            linkedin_future.result()
            company_future.result()
        source_warnings: list[str] = []
        if public_warning:
            source_warnings.append(public_warning)
        if linkedin_box["error"]:
            source_warnings.append("LinkedIn people search failed: " + linkedin_box["error"])
        if company_box["error"]:
            source_warnings.append("LinkedIn company search failed: " + company_box["error"])
        nothing_found = (
            not linkedin_box["profiles"]
            and not public_profiles
            and not company_box["profiles"]
        )
        if nothing_found and linkedin_box["error"] and company_box["error"]:
            raise RuntimeError(
                "Websites, directories, news, LinkedIn people, and LinkedIn company pages all failed. "
                + " ".join(source_warnings)
            )
        profiles = _merge_source_profiles(
            linkedin_box["profiles"] + company_box["profiles"], public_profiles
        )
        filter_detail = "Removing duplicates and people already contacted."
        if exclude_previous_for_icp:
            filter_detail += " Skipping people returned by earlier searches for this ICP."
        _set_run_progress(
            run_id,
            "filter",
            f"Received {len(profiles)} people and company pages. {filter_detail}",
        )
        seen: set[str] = set()
        unique: list[dict] = []
        for p in profiles:
            norm = normalize_profile(p)
            key = _person_key(
                norm.get("fullName"), norm.get("company"), norm.get("linkedinUrl")
            )
            if key in ("", "nc:|"):
                key = str(p.get("id") or p.get("publicIdentifier") or id(p))
            if key in seen:
                continue
            seen.add(key)
            unique.append(p)
        before_excl = len(unique)
        unique, skipped = filter_excluded_profiles(unique, additional_exclusions=prior_exclusions)
        if skipped:
            log.info(
                "Excluded %s already-seen people/companies (%s left of %s)",
                skipped,
                len(unique),
                before_excl,
            )
        grouped: dict[str, list[dict]] = {"person": [], "company": [], "public": []}
        for person in unique:
            if person.get("leadKind") == "company":
                grouped["company"].append(person)
            elif person.get("discoverySource") == "public_web":
                grouped["public"].append(person)
            else:
                grouped["person"].append(person)
        present = [key for key in ("person", "company", "public") if grouped[key]]
        if len(present) <= 1:
            only = present[0] if present else "person"
            unique = grouped[only][:want]
        else:
            share = max(1, want // len(present))
            chosen: list[dict] = []
            for key in present:
                chosen.extend(grouped[key][:share])
            leftover = want - len(chosen)
            for key in ("person", "company", "public"):
                if leftover <= 0:
                    break
                extra = grouped[key][share:]
                chosen.extend(extra[:leftover])
                leftover -= min(leftover, len(extra))
            unique = chosen[:want]
        _set_run_progress(
            run_id,
            "enrich",
            f"Kept {len(unique)} new profiles. Checking available contact details.",
        )
        need_enrich = [
            p.get("linkedinUrl")
            for p in unique[:4]
            if p.get("linkedinUrl") and not _extract_phone_from_profile(p)
        ]
        if need_enrich:
            try:
                enriched = apify_run_actor(
                    PROFILE_ACTOR,
                    {
                        "profileScraperMode": "Profile details + email search ($10 per 1k)",
                        "queries": need_enrich,
                    },
                    wait_secs=300,
                    on_progress=lambda msg: _set_run_progress(run_id, "enrich", msg),
                    task_label="LinkedIn profile enrichment",
                )
                by_url = {
                    str(
                        e.get("linkedinUrl")
                        or ((e.get("originalQuery") or {}).get("url") or "")
                    ): e
                    for e in enriched
                    if isinstance(e, dict)
                }
                for i, p in enumerate(unique):
                    url = str(p.get("linkedinUrl") or "")
                    if url in by_url:
                        merged = dict(p)
                        merged.update(
                            {
                                k: v
                                for k, v in by_url[url].items()
                                if v not in (None, "", [], {})
                            }
                        )
                        unique[i] = merged
            except Exception as exc:
                log.warning("Profile enrich for phone/email skipped: %s", exc)
        company_research_cache: dict[str, list[dict[str, Any]]] = {}
        _set_run_progress(
            run_id,
            "company_research",
            "Checking public evidence about candidate organizations before scoring fit.",
        )
        company_research_cache = research_candidate_companies(
            icp,
            unique,
            cache=company_research_cache,
            on_progress=lambda msg: _set_run_progress(run_id, "company_research", msg),
        )
        _set_run_progress(
            run_id,
            "score",
            f"Assessing ICP fit for {len(unique)} profiles using profile and company evidence.",
        )
        prospects = score_prospects(icp, unique)
        prospect_batches = [prospects]
        widen_round = 0
        while (
            widen_round < MAX_WIDEN_ROUNDS
            and _needs_stronger_leads(prospects, want=want, threshold=WEAK_FIT_THRESHOLD)
        ):
            widen_round += 1
            try:
                best = max((_prospect_fit(p) for p in prospects), default=0)
                strong = _strong_lead_count(prospects, WEAK_FIT_THRESHOLD)
                _set_run_progress(
                    run_id,
                    "widen",
                    (
                        f"Fits look weak (best {best}/100, {strong} at or above "
                        f"{WEAK_FIT_THRESHOLD}%). One wider LinkedIn search."
                    ),
                )
                widened = widen_search_strategy(
                    icp,
                    brief,
                    prospects,
                    language=str(icp.get("search_language") or "both"),
                    round_num=widen_round,
                )
                if not widened:
                    log.info("Widen pass %s produced no strategy — stopping", widen_round)
                    widen_round -= 1
                    break
                brief = {
                    **brief,
                    **{
                        k: widened[k]
                        for k in ("search_queries", "apify_search", "summary")
                        if k in widened
                    },
                }
                widen_input = build_search_input(icp, brief)
                widen_input["maxItems"] = min(want + 10, max(want, 15))
                more_profiles = apify_run_actor(
                    SEARCH_ACTOR,
                    widen_input,
                    on_progress=lambda msg: _set_run_progress(run_id, "widen", msg),
                    task_label=f"Wider LinkedIn search #{widen_round}",
                )
                unique = _merge_unique_profiles(unique, more_profiles or [])
                unique, _ = filter_excluded_profiles(unique, additional_exclusions=prior_exclusions)
                to_score = unique[-(want + 15) :] if len(unique) > want + 15 else unique
                company_research_cache = research_candidate_companies(
                    icp,
                    to_score,
                    cache=company_research_cache,
                    on_progress=lambda msg: _set_run_progress(run_id, "widen", msg),
                )
                _set_run_progress(
                    run_id,
                    "widen",
                    f"Re-scoring after the wider search ({len(to_score)} profiles).",
                )
                new_prospects = score_prospects(icp, to_score)
                prospect_batches.append(new_prospects)
                prospects = _merge_prospects_by_fit(prospect_batches, limit=want)
                log.info(
                    "Widen pass %s: best=%s strong=%s/%s",
                    widen_round,
                    max((_prospect_fit(p) for p in prospects), default=0),
                    _strong_lead_count(prospects, WEAK_FIT_THRESHOLD),
                    len(prospects),
                )
            except Exception as exc:
                log.warning("Widen pass %s stopped early: %s", widen_round, exc)
                widen_round -= 1
                break
        prospects = build_contact_playbooks(icp, prospects)
        strong_final = _strong_lead_count(prospects, WEAK_FIT_THRESHOLD)
        best_final = max((_prospect_fit(p) for p in prospects), default=0)
        detail = f"Finished assessing {len(prospects)} prospects."
        public_count = sum(1 for p in prospects if p.get("source_url"))
        if public_count:
            detail += f" {public_count} include a public website, directory, or news page."
        if widen_round:
            detail += (
                f" Ran {widen_round} wider research pass(es) after weak fits; "
                f"best now {best_final}/100 ({strong_final} at or above {WEAK_FIT_THRESHOLD}%)."
            )
        if source_warnings:
            detail += " " + " ".join(source_warnings)
        with _lock:
            run = _runs[run_id]
            run["status"] = "completed"
            run["progress"] = {
                "step": "complete",
                "detail": detail,
                "updated_at": _now(),
            }
            run["widen_rounds"] = widen_round
            run["source_warnings"] = source_warnings
            run["prospects"] = prospects
            run["error"] = None
            run["updated_at"] = _now()
            _persist_run(run)
    except Exception as exc:
        log.exception("Run %s failed", run_id)
        with _lock:
            run = _runs[run_id]
            run["status"] = "failed"
            run["progress"] = {
                "step": "failed",
                "detail": "The search stopped before it could finish.",
                "updated_at": _now(),
            }
            run["error"] = str(exc)
            run["updated_at"] = _now()
            _persist_run(run)

def create_run(body: dict[str, Any]) -> dict[str, Any]:
    icp = body.get("icp") or {}
    name = (
        body.get("name")
        or f"{icp.get('company_name', 'Run')} - {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    )
    run = {
        "id": str(uuid4()),
        "name": name,
        "status": "pending",
        "icp": icp,
        "icp_signature": icp_signature(icp),
        "exclude_previous_for_icp": bool(body.get("exclude_previous_for_icp")),
        "prospects": [],
        "progress": {
            "step": "queued",
            "detail": (
                "Searching for new people and skipping prospects returned by earlier searches for this ICP."
                if body.get("exclude_previous_for_icp")
                else "Your search is queued and will start shortly."
            ),
            "updated_at": _now(),
        },
        "error": None,
        "created_at": _now(),
        "updated_at": _now(),
    }
    with _lock:
        _runs[run["id"]] = run
    _persist_run(run)
    threading.Thread(target=execute_run, args=(run["id"],), daemon=True).start()
    return run

def _load_runs_from_db() -> None:
    global _runs
    loaded = {}
    for item in store.list_runs():
        if item.get("id"):
            loaded[str(item["id"])] = item
    with _lock:
        _runs = loaded
    log.info("Loaded %s sales runs from SQLite", len(loaded))

def send_outreach_email(body: dict[str, Any]) -> dict[str, Any]:
    """Send one reviewed email from the configured mailbox and store the contact."""
    channel = (body.get("channel") or "email").strip().lower()
    if channel != "email":
        raise ValueError(
            "GetLeads sends email. LinkedIn, phone, and SMS are not connected, so those messages are not delivered from here."
        )
    prospect = body.get("prospect") if isinstance(body.get("prospect"), dict) else {}
    to_addr = (
        body.get("to")
        or body.get("email")
        or prospect.get("email")
        or ""
    )
    to_addr = str(to_addr).strip()
    subject = str(body.get("subject") or "").strip()
    message = str(body.get("message") or "").strip()
    if not (SMTP_HOST and SMTP_FROM and SMTP_USER and SMTP_PASSWORD):
        raise ValueError(
            "Email sending is not set up. Add SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, and SMTP_FROM to the server settings."
        )
    if "@" not in to_addr:
        raise ValueError("This person has no email address, so the message cannot be sent.")
    if not subject:
        raise ValueError("Add a subject before sending.")
    if not message:
        raise ValueError("Write a message before sending.")
    mail = EmailMessage()
    sender_name = str(store.get_settings().get("sender_name") or "").strip()
    mail["From"] = formataddr((sender_name, SMTP_FROM)) if sender_name else SMTP_FROM
    mail["To"] = to_addr
    mail["Subject"] = subject
    mail.set_content(message)
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30) as smtp:
            if SMTP_TLS:
                smtp.starttls()
            smtp.login(SMTP_USER, SMTP_PASSWORD)
            smtp.send_message(mail)
    except Exception as exc:
        raise ValueError(f"The mailbox refused the message: {exc}") from exc
    contact_body = {
        "name": body.get("name") or prospect.get("name") or "Unknown",
        "title": body.get("title") or prospect.get("title"),
        "company": body.get("company") or prospect.get("company"),
        "linkedin_url": body.get("linkedin_url") or prospect.get("linkedin_url"),
        "email": to_addr,
        "phone": body.get("phone") or prospect.get("phone"),
        "channel": "email",
        "status": "awaiting_reply",
        "last_message": message,
        "run_id": body.get("run_id"),
        "prospect_index": body.get("prospect_index"),
        "bump_follow_up": bool(body.get("bump_follow_up")),
    }
    if body.get("contact_id"):
        contact_body["id"] = body.get("contact_id")
    if not body.get("bump_follow_up"):
        contact_body["first_message"] = message
    contact = upsert_contact(contact_body)
    return {"sent": True, "to": to_addr, "contact": contact}

class Handler(BaseHTTPRequestHandler):

    def log_message(self, fmt: str, *args: Any) -> None:
        log.info("%s - %s", self.address_string(), fmt % args)

    def _cors(self) -> None:
        origin = self.headers.get("Origin", "")
        allow = (
            origin
            if origin in CORS_ORIGINS
            else (CORS_ORIGINS[0] if CORS_ORIGINS else "*")
        )
        self.send_header("Access-Control-Allow-Origin", allow)
        self.send_header(
            "Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS"
        )
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Credentials", "true")

    def _send(self, code: int, payload: Any) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self._cors()
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._cors()
        self.end_headers()

    def _serve_static(self, url_path: str) -> bool:
        if not FRONTEND_DIST.is_dir():
            return False
        root = FRONTEND_DIST.resolve()
        rel = url_path.lstrip("/")
        if not rel:
            candidate = root / "index.html"
        else:
            candidate = (root / rel).resolve()
            try:
                candidate.relative_to(root)
            except ValueError:
                return False
            if candidate.is_dir():
                candidate = candidate / "index.html"
            if not candidate.is_file():
                # SPA fallback for client routes; missing hashed assets stay 404
                if "." in Path(rel).name:
                    return False
                candidate = root / "index.html"
        if not candidate.is_file():
            return False
        data = candidate.read_bytes()
        ctype = mimetypes.guess_type(str(candidate))[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        if "/assets/" in url_path:
            self.send_header("Cache-Control", "public, max-age=31536000, immutable")
        else:
            self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)
        return True

    def do_GET(self) -> None:
        path = urllib.parse.urlparse(self.path).path.rstrip("/") or "/"
        if path == "/":
            if self._serve_static("/"):
                return
            return self._send(200, {"app": "GetLeads", "server": "stdlib"})
        if path == "/health":
            return self._send(
                200,
                {
                    "status": "ok",
                    "db": store.backend_name(),
                    "deepseek_configured": _provider_configured("deepseek"),
                    "openai_configured": _provider_configured("openai"),
                    "apify_configured": bool(APIFY_TOKEN)
                    and not APIFY_TOKEN.startswith("apify_api_your"),
                    "llm_work_provider": LLM_WORK_PROVIDER,
                    "llm_guide_provider": LLM_GUIDE_PROVIDER,
                    "smtp_configured": bool(SMTP_HOST and SMTP_FROM and SMTP_USER and SMTP_PASSWORD),
                },
            )
        if path == "/health/apify":
            return self._send(
                200,
                {
                    "configured": bool(APIFY_TOKEN)
                    and not APIFY_TOKEN.startswith("apify_api_your"),
                    "search_actor": SEARCH_ACTOR,
                    "profile_actor": PROFILE_ACTOR,
                    "profile_scraper_mode": SCRAPER_MODE,
                    "default_max_items": DEFAULT_MAX,
                },
            )
        if path == "/api/sales/runs":
            with _lock:
                runs = sorted(
                    _runs.values(),
                    key=lambda r: r.get("created_at") or "",
                    reverse=True,
                )
            if not runs:
                runs = store.list_runs()
            return self._send(200, runs)
        if path.startswith("/api/sales/runs/"):
            run_id = path.rsplit("/", 1)[-1]
            with _lock:
                run = _runs.get(run_id)
            if not run:
                run = store.get_run(run_id)
                if run:
                    with _lock:
                        _runs[run_id] = run
            if not run:
                return self._send(404, {"detail": "Run not found"})
            return self._send(200, run)
        if path.startswith("/api/icp/jobs/"):
            job_id = path.rsplit("/", 1)[-1]
            job = get_icp_job(job_id)
            if not job:
                return self._send(404, {"detail": "Job not found"})
            return self._send(200, job)
        if path == "/api/icps":
            return self._send(200, list_saved_icps())
        if path.startswith("/api/icps/"):
            icp_id = path.rsplit("/", 1)[-1]
            item = get_saved_icp(icp_id)
            if not item:
                return self._send(404, {"detail": "Saved ICP not found"})
            return self._send(200, item)
        if path == "/api/knowledge":
            return self._send(200, list_knowledge())
        if path.startswith("/api/knowledge/"):
            entry_id = path.rsplit("/", 1)[-1]
            item = get_knowledge(entry_id)
            if not item:
                return self._send(404, {"detail": "Knowledge entry not found"})
            return self._send(200, item)
        if path == "/api/contacts":
            return self._send(200, list_contacts())
        if path.startswith("/api/contacts/"):
            contact_id = path.rsplit("/", 1)[-1]
            item = get_contact(contact_id)
            if not item:
                return self._send(404, {"detail": "Contact not found"})
            return self._send(200, item)
        if path == "/api/settings":
            return self._send(200, store.get_settings())
        if self._serve_static(path):
            return
        self._send(404, {"detail": "Not found"})

    def do_DELETE(self) -> None:
        path = urllib.parse.urlparse(self.path).path.rstrip("/") or "/"
        if path.startswith("/api/sales/runs/"):
            run_id = path.rsplit("/", 1)[-1]
            with _lock:
                existed = run_id in _runs
                _runs.pop(run_id, None)
            deleted = store.delete_run(run_id)
            if deleted or existed:
                return self._send(200, {"ok": True, "id": run_id})
            return self._send(404, {"detail": "Run not found"})
        if path.startswith("/api/icps/"):
            icp_id = path.rsplit("/", 1)[-1]
            if delete_saved_icp(icp_id):
                return self._send(200, {"ok": True})
            return self._send(404, {"detail": "Saved ICP not found"})
        if path.startswith("/api/knowledge/"):
            entry_id = path.rsplit("/", 1)[-1]
            if delete_knowledge(entry_id):
                return self._send(200, {"ok": True})
            return self._send(404, {"detail": "Knowledge entry not found"})
        if path.startswith("/api/contacts/"):
            contact_id = path.rsplit("/", 1)[-1]
            if delete_contact(contact_id):
                return self._send(200, {"ok": True})
            return self._send(404, {"detail": "Contact not found"})
        self._send(404, {"detail": "Not found"})

    def do_PUT(self) -> None:
        path = urllib.parse.urlparse(self.path).path.rstrip("/") or "/"
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return self._send(400, {"detail": "Invalid JSON"})
        if path.startswith("/api/icps/"):
            icp_id = path.rsplit("/", 1)[-1]
            try:
                item = update_saved_icp(icp_id, body)
            except ValueError as exc:
                return self._send(400, {"detail": str(exc)})
            if not item:
                return self._send(404, {"detail": "Saved ICP not found"})
            return self._send(200, item)
        if path.startswith("/api/contacts/"):
            contact_id = path.rsplit("/", 1)[-1]
            try:
                item = update_contact(contact_id, body)
            except ValueError as exc:
                return self._send(400, {"detail": str(exc)})
            if not item:
                return self._send(404, {"detail": "Contact not found"})
            return self._send(200, item)
        if path == "/api/settings":
            try:
                return self._send(200, store.update_settings(body))
            except ValueError as exc:
                return self._send(400, {"detail": str(exc)})
        self._send(404, {"detail": "Not found"})

    def do_POST(self) -> None:
        path = urllib.parse.urlparse(self.path).path.rstrip("/") or "/"
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return self._send(400, {"detail": "Invalid JSON"})
        if path == "/api/auth/login":
            email = (body.get("email") or "").strip().lower()
            password = body.get("password") or ""
            if email == AUTH_EMAIL.lower() and password == AUTH_PASSWORD:
                return self._send(
                    200,
                    {
                        "email": AUTH_EMAIL,
                        "name": AUTH_NAME,
                        "token": secrets.token_urlsafe(24),
                    },
                )
            return self._send(401, {"detail": "Invalid email or password"})
        if path == "/api/icp/from-website":
            try:
                normalize_website_url(body.get("url") or body.get("website_url") or "")
                job = create_icp_job(
                    body.get("url") or body.get("website_url") or "",
                    body.get("search_language") or "both",
                )
                return self._send(200, job)
            except ValueError as exc:
                return self._send(400, {"detail": str(exc)})
            except Exception as exc:
                log.exception("ICP from website failed")
                return self._send(500, {"detail": str(exc)})
        if path.startswith("/api/icp/jobs/") and path.endswith("/cancel"):
            job_id = path[len("/api/icp/jobs/") : -len("/cancel")].strip("/")
            job = cancel_icp_job(job_id)
            if not job:
                return self._send(404, {"detail": "Job not found"})
            return self._send(200, job)
        if path == "/api/icps":
            try:
                return self._send(200, save_icp(body))
            except ValueError as exc:
                return self._send(400, {"detail": str(exc)})
        if path == "/api/sales/runs":
            icp = body.get("icp") or {}
            if not icp.get("company_name") or not icp.get("product_description"):
                return self._send(
                    400, {"detail": "company_name and product_description required"}
                )
            return self._send(200, create_run(body))
        if path == "/api/outreach/send":
            try:
                return self._send(200, send_outreach_email(body))
            except ValueError as exc:
                return self._send(400, {"detail": str(exc)})
            except Exception as exc:
                log.exception("Outreach send failed")
                return self._send(500, {"detail": str(exc)})
        if path == "/api/outreach/compose":
            try:
                return self._send(200, compose_outreach(body))
            except ValueError as exc:
                return self._send(400, {"detail": str(exc)})
            except Exception as exc:
                log.exception("Outreach compose failed")
                return self._send(500, {"detail": str(exc)})
        if path == "/api/knowledge":
            try:
                return self._send(200, add_knowledge(body))
            except ValueError as exc:
                return self._send(400, {"detail": str(exc)})
        if path == "/api/knowledge/from-reply":
            try:
                return self._send(200, learn_from_reply(body))
            except ValueError as exc:
                return self._send(400, {"detail": str(exc)})
            except Exception as exc:
                log.exception("Learn from reply failed")
                return self._send(500, {"detail": str(exc)})
        if path == "/api/contacts":
            try:
                return self._send(200, upsert_contact(body))
            except ValueError as exc:
                return self._send(400, {"detail": str(exc)})
        if path == "/api/outreach/follow-up":
            try:
                return self._send(200, compose_follow_up(body))
            except ValueError as exc:
                return self._send(400, {"detail": str(exc)})
            except Exception as exc:
                log.exception("Follow-up compose failed")
                return self._send(500, {"detail": str(exc)})
        self._send(404, {"detail": "Not found"})

def bootstrap_store() -> None:
    if os.getenv("DATABASE_URL", "").strip():
        store.init_db(None)
    else:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        store.init_db(DB_PATH)
    store.migrate_json_files(ROOT / "data")
    _load_runs_from_db()

def main() -> None:
    bootstrap_store()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    log.info("GetLeads (stdlib) on http://%s:%s", HOST, PORT)
    log.info(
        "DB=%s frontend=%s",
        store.backend_name(),
        FRONTEND_DIST,
    )
    log.info(
        "DeepSeek=%s OpenAI=%s Apify=%s work=%s guide=%s",
        "yes" if _provider_configured("deepseek") else "no",
        "yes" if _provider_configured("openai") else "no",
        "yes" if APIFY_TOKEN and not APIFY_TOKEN.startswith("apify_api_your") else "no",
        LLM_WORK_PROVIDER,
        LLM_GUIDE_PROVIDER,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("Stopped")

if __name__ == "__main__":
    main()
