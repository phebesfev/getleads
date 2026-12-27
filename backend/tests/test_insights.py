import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.models.outreach import Contact, Reply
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


def test_insights_extract_filter_feed_into_draft_and_delete(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _register_and_login(client, "insights@example.com")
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
            contact_address="jane@beta.com",
            status="replied",
            channel="email",
        )
        db.add(contact)
        db.flush()
        reply = Reply(
            contact_id=contact.id,
            reply_text="Short emails work best for me — let's chat.",
            channel="email",
            outcome="interested",
        )
        db.add(reply)
        db.commit()
        contact_id = contact.id
        reply_id = reply.id

    monkeypatch.setattr(
        "app.services.insights.call_deepseek_json",
        lambda _sys, _usr: {
            "category": "tone",
            "observation": "Keep initial emails under 3 sentences.",
        },
    )

    # Extract insight from reply
    ext = client.post(
        f"/api/v1/insights/from-reply/{reply_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert ext.status_code == 201
    insight_id = ext.json()["id"]
    assert ext.json()["category"] == "tone"
    assert ext.json()["channel"] == "email"
    assert ext.json()["outcome"] == "interested"

    # Manual LinkedIn insight (should be excluded by email filter)
    manual = client.post(
        "/api/v1/insights",
        json={
            "category": "timing",
            "channel": "linkedin",
            "observation": "Morning DMs get faster replies.",
            "outcome": "interested",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert manual.status_code == 201

    # Filter by category, channel, outcome
    filtered = client.get(
        "/api/v1/insights?category=tone&channel=email&outcome=interested",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1
    assert filtered.json()[0]["id"] == insight_id

    # Verify draft prompt receives relevant email insight (and not LinkedIn insight)
    captured_prompts: list[str] = []

    def _fake_gemini(_sys: str, user_content: str) -> dict[str, str]:
        captured_prompts.append(user_content)
        return {"subject": "Quick note", "body": "Hi Jane, brief note."}

    monkeypatch.setattr("app.services.message_drafter.call_gemini_json", _fake_gemini)
    draft = client.post(
        f"/api/v1/contacts/{contact_id}/draft",
        json={"channel": "email", "language": "en"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert draft.status_code == 201
    assert len(captured_prompts) == 1
    assert "Keep initial emails under 3 sentences." in captured_prompts[0]
    assert "Morning DMs get faster replies." not in captured_prompts[0]

    # Delete insight
    deleted = client.delete(
        f"/api/v1/insights/{insight_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert deleted.status_code == 204
    after = client.get(
        "/api/v1/insights?channel=email",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert after.json() == []
