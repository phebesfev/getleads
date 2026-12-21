from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.models.job import Job, JobStatus
from app.services.job_runner import job_runner


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["database"] == "ok"
    assert set(data["keys"].keys()) == {"apify", "deepseek", "openai"}
    assert all(isinstance(v, bool) for v in data["keys"].values())


def test_openapi_is_live(client: TestClient) -> None:
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    schema = resp.json()
    assert schema["info"]["title"] == "GetLeads"
    assert "/api/v1/jobs" in schema["paths"]


def test_error_format_not_found_and_validation(client: TestClient) -> None:
    resp = client.get("/api/v1/jobs/nonexistent-id")
    assert resp.status_code == 404
    body = resp.json()
    assert body["error"]["code"] == "not_found"
    assert "nonexistent-id" in body["error"]["message"]

    bad_resp = client.post("/api/v1/jobs", json={"job_type": ""})
    assert bad_resp.status_code == 422
    bad_body = bad_resp.json()
    assert bad_body["error"]["code"] == "validation_error"
    assert isinstance(bad_body["error"]["details"], list)


def test_create_run_and_read_echo_job(client: TestClient) -> None:
    create_resp = client.post(
        "/api/v1/jobs",
        json={"job_type": "echo", "payload": {"hello": "world"}},
    )
    assert create_resp.status_code == 201
    job_id = create_resp.json()["id"]

    # TestClient runs BackgroundTasks before returning, so the job is already complete.
    get_resp = client.get(f"/api/v1/jobs/{job_id}")
    assert get_resp.status_code == 200
    job = get_resp.json()
    assert job["status"] == JobStatus.SUCCEEDED.value
    assert job["progress"] == 100
    assert job["result"] == {"echo": {"hello": "world"}}

    list_resp = client.get("/api/v1/jobs")
    assert list_resp.status_code == 200
    assert any(item["id"] == job_id for item in list_resp.json())


def test_recover_stale_jobs_marks_running_as_failed(
    db_session_factory: sessionmaker[Session],
) -> None:
    with db_session_factory() as db:
        stale = Job(job_type="echo", status=JobStatus.RUNNING.value, progress=40)
        db.add(stale)
        db.commit()
        stale_id = stale.id

    with db_session_factory() as db:
        recovered = job_runner.recover_stale_jobs(db)
        assert recovered == 1
        updated = db.get(Job, stale_id)
        assert updated is not None
        assert updated.status == JobStatus.FAILED.value
        assert updated.error == "Interrupted by server restart"
        assert updated.finished_at is not None
