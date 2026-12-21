import re

import httpx

from app.core.errors import AppError

_TAG_RE = re.compile(r"<[^>]+>")
_SPACE_RE = re.compile(r"\s+")


def fetch_website_text(url: str, max_chars: int = 12000) -> str:
    """Fetch a public URL and return cleaned plain text."""
    try:
        with httpx.Client(timeout=15.0, follow_redirects=True) as client:
            resp = client.get(url, headers={"User-Agent": "GetLeadsBot/1.0"})
            resp.raise_for_status()
    except httpx.HTTPError as exc:
        raise AppError("fetch_failed", f"Failed to fetch website: {exc}", status_code=502) from exc

    text = _TAG_RE.sub(" ", resp.text)
    text = _SPACE_RE.sub(" ", text).strip()
    return text[:max_chars]