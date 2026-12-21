from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, get_db
from app.core.errors import NotFoundError
from app.models.job import Job
from app.schemas.job import JobCreate, JobRead
from app.services.job_runner import job_runner

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("", response_model=JobRead, status_code=status.HTTP_201_CREATED)
def create_job(
    body: JobCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> Job:
    job = job_runner.create_job(db, job_type=body.job_type, payload=body.payload)
    background_tasks.add_task(job_runner.run_job, job.id, SessionLocal)
    return job


@router.get("/{job_id}", response_model=JobRead)
def get_job(job_id: str, db: Session = Depends(get_db)) -> Job:
    job = db.get(Job, job_id)
    if job is None:
        raise NotFoundError(f"Job '{job_id}' not found")
    return job


@router.get("", response_model=list[JobRead])
def list_jobs(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[Job]:
    stmt = select(Job).order_by(Job.created_at.desc()).offset(offset).limit(limit)
    return list(db.scalars(stmt))
