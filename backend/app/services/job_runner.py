from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import AppError
from app.models.job import Job, JobStatus


class JobContext:
    """Execution context passed to a job handler for reporting progress."""

    def __init__(self, job_id: str, payload: dict[str, Any], db: Session) -> None:
        self.job_id = job_id
        self.payload = payload
        self._db = db

    def update_progress(self, progress: int, step: str) -> None:
        clamped = max(0, min(100, progress))
        job = self._db.get(Job, self.job_id)
        if job is not None:
            job.progress = clamped
            job.current_step = step
            self._db.commit()


JobHandler = Callable[[JobContext], dict[str, Any] | None]


class JobRunner:
    """Persisted job runner that tracks progress in SQLite/Postgres and recovers on restart."""

    def __init__(self) -> None:
        self._handlers: dict[str, JobHandler] = {}

    def register(self, job_type: str, handler: JobHandler) -> None:
        self._handlers[job_type] = handler

    def is_registered(self, job_type: str) -> bool:
        return job_type in self._handlers

    def create_job(self, db: Session, job_type: str, payload: dict[str, Any]) -> Job:
        if not self.is_registered(job_type):
            raise AppError(
                code="unknown_job_type",
                message=f"Unknown job type: {job_type}",
                status_code=400,
            )
        job = Job(
            job_type=job_type,
            status=JobStatus.PENDING.value,
            progress=0,
            payload=payload,
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        return job

    def run_job(self, job_id: str, session_factory: sessionmaker[Session]) -> None:
        with session_factory() as db:
            job = db.get(Job, job_id)
            if job is None:
                return

            handler = self._handlers.get(job.job_type)
            if handler is None:
                job.status = JobStatus.FAILED.value
                job.error = f"No handler registered for job type: {job.job_type}"
                job.finished_at = datetime.now(UTC)
                db.commit()
                return

            job.status = JobStatus.RUNNING.value
            job.started_at = datetime.now(UTC)
            job.current_step = "starting"
            db.commit()

            ctx = JobContext(job_id=job.id, payload=dict(job.payload), db=db)
            try:
                result = handler(ctx)
                db.refresh(job)
                job.status = JobStatus.SUCCEEDED.value
                job.progress = 100
                job.current_step = "completed"
                job.result = result
                job.finished_at = datetime.now(UTC)
                db.commit()
            except Exception as exc:
                db.rollback()
                job = db.get(Job, job_id)
                if job is not None:
                    job.status = JobStatus.FAILED.value
                    job.error = str(exc)
                    job.finished_at = datetime.now(UTC)
                    db.commit()

    def recover_stale_jobs(self, db: Session) -> int:
        """Mark any jobs left in RUNNING state as FAILED after an unclean restart."""
        stmt = select(Job).where(Job.status == JobStatus.RUNNING.value)
        stale_jobs = list(db.scalars(stmt))
        now = datetime.now(UTC)
        for job in stale_jobs:
            job.status = JobStatus.FAILED.value
            job.error = "Interrupted by server restart"
            job.finished_at = now
        if stale_jobs:
            db.commit()
        return len(stale_jobs)


def _echo_handler(ctx: JobContext) -> dict[str, Any]:
    ctx.update_progress(50, "processing")
    return {"echo": ctx.payload}


job_runner = JobRunner()
job_runner.register("echo", _echo_handler)
