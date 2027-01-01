import re

import httpx

from app.connectors.apify import _run_actor
from app.core.config import get_settings
from app.core.errors import AppError

_TAG_RE = re.compile(r"<[^>]+>")
_SPACE_RE = re.compile(r"\s+")
_SCRIPT_RE = re.compile(r"(?is)<(script|style|noscript).*?>.*?</\1>")


def strip_html(html: str) -> str:
    text = _SCRIPT_RE.sub(" ", html)
    text = _TAG_RE.sub(" ", text)
    text = _SPACE_RE.sub(" ", text).strip()
    return text


def _looks_unreadable(text: str) -> bool:
    low = text.lower()
    if len(text) < 200:
        return True
    return "self.__next_f" in low or "__next_data__" in low or low.count("{") > 40


def _rendered_text(url: str, max_chars: int) -> str:
    token = get_settings().apify_api_token.strip()
    if not token:
        return ""
    items = _run_actor(
        "apify~web-fetch",
        {"url": url, "formats": ["markdown", "text"], "wait": 8000},
        1,
        timeout=180.0,
    )
    if not items:
        return ""
    item = items[0]
    meta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
    parts = [
        str(meta.get("title") or "").strip(),
        str(meta.get("description") or "").strip(),
        str(item.get("markdown") or item.get("text") or item.get("html") or "").strip(),
    ]
    text = "\n\n".join(part for part in parts if part)
    if "<" in text[:200] and "</" in text:
        text = strip_html(text)
    return text[:max_chars]


def fetch_website_text(url: str, max_chars: int = 12000) -> str:
    """Fetch a public URL and return cleaned plain text."""
    html = ""
    fetch_error = ""
    try:
        with httpx.Client(timeout=15.0, follow_redirects=True) as client:
            resp = client.get(url, headers={"User-Agent": "GetLeadsBot/1.0"})
            resp.raise_for_status()
            html = resp.text
    except httpx.HTTPError as exc:
        fetch_error = str(exc)

    text = strip_html(html)[:max_chars] if html else ""
    if fetch_error or _looks_unreadable(text):
        try:
            rendered = _rendered_text(url, max_chars)
        except AppError:
            rendered = ""
        if len(rendered) >= 200:
            return rendered
        if rendered and len(rendered) > len(text):
            text = rendered
        if fetch_error:
            raise AppError("fetch_failed", f"Failed to fetch website: {fetch_error}", status_code=502)
    return text
