from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import Base, create_db_engine, get_db
from app.main import create_app


@pytest.fixture()
def db_session_factory(tmp_path: Path) -> sessionmaker[Session]:
    db_file = tmp_path / "test.db"
    engine = create_db_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


@pytest.fixture()
def client(
    db_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[TestClient, None, None]:
    monkeypatch.setattr("app.api.v1.jobs.SessionLocal", db_session_factory)
    monkeypatch.setattr("app.api.v1.profiles.SessionLocal", db_session_factory)
    monkeypatch.setattr("app.api.v1.searches.SessionLocal", db_session_factory)
    monkeypatch.setattr("app.main.SessionLocal", db_session_factory)
    monkeypatch.setattr("app.services.lead_search.search_google_apify", lambda *_args, **_kwargs: [])
    monkeypatch.setattr("app.services.lead_search.read_public_pages", lambda *_args, **_kwargs: [])
    monkeypatch.setattr("app.services.lead_search.search_companies_apify", lambda *_args, **_kwargs: [])
    monkeypatch.setattr("app.services.lead_search.fetch_website_text", lambda *_args, **_kwargs: "")

    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        with db_session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = _override_get_db

    with TestClient(app) as test_client:
        yield test_client
