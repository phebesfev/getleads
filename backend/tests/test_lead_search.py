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
    assert all(lead["role"] == "VP Sales" or lead["role"] == "Head of Growth" for lead in leads)

    with db_session_factory() as db:
        usage_rows = list(db.query(UsageLog).all())
        assert len(usage_rows) == 4


def test_lead_search_drops_google_pages_that_are_not_buyers(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _register_and_login(client)
    profile_id = client.post(
        "/api/v1/profiles",
        json={
            "company_name": "Askuala Link",
            "product_description": "School management software",
            "location": "Ethiopia",
            "target_roles": ["School Principal"],
        },
        headers={"Authorization": f"Bearer {token}"},
    ).json()["id"]

    monkeypatch.setattr(
        "app.services.lead_search.call_deepseek_json",
        lambda _sys, _usr: {
            "queries": ["school principal Ethiopia"],
            "job_titles": ["School Principal"],
            "company_query": "school Ethiopia",
        },
    )
    monkeypatch.setattr(
        "app.services.lead_scoring.call_deepseek_json",
        lambda _sys, _usr: {"scores": []},
    )
    monkeypatch.setattr(
        "app.services.lead_search.search_people_apify",
        lambda _queries, max_items=20, **_kwargs: [
            {
                "name": "Hanna Bekele",
                "role": "School Principal",
                "company": "Blue Nile Academy",
                "url": "https://linkedin.com/in/hanna-bekele",
            },
            {
                "name": "School Management Software for Ethiopia - SchoolDeck",
                "role": "",
                "company": "Unknown",
                "url": "https://tfa.schooldeck.app/school-management-software/ethiopia",
            },
        ][:max_items],
    )
    monkeypatch.setattr(
        "app.services.lead_search.search_google_apify",
        lambda _queries, max_items=20: [
            {
                "title": "Emerging Technologies and Edtech",
                "url": "https://shega.co/news/emerging-technologies-and-edtech-in-ethiopia",
                "description": "A news article about EdTech in Ethiopia.",
            },
            {
                "title": "Regulating and certifying EdTech startups in Ethiopia.",
                "url": "https://www.youtube.com/watch?v=S53crEIR5uc",
                "description": "A video about EdTech regulation.",
            },
        ][:max_items],
    )
    monkeypatch.setattr(
        "app.services.lead_qualify.call_deepseek_json",
        lambda _sys, _usr: {"leads": []},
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
    assert job_status["status"] == "succeeded", job_status.get("error")

    leads = client.get(
        f"/api/v1/searches/{run_id}/leads",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    assert len(leads) == 1
    assert leads[0]["name"] == "Hanna Bekele"
    assert leads[0]["role"] == "School Principal"
    assert leads[0]["company_name"] == "Blue Nile Academy"


def test_search_uses_country_and_buyer_words_not_product(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _register_and_login(client)
    profile_id = client.post(
        "/api/v1/profiles",
        json={
            "company_name": "Askuala Link",
            "product_description": "School management software",
            "industry": "Education Technology",
            "location": "Bahir Dar, Amhara, Ethiopia",
            "target_roles": ["School Principal"],
        },
        headers={"Authorization": f"Bearer {token}"},
    ).json()["id"]

    seen: dict[str, object] = {}

    monkeypatch.setattr(
        "app.services.lead_search.call_deepseek_json",
        lambda _sys, _usr: {
            "queries": ["private school owners Ethiopia school management software"],
            "job_titles": ["School Principal"],
            "company_query": "school management software Ethiopia",
        },
    )
    monkeypatch.setattr(
        "app.services.lead_scoring.call_deepseek_json",
        lambda _sys, _usr: {"scores": []},
    )

    def _people(queries, max_items=20, **kwargs):
        seen["people_queries"] = queries
        seen["people_locations"] = kwargs.get("locations")
        return [
            {
                "name": "Hanna Bekele",
                "role": "School Principal",
                "company": "Blue Nile Academy",
                "url": "https://linkedin.com/in/hanna-bekele",
            }
        ][:max_items]

    def _pages(queries, max_results_per=3):
        seen.setdefault("public_queries", queries)
        return []

    def _google(queries, max_items=20):
        seen["google_queries"] = queries
        return []

    def _companies(query, max_items=10, **kwargs):
        seen["company_query"] = query
        seen["company_locations"] = kwargs.get("locations")
        return []

    monkeypatch.setattr("app.services.lead_search.search_people_apify", _people)
    monkeypatch.setattr("app.services.lead_search.read_public_pages", _pages)
    monkeypatch.setattr("app.services.lead_search.search_google_apify", _google)
    monkeypatch.setattr("app.services.lead_search.search_companies_apify", _companies)
    monkeypatch.setattr(
        "app.services.lead_qualify.call_deepseek_json",
        lambda _sys, _usr: {"leads": []},
    )

    start_resp = client.post(
        "/api/v1/searches",
        json={"profile_id": profile_id, "max_items": 10},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert start_resp.status_code == 201
    job = start_resp.json()
    job_status = client.get(f"/api/v1/jobs/{job['id']}").json()
    assert job_status["status"] == "succeeded", job_status.get("error")
    assert seen["people_locations"] == ["Ethiopia"]
    assert seen["company_locations"] == ["Ethiopia"]
    assert "school" in str(seen["people_queries"][0]).lower()
    assert "ethiopia" in str(seen["people_queries"][0]).lower()
    assert all("software" not in str(query).lower() for query in seen["public_queries"])
    assert all("directory" in str(query).lower() or "news" in str(query).lower() or "school" in str(query).lower() for query in seen["public_queries"])
    assert "software" not in str(seen["company_query"]).lower()
    assert "school" in str(seen["company_query"]).lower()
    assert "ethiopia" in str(seen["company_query"]).lower()


def test_search_keeps_company_pages_and_public_people_with_linkedin(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _register_and_login(client)
    profile_id = client.post(
        "/api/v1/profiles",
        json={
            "company_name": "Askuala Link",
            "product_description": "School management software",
            "industry": "Education",
            "location": "Ethiopia",
            "target_roles": ["School Principal"],
        },
        headers={"Authorization": f"Bearer {token}"},
    ).json()["id"]

    monkeypatch.setattr(
        "app.services.lead_search.call_deepseek_json",
        lambda _sys, _usr: {"searchQuery": "school principal Ethiopia", "job_titles": ["School Principal"]},
    )
    monkeypatch.setattr(
        "app.services.lead_scoring.call_deepseek_json",
        lambda _sys, _usr: {"scores": []},
    )
    monkeypatch.setattr(
        "app.services.lead_search.search_people_apify",
        lambda _queries, max_items=20, **_kwargs: [
            {
                    "name": f"School Principal {['One', 'Two', 'Three', 'Four', 'Five', 'Six'][index - 1]}",
                    "role": "School Principal",
                    "company": f"School {index}",
                    "url": f"https://linkedin.com/in/principal-{index}",
            }
            for index in range(1, 7)
        ][:max_items],
    )
    monkeypatch.setattr(
        "app.services.lead_search.search_companies_apify",
        lambda _query, max_items=10, **_kwargs: [
            {
                "name": "Blue Nile Academy",
                "role": "Company page",
                "company": "Blue Nile Academy",
                "url": "https://linkedin.com/company/blue-nile-academy",
            },
            {
                "name": "Hill Side School",
                "role": "Company page",
                "company": "Hill Side School",
                "url": "https://linkedin.com/company/hill-side-school",
            },
        ][:max_items],
    )
    monkeypatch.setattr(
        "app.services.lead_search.read_public_pages",
        lambda _queries, max_results_per=3: [
            {
                "title": "Staff",
                "url": "https://school.example/staff",
                "text": "Hanna Bekele is the School Principal at Sunrise Academy in Ethiopia.",
            }
        ],
    )
    monkeypatch.setattr(
        "app.services.lead_qualify.call_deepseek_json",
        lambda _sys, _usr: {
            "leads": [
                {
                    "name": "Hanna Bekele",
                    "role": "School Principal",
                    "company": "Sunrise Academy",
                    "url": "https://school.example/staff",
                }
            ]
        },
    )

    start_resp = client.post(
        "/api/v1/searches",
        json={"profile_id": profile_id, "max_items": 6},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert start_resp.status_code == 201
    job = start_resp.json()
    run_id = job["payload"]["run_id"]
    job_status = client.get(f"/api/v1/jobs/{job['id']}").json()
    assert job_status["status"] == "succeeded", job_status.get("error")

    leads = client.get(
        f"/api/v1/searches/{run_id}/leads",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    urls = [lead["linkedin_url"] for lead in leads]
    assert any("/company/" in url for url in urls)
    assert any("school.example/staff" in url for url in urls)
    assert any("/in/" in url for url in urls)


def test_search_widens_when_first_scores_are_weak(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _register_and_login(client)
    profile_id = client.post(
        "/api/v1/profiles",
        json={
            "company_name": "Askuala Link",
            "product_description": "School management software",
            "industry": "Education",
            "location": "Ethiopia",
            "target_roles": ["School Principal", "School Owner"],
        },
        headers={"Authorization": f"Bearer {token}"},
    ).json()["id"]

    calls = {"people": 0}

    monkeypatch.setattr(
        "app.services.lead_search.call_deepseek_json",
        lambda _sys, _usr: {"searchQuery": "school principal Ethiopia", "job_titles": ["School Principal", "School Owner"]},
    )

    def _score(_sys, user_content):
        import re

        ids = re.findall(r"'lead_id': '([^']+)'", user_content)
        return {
            "scores": [
                {
                    "lead_id": lead_id,
                    "factors": {
                        "role_fit": 8,
                        "company_fit": 8,
                        "pain_match": 8,
                        "seniority": 8,
                        "reachability": 8,
                    },
                    "reason": "Weak first pass.",
                    "claims": [],
                    "unknowns": [],
                }
                for lead_id in ids
            ]
        }

    monkeypatch.setattr("app.services.lead_scoring.call_deepseek_json", _score)

    def _people(_queries, max_items=20, **_kwargs):
        calls["people"] += 1
        if calls["people"] == 1:
            return [
                {
                    "name": "Hanna Bekele",
                    "role": "School Principal",
                    "company": "Blue Nile Academy",
                    "url": "https://linkedin.com/in/hanna-bekele",
                }
            ][:max_items]
        return [
            {
                "name": "Marta Alemu",
                "role": "School Owner",
                "company": "Sunrise Academy",
                "url": "https://linkedin.com/in/marta-alemu",
            }
        ][:max_items]

    monkeypatch.setattr("app.services.lead_search.search_people_apify", _people)

    start_resp = client.post(
        "/api/v1/searches",
        json={"profile_id": profile_id, "max_items": 10},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert start_resp.status_code == 201
    job = start_resp.json()
    run_id = job["payload"]["run_id"]
    job_status = client.get(f"/api/v1/jobs/{job['id']}").json()
    assert job_status["status"] == "succeeded", job_status.get("error")
    assert calls["people"] == 2

    leads = client.get(
        f"/api/v1/searches/{run_id}/leads",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    assert {lead["name"] for lead in leads} == {"Hanna Bekele", "Marta Alemu"}


def test_empty_linkedin_people_falls_back_to_google_people(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _register_and_login(client)
    profile_id = client.post(
        "/api/v1/profiles",
        json={
            "company_name": "Askuala Link",
            "product_description": "School management software",
            "industry": "Education",
            "location": "Ethiopia",
            "target_roles": ["School Principal"],
        },
        headers={"Authorization": f"Bearer {token}"},
    ).json()["id"]

    monkeypatch.setattr(
        "app.services.lead_search.call_deepseek_json",
        lambda _sys, _usr: {"searchQuery": "school principal Ethiopia", "job_titles": ["School Principal"]},
    )
    monkeypatch.setattr(
        "app.services.lead_scoring.call_deepseek_json",
        lambda _sys, _usr: {"scores": []},
    )
    monkeypatch.setattr(
        "app.services.lead_search.search_people_apify",
        lambda *_args, **_kwargs: [],
    )
    monkeypatch.setattr(
        "app.services.lead_search.search_google_apify",
        lambda _queries, max_items=20: [
            {
                "title": "Hanna Bekele - School Principal at Blue Nile Academy | LinkedIn",
                "url": "https://linkedin.com/in/hanna-bekele",
                "description": "School Principal at Blue Nile Academy",
            }
        ][:max_items],
    )
    monkeypatch.setattr(
        "app.services.lead_qualify.call_deepseek_json",
        lambda _sys, _usr: {"leads": []},
    )

    start_resp = client.post(
        "/api/v1/searches",
        json={"profile_id": profile_id, "max_items": 10},
        headers={"Authorization": f"Bearer {token}"},
    )
    job = start_resp.json()
    run_id = job["payload"]["run_id"]
    job_status = client.get(f"/api/v1/jobs/{job['id']}").json()
    assert job_status["status"] == "succeeded", job_status.get("error")
    leads = client.get(
        f"/api/v1/searches/{run_id}/leads",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    assert len(leads) == 1
    assert leads[0]["name"] == "Hanna Bekele"
    assert leads[0]["company_name"] == "Blue Nile Academy"


def test_mixed_seller_search_is_not_forced_to_school_only(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _register_and_login(client)
    profile_id = client.post(
        "/api/v1/profiles",
        json={
            "company_name": "Genshifter Technologies",
            "product_description": "IT services, ERP systems, and school management systems",
            "industry": "IT services",
            "location": "Seattle, Washington, USA; Addis Ababa, Ethiopia",
            "target_roles": ["IT Manager", "School Principal", "Hospital Administrator"],
        },
        headers={"Authorization": f"Bearer {token}"},
    ).json()["id"]

    seen: dict[str, object] = {}
    monkeypatch.setattr(
        "app.services.lead_search.call_deepseek_json",
        lambda _sys, _usr: {
            "searchQuery": "IT Manager Ethiopia",
            "job_titles": ["IT Manager", "Hospital Administrator"],
        },
    )
    monkeypatch.setattr(
        "app.services.lead_scoring.call_deepseek_json",
        lambda _sys, _usr: {"scores": []},
    )

    def _people(queries, max_items=20, **kwargs):
        seen["people_queries"] = queries
        seen["people_titles"] = kwargs.get("current_job_titles")
        seen["people_locations"] = kwargs.get("locations")
        return [
            {
                "name": "Hanna Bekele",
                "role": "IT Manager",
                "company": "Blue Nile Trading",
                "url": "https://linkedin.com/in/hanna-bekele",
            }
        ][:max_items]

    def _companies(query, max_items=10, **kwargs):
        seen.setdefault("company_queries", [])
        seen["company_queries"].append(query)
        seen["company_locations"] = kwargs.get("locations")
        return []

    monkeypatch.setattr("app.services.lead_search.search_people_apify", _people)
    monkeypatch.setattr("app.services.lead_search.search_companies_apify", _companies)

    start_resp = client.post(
        "/api/v1/searches",
        json={"profile_id": profile_id, "max_items": 10},
        headers={"Authorization": f"Bearer {token}"},
    )
    job = start_resp.json()
    job_status = client.get(f"/api/v1/jobs/{job['id']}").json()
    assert job_status["status"] == "succeeded", job_status.get("error")
    assert seen["people_locations"] == ["Ethiopia", "United States"]
    assert "school principal" not in str(seen["people_queries"][0]).lower()
    assert "ethiopia" in str(seen["people_queries"][0]).lower()
    assert seen["people_titles"] != ["School Principal", "School Owner", "Head of School", "School Administrator"]
    assert any("school" in str(query).lower() for query in seen["company_queries"])
    assert any("hospital" in str(query).lower() for query in seen["company_queries"])
