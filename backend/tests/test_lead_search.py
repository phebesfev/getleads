import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.models.customer_profile import CustomerProfile
from app.models.job import JobStatus
from app.models.search import UsageLog


def _register_and_login(client: TestClient) -> str:
    client.post(
        "/api/v1/auth/register",
        json={"email": "searcher@example.com", "password": "strongpassword123"},
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "searcher@example.com", "password": "strongpassword123"},
    )
    return str(resp.json()["access_token"])


def test_lead_search_requires_reviewed_profile(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    token = _register_and_login(client)
    create_resp = client.post(
        "/api/v1/profiles",
        json={"company_name": "Acme", "target_roles": ["CTO"]},
        headers={"Authorization": f"Bearer {token}"},
    )
    profile_id = create_resp.json()["id"]

    with db_session_factory() as db:
        profile = db.get(CustomerProfile, profile_id)
        assert profile is not None
        profile.is_reviewed = False
        db.commit()

    resp = client.post(
        "/api/v1/searches",
        json={"profile_id": profile_id, "max_items": 10},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "profile_not_reviewed"


def test_lead_search_offline_fixture_deduplicates_and_logs_usage(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _register_and_login(client)
    profile_id = client.post(
        "/api/v1/profiles",
        json={"company_name": "Acme", "target_roles": ["VP Sales"]},
        headers={"Authorization": f"Bearer {token}"},
    ).json()["id"]

    monkeypatch.setattr(
        "app.services.lead_search.call_deepseek_json",
        lambda _sys, _usr: {"queries": ["site:linkedin.com/in VP Sales SaaS"]},
    )
    monkeypatch.setattr(
        "app.services.lead_scoring.call_deepseek_json",
        lambda _sys, _usr: {"scores": []},
    )
    monkeypatch.setattr(
        "app.services.lead_search.search_people_apify",
        lambda _queries, max_items=20, **_kwargs: [
            {
                "name": "Alice Smith",
                "role": "VP Sales",
                "company": "Beta Inc",
                "url": "https://linkedin.com/in/alice-smith/",
            },
            {
                "name": "Alice Smith Duplicate",
                "role": "VP Sales",
                "company": "Beta Inc",
                "url": "https://linkedin.com/in/alice-smith",
            },
            {
                "name": "Bob Jones",
                "role": "Head of Growth",
                "company": "Beta Inc",
                "url": "https://linkedin.com/in/bob-jones",
            },
        ][:max_items],
    )

    start_resp = client.post(
        "/api/v1/searches",
        json={"profile_id": profile_id, "max_items": 10},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert start_resp.status_code == 201
    job = start_resp.json()
    run_id = job["payload"]["run_id"]

    job_status = client.get(f"/api/v1/jobs/{job['id']}").json()
    assert job_status["status"] == JobStatus.SUCCEEDED.value, job_status.get("error")
    assert job_status["result"]["leads_saved"] == 2

    leads_resp = client.get(
        f"/api/v1/searches/{run_id}/leads",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert leads_resp.status_code == 200
    leads = leads_resp.json()
    assert len(leads) == 2
    assert {lead["name"] for lead in leads} == {"Alice Smith", "Bob Jones"}
    assert all(lead["company_name"] == "Beta Inc" for lead in leads)

    with db_session_factory() as db:
        usage_rows = list(db.query(UsageLog).all())
        assert len(usage_rows) == 3
