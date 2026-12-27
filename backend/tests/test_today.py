from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.models.outreach import Contact, Reply
from app.models.search import Company, Lead, SearchRun


def _register_and_login(client: TestClient) -> str:
    client.post(
        "/api/v1/auth/register",
        json={"email": "today@example.com", "password": "strongpassword123"},
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "today@example.com", "password": "strongpassword123"},
    )
    return str(resp.json()["access_token"])


def test_today_promotes_due_contacts_and_returns_summary(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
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

        lead_replied = Lead(
            run_id=run.id, company_id=company.id, name="Alice Replied", fit_score=80
        )
        lead_due = Lead(run_id=run.id, company_id=company.id, name="Bob Due", fit_score=70)
        lead_next = Lead(run_id=run.id, company_id=company.id, name="Carol Next", fit_score=95)
        db.add_all([lead_replied, lead_due, lead_next])
        db.flush()

        contact_replied = Contact(
            user_id=profile["user_id"],
            lead_id=lead_replied.id,
            contact_address="alice@beta.com",
            status="replied",
        )
        contact_due = Contact(
            user_id=profile["user_id"],
            lead_id=lead_due.id,
            contact_address="bob@beta.com",
            status="sent",
            follow_up_at=datetime.now(UTC) - timedelta(hours=2),
            follow_up_count=0,
        )
        db.add_all([contact_replied, contact_due])
        db.flush()
        db.add(
            Reply(
                contact_id=contact_replied.id,
                reply_text="Yes, let's chat!",
                channel="email",
            )
        )
        db.commit()
        due_id = contact_due.id

    resp = client.get("/api/v1/today", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    data = resp.json()

    assert len(data["replies_to_answer"]) == 1
    assert data["replies_to_answer"][0]["lead_name"] == "Alice Replied"

    assert len(data["follow_ups_due"]) == 1
    assert data["follow_ups_due"][0]["lead_name"] == "Bob Due"

    assert len(data["best_next_leads"]) == 1
    assert data["best_next_leads"][0]["name"] == "Carol Next"

    with db_session_factory() as db:
        refreshed_due = db.get(Contact, due_id)
        assert refreshed_due is not None
        assert refreshed_due.status == "follow_up_due"
