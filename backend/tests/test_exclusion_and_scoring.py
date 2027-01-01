from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.models.search import DoNotContact
from app.models.user import User


def _register_and_login(client: TestClient) -> str:
    client.post(
        "/api/v1/auth/register",
        json={"email": "scorer@example.com", "password": "strongpassword123"},
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "scorer@example.com", "password": "strongpassword123"},
    )
    return str(resp.json()["access_token"])


def test_exclusion_and_evidence_based_scoring(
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

    # Add Alice to do_not_contact
    with db_session_factory() as db:
        user = db.query(User).filter(User.email == "scorer@example.com").one()
        db.add(
            DoNotContact(
                user_id=user.id,
                contact_address="https://linkedin.com/in/alice-blocked/",
                reason="Asked to stop",
            )
        )
        db.commit()

    monkeypatch.setattr(
        "app.services.lead_search.call_deepseek_json",
        lambda _sys, _usr: {"queries": ["site:linkedin.com/in VP Sales"]},
    )
    monkeypatch.setattr(
        "app.services.lead_search.search_people_apify",
        lambda _queries, max_items=20, **_kwargs: [
            {
                "name": "Alice Blocked",
                "role": "VP Sales",
                "company": "Beta Inc",
                "url": "https://linkedin.com/in/alice-blocked",
            },
            {
                "name": "Bob Valid",
                "role": "VP Sales",
                "company": "Gamma Inc",
                "url": "https://linkedin.com/in/bob-valid",
            },
        ][:max_items],
    )

    def _fake_scoring(_sys: str, user_content: str) -> dict[str, Any]:
        # Extract lead_id from the prompt payload
        import re

        match = re.search(r"'lead_id': '([^']+)'", user_content)
        lead_id = match.group(1) if match else ""
        return {
            "scores": [
                {
                    "lead_id": lead_id,
                    "factors": {
                        "role_fit": 25,  # should be capped at 20
                        "company_fit": 15,
                        "pain_match": 10,
                        "seniority": 18,
                        "reachability": 12,
                    },
                    "reason": "Strong VP Sales fit at Gamma Inc.",
                    "claims": [
                        {
                            "claim": "VP Sales at Gamma Inc",
                            "source_url": "https://linkedin.com/in/bob-valid",
                        },
                        {
                            "claim": "Unsupported claim without URL",
                            "source_url": "not-a-url",
                        },
                    ],
                    "unknowns": ["Budget cycle", "Team size"],
                }
            ]
        }

    monkeypatch.setattr("app.services.lead_scoring.call_deepseek_json", _fake_scoring)

    start_resp = client.post(
        "/api/v1/searches",
        json={"profile_id": profile_id, "max_items": 10},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert start_resp.status_code == 201
    run_id = start_resp.json()["payload"]["run_id"]

    leads_resp = client.get(
        f"/api/v1/searches/{run_id}/leads",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert leads_resp.status_code == 200
    leads = leads_resp.json()
    assert len(leads) == 1
    bob = leads[0]
    assert bob["name"] == "Bob Valid"
    # 20 (capped from 25) + 15 + 10 + 18 + 12 = 75
    assert bob["fit_score"] == 75.0
    assert bob["factors"]["role_fit"] == 20
    assert len(bob["claims"]) == 1
    assert bob["claims"][0]["source_url"] == "https://linkedin.com/in/bob-valid"
    assert bob["unknowns"] == ["Budget cycle", "Team size"]
