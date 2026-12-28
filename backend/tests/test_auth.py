from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.models.job import Job
from app.models.user import User, UserRole
from app.repositories.base import BaseRepository


def test_register_login_and_me(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "seller@example.com", "password": "strongpassword123"},
    )
    assert reg.status_code == 201
    user = reg.json()
    assert user["email"] == "seller@example.com"
    assert user["role"] == UserRole.SELLER.value
    assert user["is_active"] is True

    # Duplicate email is rejected
    dup = client.post(
        "/api/v1/auth/register",
        json={"email": "seller@example.com", "password": "strongpassword123"},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "conflict"

    # Login succeeds
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "seller@example.com", "password": "strongpassword123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    # /me returns the signed-in user
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "seller@example.com"


def test_wrong_password_and_deactivated_user_rejected(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    client.post(
        "/api/v1/auth/register",
        json={"email": "blocked@example.com", "password": "strongpassword123"},
    )

    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "blocked@example.com", "password": "wrongpassword"},
    )
    assert bad.status_code == 401

    # Deactivate user in DB
    with db_session_factory() as db:
        user = db.query(User).filter(User.email == "blocked@example.com").one()
        user.is_active = False
        db.commit()

    deactivated = client.post(
        "/api/v1/auth/login",
        json={"email": "blocked@example.com", "password": "strongpassword123"},
    )
    assert deactivated.status_code == 401


def test_base_repository_scopes_by_user_id(
    db_session_factory: sessionmaker[Session],
) -> None:
    with db_session_factory() as db:
        seller_a = User(email="a@example.com", hashed_password="x")
        seller_b = User(email="b@example.com", hashed_password="x")
        db.add_all([seller_a, seller_b])
        db.commit()
        db.refresh(seller_a)
        db.refresh(seller_b)

        job_a = Job(job_type="echo", user_id=seller_a.id)
        job_b = Job(job_type="echo", user_id=seller_b.id)
        db.add_all([job_a, job_b])
        db.commit()
        db.refresh(job_a)
        db.refresh(job_b)

        repo_a = BaseRepository(db, Job, user_id=seller_a.id)
        assert repo_a.get_by_id(job_a.id) is not None
        assert repo_a.get_by_id(job_b.id) is None
        assert [j.id for j in repo_a.list_all()] == [job_a.id]


def test_forgot_and_reset_password(
    client: TestClient,
    monkeypatch,
) -> None:
    import re

    from app.core.config import get_settings

    # Register user
    client.post(
        "/api/v1/auth/register",
        json={"email": "resetme@example.com", "password": "oldpassword123"},
    )

    # Configure system SMTP for test
    settings = get_settings()
    monkeypatch.setattr(settings, "smtp_host", "smtp.gmail.com")
    monkeypatch.setattr(settings, "smtp_from_email", "noreply@example.com")

    sent_emails: list[dict[str, object]] = []
    monkeypatch.setattr(
        "app.api.v1.auth.send_email_smtp",
        lambda **kwargs: sent_emails.append(kwargs),
    )

    # Request reset
    resp = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "resetme@example.com"},
    )
    assert resp.status_code == 200
    assert len(sent_emails) == 1
    assert sent_emails[0]["to_email"] == "resetme@example.com"

    # Extract token from emailed reset link
    body = str(sent_emails[0]["body"])
    match = re.search(r"token=([^\s]+)", body)
    assert match is not None
    reset_token = match.group(1)

    # Reset with invalid token fails
    bad = client.post(
        "/api/v1/auth/reset-password",
        json={"token": "not-a-valid-token", "new_password": "newpassword123"},
    )
    assert bad.status_code == 401

    # Reset with valid token succeeds
    ok = client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "newpassword123"},
    )
    assert ok.status_code == 200

    # Old password fails, new password works
    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": "resetme@example.com", "password": "oldpassword123"},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "resetme@example.com", "password": "newpassword123"},
    )
    assert new_login.status_code == 200


def test_weak_password_rejected_on_register(client: TestClient) -> None:
    for weak in ("12345678", "onlyletters"):
        resp = client.post(
            "/api/v1/auth/register",
            json={"email": "weak@example.com", "password": weak},
        )
        assert resp.status_code == 422
        assert resp.json()["error"]["code"] == "validation_error"


def test_logout_revokes_token(client: TestClient) -> None:
    client.post(
        "/api/v1/auth/register",
        json={"email": "logout@example.com", "password": "strongpassword123"},
    )
    token = client.post(
        "/api/v1/auth/login",
        json={"email": "logout@example.com", "password": "strongpassword123"},
    ).json()["access_token"]

    out = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert out.status_code == 200

    me_after = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_after.status_code == 401


def test_cookie_auth_login_and_logout(client: TestClient) -> None:
    client.post(
        "/api/v1/auth/register",
        json={"email": "cookie@example.com", "password": "strongpassword123"},
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "cookie@example.com", "password": "strongpassword123"},
    )
    assert login.status_code == 200
    assert "access_token" in login.cookies

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "cookie@example.com"

    out = client.post("/api/v1/auth/logout")
    assert out.status_code == 200

    me_after = client.get("/api/v1/auth/me")
    assert me_after.status_code == 401
