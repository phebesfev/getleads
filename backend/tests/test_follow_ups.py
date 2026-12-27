from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.models.outreach import Contact, Message
from app.models.search import Company, Lead, SearchRun


def _register_and_login(client: TestClient, email: str) -> str:
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "strongpassword123"},
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "strongpassword123"},
    )
    return str(resp.json()["access_token"])


def _seed_sent_contact(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
    token: str,
    *,
    max_follow_ups: int = 1,
) -> str:
    profile = client.post(
        "/api/v1/profiles",
        json={"company_name": "Acme", "value_proposition": "Cut churn"},
        headers={"Authorization": f"Bearer {token}"},
    ).json()

    client.put(
        "/api/v1/settings",
        json={
            "max_follow_ups": max_follow_ups,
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
        db.flush()
        contact = Contact(
            user_id=profile["user_id"],
            lead_id=lead.id,
            contact_address="jane@beta.com",
            status="follow_up_due",
            channel="email",
            follow_up_count=0,
        )
        db.add(contact)
        db.flush()
        db.add(
            Message(
                contact_id=contact.id,
                channel="email",
                language="en",
                subject="Initial note",
                body="Hi Jane, quick note.",
                is_approved=True,
                approved_version=1,
                status="sent",
                sent_at=datetime.now(UTC),
            )
        )
        db.commit()
        return contact.id


def test_follow_up_draft_send_and_max_limit_br02(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _register_and_login(client, "followup1@example.com")
    contact_id = _seed_sent_contact(client, db_session_factory, token, max_follow_ups=1)

    monkeypatch.setattr(
        "app.services.message_drafter.call_gemini_json",
        lambda _sys, _usr: {"subject": "Re: Initial note", "body": "Following up gently."},
    )
    monkeypatch.setattr("app.api.v1.contacts.send_email_smtp", lambda **_kwargs: None)

    # Draft follow-up #1 (unapproved)
    draft = client.post(
        f"/api/v1/contacts/{contact_id}/follow-up",
        json={"channel": "email", "language": "en"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert draft.status_code == 201
    msg_id = draft.json()["id"]
    assert draft.json()["is_approved"] is False
    assert draft.json()["status"] == "draft"

    # Approve and send -> follow_up_count becomes 1
    client.post(
        f"/api/v1/contacts/{contact_id}/messages/{msg_id}/approve",
        headers={"Authorization": f"Bearer {token}"},
    )
    sent = client.post(
        f"/api/v1/contacts/{contact_id}/messages/{msg_id}/send",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert sent.status_code == 200

    with db_session_factory() as db:
        c = db.get(Contact, contact_id)
        assert c is not None
        assert c.follow_up_count == 1

    # Second follow-up is blocked by max_follow_ups=1 (BR-02)
    blocked = client.post(
        f"/api/v1/contacts/{contact_id}/follow-up",
        json={"channel": "email", "language": "en"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert blocked.status_code == 400
    assert blocked.json()["error"]["code"] == "max_follow_ups_reached"


def test_follow_up_blocked_after_reply_br02(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    token = _register_and_login(client, "followup2@example.com")
    contact_id = _seed_sent_contact(client, db_session_factory, token, max_follow_ups=3)

    client.post(
        "/api/v1/replies",
        json={"contact_id": contact_id, "reply_text": "Not right now", "channel": "email"},
        headers={"Authorization": f"Bearer {token}"},
    )

    blocked = client.post(
        f"/api/v1/contacts/{contact_id}/follow-up",
        json={"channel": "email", "language": "en"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert blocked.status_code == 400
    assert blocked.json()["error"]["code"] == "reply_already_received"
