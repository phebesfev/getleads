from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.models.outreach import Contact
from app.models.search import Company, Lead, LeadEvidence, SearchRun


def _register_and_login(client: TestClient) -> str:
    client.post(
        "/api/v1/auth/register",
        json={"email": "history@example.com", "password": "strongpassword123"},
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "history@example.com", "password": "strongpassword123"},
    )
    return str(resp.json()["access_token"])


def test_history_list_csv_export_and_br15_delete_keeps_contacts(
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
        company = Company(user_id=profile["user_id"], name="Beta Inc", name_normalized="beta inc")
        db.add(company)
        db.flush()

        lead_contacted = Lead(
            run_id=run.id,
            company_id=company.id,
            name="Alice Kept",
            role="VP Sales",
            linkedin_url="https://linkedin.com/in/alice-kept",
            fit_score=85,
        )
        lead_uncontacted = Lead(
            run_id=run.id,
            company_id=company.id,
            name="Bob Deleted",
            role="Engineer",
            fit_score=30,
        )
        db.add_all([lead_contacted, lead_uncontacted])
        db.flush()
        db.add(LeadEvidence(lead_id=lead_uncontacted.id, factors={"role_fit": 10}))

        contact = Contact(
            user_id=profile["user_id"],
            lead_id=lead_contacted.id,
            contact_address="alice@beta.com",
            status="sent",
            channel="email",
        )
        db.add(contact)
        db.commit()
        run_id = run.id
        contacted_lead_id = lead_contacted.id
        uncontacted_lead_id = lead_uncontacted.id
        contact_id = contact.id

    # List search history
    hist = client.get("/api/v1/searches", headers={"Authorization": f"Bearer {token}"})
    assert hist.status_code == 200
    assert [r["id"] for r in hist.json()] == [run_id]

    # Export search leads CSV
    leads_csv = client.get(
        f"/api/v1/searches/{run_id}/export",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert leads_csv.status_code == 200
    assert "text/csv" in leads_csv.headers["content-type"]
    assert "Alice Kept" in leads_csv.text
    assert "Bob Deleted" in leads_csv.text

    # Export contacts CSV
    contacts_csv = client.get(
        "/api/v1/contacts/export",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert contacts_csv.status_code == 200
    assert "text/csv" in contacts_csv.headers["content-type"]
    assert "alice@beta.com" in contacts_csv.text

    # Delete search run -> keeps contacted lead & contact (BR-15)
    del_resp = client.delete(
        f"/api/v1/searches/{run_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert del_resp.status_code == 204

    with db_session_factory() as db:
        assert db.get(SearchRun, run_id) is None
        assert db.get(Lead, uncontacted_lead_id) is None
        kept_lead = db.get(Lead, contacted_lead_id)
        assert kept_lead is not None
        assert kept_lead.run_id is None
        assert db.get(Contact, contact_id) is not None
