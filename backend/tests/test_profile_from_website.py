from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.models.job import JobStatus


def _register_and_login(client: TestClient) -> str:
    client.post(
        "/api/v1/auth/register",
        json={"email": "founder@example.com", "password": "strongpassword123"},
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "founder@example.com", "password": "strongpassword123"},
    )
    return str(resp.json()["access_token"])


def test_profile_from_website_blocks_internal_urls(client: TestClient) -> None:
    token = _register_and_login(client)
    for bad_url in ("http://127.0.0.1:8000", "http://localhost/admin", "ftp://example.com"):
        resp = client.post(
            "/api/v1/profiles/from-website",
            json={"url": bad_url},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 422
        assert resp.json()["error"]["code"] == "invalid_url"


def test_profile_from_website_offline_fixture(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _register_and_login(client)

    # Mock DNS resolution so the test runs completely offline
    monkeypatch.setattr(
        "app.core.url_validator.socket.getaddrinfo",
        lambda *_args, **_kwargs: [(2, 1, 6, "", ("93.184.216.34", 0))],
    )
    # Mock website fetch
    monkeypatch.setattr(
        "app.services.profile_from_website.fetch_website_text",
        lambda _url: "Acme Analytics helps B2B SaaS teams track churn.",
    )

    # Mock DeepSeek 3-step JSON responses
    responses: list[dict[str, Any]] = [
        {
            "company_name": "Acme Analytics",
            "summary": "B2B SaaS churn analytics platform.",
            "product_description": "Real-time churn prediction dashboard.",
        },
        {
            "target_buyers": ["VP of Customer Success", "Head of Revenue"],
            "pain_points": ["Unexpected customer churn", "Manual spreadsheet tracking"],
        },
        {
            "value_proposition": "Predict and prevent SaaS churn before renewals.",
        },
    ]
    call_count = 0

    def _fake_deepseek(_system: str, _user: str) -> dict[str, Any]:
        nonlocal call_count
        res = responses[call_count]
        call_count += 1
        return res

    monkeypatch.setattr("app.services.profile_from_website.call_deepseek_json", _fake_deepseek)

    create_resp = client.post(
        "/api/v1/profiles/from-website",
        json={"url": "https://example.com"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert create_resp.status_code == 201
    job_id = create_resp.json()["id"]

    job_resp = client.get(f"/api/v1/jobs/{job_id}")
    assert job_resp.status_code == 200
    job = job_resp.json()
    assert job["status"] == JobStatus.SUCCEEDED.value
    assert job["progress"] == 100
    assert job["result"]["company_name"] == "Acme Analytics"
    assert job["result"]["website_url"] == "https://example.com"
    assert job["result"]["target_buyers"] == ["VP of Customer Success", "Head of Revenue"]
