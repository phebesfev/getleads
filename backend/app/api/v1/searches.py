import csv
import io

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, get_db
from app.core.errors import AppError, NotFoundError
from app.core.security import get_current_user
from app.models.customer_profile import CustomerProfile
from app.models.job import Job
from app.models.outreach import Contact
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


def _job_for_run(db: Session, run_id: str) -> Job | None:
    jobs = db.scalars(
        select(Job).where(Job.job_type == "lead_search").order_by(Job.created_at.desc()).limit(200)
    )
    for job in jobs:
        if str((job.payload or {}).get("run_id") or "") == run_id:
            return job
    return None


def _run_read(db: Session, run: SearchRun) -> SearchRunRead:
    job = _job_for_run(db, run.id)
    return SearchRunRead(
        id=run.id,
        profile_id=run.profile_id,
        user_id=run.user_id,
        status=run.status,
        search_language=run.search_language,
        max_items=run.max_items,
        created_at=run.created_at,
        progress=job.progress if job is not None else (100 if run.status == "succeeded" else 0),
        current_step=job.current_step if job is not None else None,
        error=job.error if job is not None else None,
    )


@router.get("/{run_id}", response_model=SearchRunRead)
def get_search_run(
    run_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SearchRunRead:
    repo = BaseRepository(db, SearchRun, current_user.id)
    run = repo.get_by_id(run_id)
    if run is None:
        raise NotFoundError(f"SearchRun '{run_id}' not found")
    return _run_read(db, run)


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


@router.get("", response_model=list[SearchRunRead])
def list_search_runs(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[SearchRunRead]:
    stmt = (
        select(SearchRun)
        .where(SearchRun.user_id == current_user.id)
        .order_by(SearchRun.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    return [_run_read(db, run) for run in db.scalars(stmt)]


@router.delete("/{run_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_search_run(
    run_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    repo = BaseRepository(db, SearchRun, current_user.id)
    run = repo.get_by_id(run_id)
    if run is None:
        raise NotFoundError(f"SearchRun '{run_id}' not found")

    leads = list(db.scalars(select(Lead).where(Lead.run_id == run.id)))
    lead_ids = [lead.id for lead in leads]
    contacted_ids = set(
        db.scalars(select(Contact.lead_id).where(Contact.lead_id.in_(lead_ids)))
    ) if lead_ids else set()

    for lead in leads:
        if lead.id in contacted_ids:
            # BR-15: keep contacted leads (and their contacts)
            lead.run_id = None
        else:
            db.execute(delete(LeadEvidence).where(LeadEvidence.lead_id == lead.id))
            db.delete(lead)

    db.flush()
    db.delete(run)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{run_id}/export")
def export_search_leads_csv(
    run_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    repo = BaseRepository(db, SearchRun, current_user.id)
    run = repo.get_by_id(run_id)
    if run is None:
        raise NotFoundError(f"SearchRun '{run_id}' not found")

    rows = db.execute(
        select(Lead, Company.name)
        .join(Company, Lead.company_id == Company.id)
        .where(Lead.run_id == run.id)
    ).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["lead_id", "name", "role", "company", "linkedin_url", "fit_score", "fit_reason"]
    )
    for lead, company_name in rows:
        writer.writerow(
            [
                lead.id,
                lead.name,
                lead.role,
                company_name,
                lead.linkedin_url,
                "" if lead.fit_score is None else float(lead.fit_score),
                lead.fit_reason or "",
            ]
        )

    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="leads-{run.id}.csv"'},
    )