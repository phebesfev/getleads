import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.models.outreach import Contact, Reply
from app.models.search import Company, DoNotContact, Lead, SearchRun


def _register_and_login(client: TestClient) -> str:
    client.post(
        "/api/v1/auth/register",
        json={"email": "classify@example.com", "password": "strongpassword123"},
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "classify@example.com", "password": "strongpassword123"},
    )
    return str(resp.json()["access_token"])


def test_suggest_and_confirm_unsubscribe_adds_to_dnc(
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
        db.flush()
        contact = Contact(
            user_id=profile["user_id"],
            lead_id=lead.id,
            contact_address="jane@beta.com",
            status="replied",
        )
        db.add(contact)
        db.flush()
        reply = Reply(
            contact_id=contact.id,
            reply_text="Please remove me from your list.",
            channel="email",
        )
        db.add(reply)
        db.commit()
        contact_id = contact.id
        reply_id = reply.id

    monkeypatch.setattr(
        "app.services.reply_classifier.call_deepseek_json",
        lambda _sys, _usr: {"outcome": "unsubscribe", "reason": "Asked to be removed"},
    )

    # Suggest does not save outcome yet
    suggest = client.post(
        f"/api/v1/replies/{reply_id}/suggest",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert suggest.status_code == 200
    assert suggest.json()["suggested_outcome"] == "unsubscribe"

    with db_session_factory() as db:
        r = db.get(Reply, reply_id)
        assert r is not None
        assert r.outcome is None

    # Confirm unsubscribe -> adds to do_not_contact
    confirm = client.post(
        f"/api/v1/replies/{reply_id}/confirm",
        json={"outcome": "unsubscribe"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert confirm.status_code == 200
    assert confirm.json()["outcome"] == "unsubscribe"
    assert confirm.json()["asks_to_stop"] is True

    with db_session_factory() as db:
        c = db.get(Contact, contact_id)
        assert c is not None
        assert c.status == "do_not_contact"
        dnc_rows = list(db.query(DoNotContact).all())
        assert len(dnc_rows) == 1
        assert dnc_rows[0].contact_address == "jane@beta.com"
