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
