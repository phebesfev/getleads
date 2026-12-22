from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, get_db
from app.core.errors import NotFoundError
from app.core.security import get_current_user
from app.core.url_validator import validate_public_url
from app.models.customer_profile import CustomerProfile
from app.models.job import Job
from app.models.user import User
from app.repositories.base import BaseRepository
from app.schemas.job import JobRead
from app.schemas.profile import (
    CustomerProfileCreate,
    CustomerProfileRead,
    CustomerProfileUpdate,
    ProfileFromWebsiteRequest,
)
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



# 
@router.post("", response_model=CustomerProfileRead, status_code=status.HTTP_201_CREATED)
def create_profile(
    body: CustomerProfileCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CustomerProfile:
    profile = CustomerProfile(
        user_id=current_user.id,
        is_reviewed=True,
        **body.model_dump(),
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


@router.get("", response_model=list[CustomerProfileRead])
def list_profiles(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[CustomerProfile]:
    repo = BaseRepository(db, CustomerProfile, current_user.id)
    return repo.list_all(limit=limit, offset=offset)


@router.get("/{profile_id}", response_model=CustomerProfileRead)
def get_profile(
    profile_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CustomerProfile:
    repo = BaseRepository(db, CustomerProfile, current_user.id)
    profile = repo.get_by_id(profile_id)
    if profile is None:
        raise NotFoundError(f"Profile '{profile_id}' not found")
    return profile


@router.patch("/{profile_id}", response_model=CustomerProfileRead)
def update_profile(
    profile_id: str,
    body: CustomerProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CustomerProfile:
    repo = BaseRepository(db, CustomerProfile, current_user.id)
    profile = repo.get_by_id(profile_id)
    if profile is None:
        raise NotFoundError(f"Profile '{profile_id}' not found")

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    profile.is_reviewed = True
    db.commit()
    db.refresh(profile)
    return profile


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_profile(
    profile_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    repo = BaseRepository(db, CustomerProfile, current_user.id)
    profile = repo.get_by_id(profile_id)
    if profile is None:
        raise NotFoundError(f"Profile '{profile_id}' not found")
    db.delete(profile)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)