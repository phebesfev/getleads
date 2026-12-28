import httpx

from app.core.config import get_settings
from app.core.errors import AppError


def send_sms_afromessage(to_phone: str, body: str) -> None:
    """Send an SMS via AfroMessage API."""
    settings = get_settings()
    token = settings.afromessage_api_token.strip()
    if not token:
        raise AppError(
            "missing_api_key", "AFROMESSAGE_API_TOKEN is not configured", status_code=503
        )

    payload: dict[str, str] = {"to": to_phone.strip(), "message": body}
    if settings.afromessage_sender_id.strip():
        payload["sender"] = settings.afromessage_sender_id.strip()

    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(
                "https://api.afromessage.com/api/send",
                headers={"Authorization": f"Bearer {token}"},
                json=payload,
            )
            resp.raise_for_status()
    except httpx.HTTPError as exc:
        raise AppError(
            "sms_send_failed", f"AfroMessage SMS failed: {exc}", status_code=502
        ) from exc