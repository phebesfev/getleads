from datetime import UTC, datetime, timedelta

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
        db.flush()
        db.add(
            Message(
                contact_id=contact.id,
                channel="email",
                subject="Quick question",
                body="Hi Jane, I wanted to ask about your operations.",
                status="sent",
                sent_at=datetime.now(UTC) - timedelta(hours=1),
            )
        )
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


def test_quoted_reply_keeps_only_the_new_text(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    token = _register_and_login(client, "quoted_reply@example.com")
    contact_id = _seed_sent_contact(client, db_session_factory, token, "jane@beta.com")

    resp = client.post(
        "/api/v1/replies",
        json={
            "contact_id": contact_id,
            "reply_text": (
                "hello On Fri, Jan 1, 2027 at 4:14 AM GetLeads <seller@example.com> wrote:\n"
                "> Hi Jane,\n"
                "> \n"
                "> Original outreach text.\n"
                "> --\n"
                "> Confidential footer"
            ),
            "channel": "email",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201
    assert resp.json()["reply_text"] == "hello"

    listed = client.get(
        f"/api/v1/replies?contact_id={contact_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert listed.json()[0]["reply_text"] == "hello"


def test_clean_reply_text_handles_wrapped_gmail_header() -> None:
    from app.services.reply_text import clean_reply_text

    raw = (
        "hello\n\n"
        "On Fri, Jan 1, 2027 at 4:14\u202fAM GetLeads <seller@example.com>\n"
        "wrote:\n"
        "> Hi Jane,"
    )
    assert clean_reply_text(raw) == "hello"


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
                "raw_body": "Interested! Send me calendar times.",
                "subject": "Re: Quick question",
                "in_reply_to": "",
                "references": "",
            },
            {
                "from_email": "jane@beta.com",
                "message_id": "<msg-old@beta.com>",
                "body": "hello",
                "raw_body": "hello\n\nOn Wed, Dec 30, 2026 Someone wrote:\n> Old unrelated note",
                "subject": "Re: Old unrelated note",
                "in_reply_to": "",
                "references": "",
            },
            {
                "from_email": "stranger@other.com",
                "message_id": "<msg-999@other.com>",
                "body": "Newsletter",
                "subject": "News",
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

    listed = client.get(
        f"/api/v1/replies?contact_id={contact_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert listed.status_code == 200
    assert [item["reply_text"] for item in listed.json()] == ["Interested! Send me calendar times."]

    messages = client.get(
        f"/api/v1/contacts/{contact_id}/messages",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert messages.status_code == 200
    assert len(messages.json()) == 1
    assert messages.json()[0]["subject"] == "Quick question"
    assert messages.json()[0]["status"] == "sent"
