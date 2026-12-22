from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import hash_password
from app.models.user import User, UserRole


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


def test_profile_crud_and_privacy(client: TestClient) -> None:
    token_a = _register_and_login(client, "seller_a@example.com")
    token_b = _register_and_login(client, "seller_b@example.com")

    # Seller A creates a reviewed profile
    create_resp = client.post(
        "/api/v1/profiles",
        json={
            "company_name": "Acme Corp",
            "website_url": "https://acme.example.com",
            "summary": "B2B SaaS",
            "target_roles": ["VP Sales"],
        },
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert create_resp.status_code == 201
    profile = create_resp.json()
    profile_id = profile["id"]
    assert profile["is_reviewed"] is True

    # Seller A can list, get, update, and delete it
    list_resp = client.get("/api/v1/profiles", headers={"Authorization": f"Bearer {token_a}"})
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    # Seller B cannot see or edit Seller A's profile
    other_get = client.get(
        f"/api/v1/profiles/{profile_id}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert other_get.status_code == 404

    patch_resp = client.patch(
        f"/api/v1/profiles/{profile_id}",
        json={"company_name": "Acme Updated"},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["company_name"] == "Acme Updated"

    del_resp = client.delete(
        f"/api/v1/profiles/{profile_id}",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert del_resp.status_code == 204


def test_admin_can_create_and_deactivate_seller(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    # Seed an admin user directly
    with db_session_factory() as db:
        admin = User(
            email="admin@example.com",
            hashed_password=hash_password("adminpassword123"),
            role=UserRole.ADMIN.value,
        )
        db.add(admin)
        db.commit()

    admin_token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "adminpassword123"},
    ).json()["access_token"]

    # Non-admin seller is forbidden
    seller_token = _register_and_login(client, "normal@example.com")
    forbidden = client.get(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {seller_token}"},
    )
    assert forbidden.status_code == 403

    # Admin creates a new seller
    created = client.post(
        "/api/v1/admin/users",
        json={"email": "managed@example.com", "password": "strongpassword123"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert created.status_code == 201
    managed_id = created.json()["id"]

    # Admin deactivates the seller
    deactivated = client.patch(
        f"/api/v1/admin/users/{managed_id}",
        json={"is_active": False},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["is_active"] is False

    # Deactivated seller can no longer sign in
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "managed@example.com", "password": "strongpassword123"},
    )
    assert login_resp.status_code == 401
