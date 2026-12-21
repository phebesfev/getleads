from fastapi import APIRouter, BackgroundTasks, Depends, status
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, get_db
from app.core.security import get_current_user
from app.core.url_validator import validate_public_url
from app.models.job import Job
from app.models.user import User
from app.schemas.job import JobRead
from app.schemas.profile import ProfileFromWebsiteRequest
from app.services import profile_from_website  # noqa: F401  # registers handler
from app.services.job_runner import job_runner

router = APIRouter(prefix="/profiles", tags=["profiles"])


@router.post("/from-website", response_model=JobRead, status_code=status.HTTP_201_CREATED)
def create_profile_from_website(
    body: ProfileFromWebsiteRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Job:
    safe_url = validate_public_url(body.url)
    job = job_runner.create_job(
        db,
        job_type="profile_from_website",
        payload={"url": safe_url},
    )
    job.user_id = current_user.id
    db.commit()
    db.refresh(job)

    background_tasks.add_task(job_runner.run_job, job.id, SessionLocal)
    return job