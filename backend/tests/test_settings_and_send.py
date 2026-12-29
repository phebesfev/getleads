from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.models.search import Company, Lead, SearchRun
from app.models.settings import UserSettings


def _register_and_login(client: TestClient) -> str:
    client.post(
        "/api/v1/auth/register",
        json={"email": "sender@example.com", "password": "strongpassword123"},
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "sender@example.com", "password": "strongpassword123"},
    )
    return str(resp.json()["access_token"])


def test_settings_encrypts_password_and_never_returns_it(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    token = _register_and_login(client)
    put_resp = client.put(
        "/api/v1/settings",
        json={
            "interface_language": "en",
            "follow_up_days": 7,
            "max_follow_ups": 2,
            "sender_name": "Alice",
            "sender_email": "alice@example.com",
            "smtp_host": "127.0.0.1",
            "smtp_port": 1025,
            "smtp_username": "alice",
            "smtp_password": "super-secret-password",
            "smtp_use_tls": False,
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert put_resp.status_code == 200
    data = put_resp.json()
    assert data["has_smtp_password"] is True
    assert "smtp_password" not in data
    assert data["follow_up_days"] == 7

    with db_session_factory() as db:
        row = db.query(UserSettings).one()
        assert row.smtp_password_encrypted != "super-secret-password"
        assert row.smtp_password_encrypted != ""


def test_send_requires_br01_approval_and_is_idempotent(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _register_and_login(client)
    profile = client.post(
        "/api/v1/profiles",
        json={"company_name": "Acme", "value_proposition": "Cut churn"},
        headers={"Authorization": f"Bearer {token}"},
    ).json()

    client.put(
        "/api/v1/settings",
        json={
            "sender_name": "Alice",
            "sender_email": "alice@acme.com",
            "smtp_host": "127.0.0.1",
            "smtp_port": 1025,
            "smtp_use_tls": False,
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    with db_session_factory() as db:
        run = SearchRun(profile_id=profile["id"], user_id=profile["user_id"], status="succeeded")
        db.add(run)
        db.flush()
        company = Company(user_id=profile["user_id"], name="Beta", name_normalized="beta")
        db.add(company)
        db.flush()
        lead = Lead(run_id=run.id, company_id=company.id, name="Jane", role="VP Sales")
        db.add(lead)
        db.commit()
        lead_id = lead.id

    contact_id = client.post(
        "/api/v1/contacts",
        json={"lead_id": lead_id, "contact_address": "jane@beta.com", "channel": "email"},
        headers={"Authorization": f"Bearer {token}"},
    ).json()["id"]

    monkeypatch.setattr(
        "app.services.message_drafter.call_gemini_json",
        lambda _sys, _usr: {"subject": "Hi Jane", "body": "Quick note."},
    )
    msg_id = client.post(
        f"/api/v1/contacts/{contact_id}/draft",
        json={"channel": "email", "language": "en"},
        headers={"Authorization": f"Bearer {token}"},
    ).json()["id"]

    # Unapproved send is blocked (BR-01)
    blocked = client.post(
        f"/api/v1/contacts/{contact_id}/messages/{msg_id}/send",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert blocked.status_code == 400
    assert blocked.json()["error"]["code"] == "not_approved"

    # Approve and send
    client.post(
        f"/api/v1/contacts/{contact_id}/messages/{msg_id}/approve",
        headers={"Authorization": f"Bearer {token}"},
    )
    sent_calls: list[dict[str, Any]] = []
    monkeypatch.setattr(
        "app.api.v1.contacts.send_email_smtp",
        lambda **kwargs: sent_calls.append(kwargs),
    )

    send_resp = client.post(
        f"/api/v1/contacts/{contact_id}/messages/{msg_id}/send",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert send_resp.status_code == 200
    assert send_resp.json()["status"] == "sent"
    assert send_resp.json()["sent_at"] is not None
    assert len(sent_calls) == 1
    assert sent_calls[0]["to_email"] == "jane@beta.com"

    # Second send is rejected (idempotency)
    dup_resp = client.post(
        f"/api/v1/contacts/{contact_id}/messages/{msg_id}/send",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert dup_resp.status_code == 409
    assert dup_resp.json()["error"]["code"] == "already_sent"
    assert len(sent_calls) == 1


def test_send_sms_via_afromessage(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _register_and_login(client)
    profile = client.post(
        "/api/v1/profiles",
        json={"company_name": "Acme", "value_proposition": "Cut churn"},
        headers={"Authorization": f"Bearer {token}"},
    ).json()

    with db_session_factory() as db:
        run = SearchRun(profile_id=profile["id"], user_id=profile["user_id"], status="succeeded")
        db.add(run)
        db.flush()
        company = Company(user_id=profile["user_id"], name="Beta", name_normalized="beta")
        db.add(company)
        db.flush()
        lead = Lead(run_id=run.id, company_id=company.id, name="Jane", role="VP Sales")
        db.add(lead)
        db.commit()
        lead_id = lead.id

    contact_id = client.post(
        "/api/v1/contacts",
        json={"lead_id": lead_id, "contact_address": "+251911223344", "channel": "sms"},
        headers={"Authorization": f"Bearer {token}"},
    ).json()["id"]

    monkeypatch.setattr(
        "app.services.message_drafter.call_gemini_json",
        lambda _sys, _usr: {"subject": "", "body": "Hi Jane, quick SMS from Acme."},
    )
    msg_id = client.post(
        f"/api/v1/contacts/{contact_id}/draft",
        json={"channel": "sms", "language": "en"},
        headers={"Authorization": f"Bearer {token}"},
    ).json()["id"]

    client.post(
        f"/api/v1/contacts/{contact_id}/messages/{msg_id}/approve",
        headers={"Authorization": f"Bearer {token}"},
    )

    sms_calls: list[tuple[str, str]] = []
    monkeypatch.setattr(
        "app.api.v1.contacts.send_sms_afromessage",
        lambda to_phone, body: sms_calls.append((to_phone, body)),
    )

    send_resp = client.post(
        f"/api/v1/contacts/{contact_id}/messages/{msg_id}/send",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert send_resp.status_code == 200
    assert send_resp.json()["status"] == "sent"
    assert sms_calls == [("+251911223344", "Hi Jane, quick SMS from Acme.")]
