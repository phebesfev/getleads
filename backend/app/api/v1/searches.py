from fastapi import APIRouter, BackgroundTasks, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, get_db
from app.core.errors import AppError, NotFoundError
from app.core.security import get_current_user
from app.models.customer_profile import CustomerProfile
from app.models.job import Job
from app.models.search import Company, Lead, LeadEvidence, SearchRun
from app.models.user import User
from app.repositories.base import BaseRepository
from app.schemas.job import JobRead
from app.schemas.search import LeadRead, SearchRunRead, SearchStartRequest
from app.services import lead_search  # noqa: F401  # registers handler
from app.services.job_runner import job_runner

router = APIRouter(prefix="/searches", tags=["searches"])


@router.post("", response_model=JobRead, status_code=status.HTTP_201_CREATED)
def start_search(
    body: SearchStartRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Job:
    profile_repo = BaseRepository(db, CustomerProfile, current_user.id)
    profile = profile_repo.get_by_id(body.profile_id)
    if profile is None:
        raise NotFoundError(f"Profile '{body.profile_id}' not found")
    if not profile.is_reviewed:
        raise AppError(
            "profile_not_reviewed",
            "Profile must be reviewed before starting a search (BR-08)",
            status_code=400,
        )

    run = SearchRun(
        profile_id=profile.id,
        user_id=current_user.id,
        status="pending",
        search_language=body.search_language,
        max_items=body.max_items,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    job = job_runner.create_job(
        db,
        job_type="lead_search",
        payload={
            "run_id": run.id,
            "profile_id": profile.id,
            "user_id": current_user.id,
            "max_items": body.max_items,
        },
    )
    job.user_id = current_user.id
    db.commit()
    db.refresh(job)

    background_tasks.add_task(job_runner.run_job, job.id, SessionLocal)
    return job


@router.get("/{run_id}", response_model=SearchRunRead)
def get_search_run(
    run_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SearchRun:
    repo = BaseRepository(db, SearchRun, current_user.id)
    run = repo.get_by_id(run_id)
    if run is None:
        raise NotFoundError(f"SearchRun '{run_id}' not found")
    return run


@router.get("/{run_id}/leads", response_model=list[LeadRead])
def list_search_leads(
    run_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[LeadRead]:
    repo = BaseRepository(db, SearchRun, current_user.id)
    run = repo.get_by_id(run_id)
    if run is None:
        raise NotFoundError(f"SearchRun '{run_id}' not found")

    stmt = (
        select(Lead, Company.name, LeadEvidence)
        .join(Company, Lead.company_id == Company.id)
        .outerjoin(LeadEvidence, LeadEvidence.lead_id == Lead.id)
        .where(Lead.run_id == run.id)
    )
    rows = db.execute(stmt).all()
    return [
        LeadRead(
            id=lead.id,
            run_id=lead.run_id,
            company_id=lead.company_id,
            company_name=company_name,
            name=lead.name,
            role=lead.role,
            linkedin_url=lead.linkedin_url,
            fit_score=float(lead.fit_score) if lead.fit_score is not None else None,
            fit_reason=lead.fit_reason,
            factors=evidence.factors if evidence else {},
            claims=evidence.claims if evidence else [],
            unknowns=evidence.unknowns if evidence else [],
        )
        for lead, company_name, evidence in rows
    ]