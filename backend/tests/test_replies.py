from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.models.outreach import Contact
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
    contact_email: str,
) -> str:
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
        db.flush()
        contact = Contact(
            user_id=profile["user_id"],
            lead_id=lead.id,
            contact_address=contact_email,
            status="sent",
            channel="email",
            follow_up_at=datetime.now(UTC) + timedelta(days=5),
        )
        db.add(contact)
        db.commit()
        return contact.id


def test_manual_reply_cancels_follow_up_br03(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    token = _register_and_login(client, "manual_reply@example.com")
    contact_id = _seed_sent_contact(client, db_session_factory, token, "jane@beta.com")

    resp = client.post(
        "/api/v1/replies",
        json={
            "contact_id": contact_id,
            "reply_text": "Thanks, let's talk next week!",
            "channel": "linkedin",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201
    assert resp.json()["channel"] == "linkedin"

    with db_session_factory() as db:
        contact = db.get(Contact, contact_id)
        assert contact is not None
        assert contact.status == "replied"
        assert contact.follow_up_at is None

    listed = client.get(
        f"/api/v1/replies?contact_id={contact_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert listed.status_code == 200
    assert len(listed.json()) == 1


def test_imap_sync_attaches_reply_and_skips_duplicates(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _register_and_login(client, "imap_sync@example.com")
    contact_id = _seed_sent_contact(client, db_session_factory, token, "jane@beta.com")

    client.put(
        "/api/v1/settings",
        json={
            "smtp_host": "smtp.gmail.com",
            "smtp_username": "seller@gmail.com",
            "smtp_password": "app-password",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    monkeypatch.setattr(
        "app.api.v1.replies.fetch_recent_replies_imap",
        lambda **_kwargs: [
            {
                "from_email": "jane@beta.com",
                "message_id": "<msg-123@beta.com>",
                "body": "Interested! Send me calendar times.",
            },
            {
                "from_email": "stranger@other.com",
                "message_id": "<msg-999@other.com>",
                "body": "Newsletter",
            },
        ],
    )

    first = client.post("/api/v1/replies/sync", headers={"Authorization": f"Bearer {token}"})
    assert first.status_code == 200
    assert first.json() == {"synced": 1, "skipped_duplicates": 0}

    with db_session_factory() as db:
        contact = db.get(Contact, contact_id)
        assert contact is not None
        assert contact.status == "replied"
        assert contact.follow_up_at is None

    # Second sync skips the already-recorded message ID
    second = client.post("/api/v1/replies/sync", headers={"Authorization": f"Bearer {token}"})
    assert second.status_code == 200
    assert second.json() == {"synced": 0, "skipped_duplicates": 1}
