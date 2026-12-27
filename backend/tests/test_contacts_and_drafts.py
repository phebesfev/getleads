import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.models.search import Company, Lead, SearchRun


def _register_and_login(client: TestClient) -> str:
    client.post(
        "/api/v1/auth/register",
        json={"email": "outreach@example.com", "password": "strongpassword123"},
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "outreach@example.com", "password": "strongpassword123"},
    )
    return str(resp.json()["access_token"])


def test_contact_draft_and_br01_approval_reset(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _register_and_login(client)
    profile = client.post(
        "/api/v1/profiles",
        json={"company_name": "Acme", "value_proposition": "Save 30% churn"},
        headers={"Authorization": f"Bearer {token}"},
    ).json()

    # Seed a SearchRun + Company + Lead
    with db_session_factory() as db:
        run = SearchRun(profile_id=profile["id"], user_id=profile["user_id"], status="succeeded")
        db.add(run)
        db.flush()
        company = Company(user_id=profile["user_id"], name="Beta", name_normalized="beta")
        db.add(company)
        db.flush()
        lead = Lead(run_id=run.id, company_id=company.id, name="Jane Doe", role="VP Sales")
        db.add(lead)
        db.commit()
        lead_id = lead.id

    # Create Contact
    c_resp = client.post(
        "/api/v1/contacts",
        json={"lead_id": lead_id, "contact_address": "jane@beta.com", "channel": "email"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert c_resp.status_code == 201
    contact_id = c_resp.json()["id"]

    # Draft message
    monkeypatch.setattr(
        "app.services.message_drafter.call_gemini_json",
        lambda _sys, _usr: {"subject": "Quick question", "body": "Hi Jane, saw your role."},
    )
    d_resp = client.post(
        f"/api/v1/contacts/{contact_id}/draft",
        json={"channel": "email", "language": "en"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert d_resp.status_code == 201
    msg = d_resp.json()
    msg_id = msg["id"]
    assert msg["is_approved"] is False
    assert msg["version"] == 1

    # Approve message (BR-01)
    a_resp = client.post(
        f"/api/v1/contacts/{contact_id}/messages/{msg_id}/approve",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert a_resp.status_code == 200
    assert a_resp.json()["is_approved"] is True
    assert a_resp.json()["approved_version"] == 1

    # Editing body resets approval and increments version (BR-01)
    u_resp = client.patch(
        f"/api/v1/contacts/{contact_id}/messages/{msg_id}",
        json={"body": "Hi Jane, updated body."},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert u_resp.status_code == 200
    assert u_resp.json()["is_approved"] is False
    assert u_resp.json()["approved_version"] is None
    assert u_resp.json()["version"] == 2
