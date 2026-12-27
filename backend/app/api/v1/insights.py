from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import NotFoundError
from app.core.security import get_current_user
from app.models.insights import Insight
from app.models.outreach import Contact, Reply
from app.models.user import User
from app.repositories.base import BaseRepository
from app.schemas.insights import InsightCreate, InsightRead
from app.services.insights import extract_insight_from_reply, get_relevant_insights

router = APIRouter(prefix="/insights", tags=["insights"])


@router.post(
    "/from-reply/{reply_id}",
    response_model=InsightRead,
    status_code=status.HTTP_201_CREATED,
)
def create_insight_from_reply(
    reply_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Insight:
    row = db.execute(
        select(Reply, Contact)
        .join(Contact, Reply.contact_id == Contact.id)
        .where(Reply.id == reply_id, Contact.user_id == current_user.id)
    ).first()
    if row is None:
        raise NotFoundError(f"Reply '{reply_id}' not found")

    reply, _contact = row[0], row[1]
    outcome = reply.outcome or "unknown"
    category, observation = extract_insight_from_reply(
        db,
        current_user.id,
        reply_text=reply.reply_text,
        channel=reply.channel,
        outcome=outcome,
    )
    insight = Insight(
        user_id=current_user.id,
        reply_id=reply.id,
        category=category,
        channel=reply.channel,
        observation=observation,
        outcome=outcome,
    )
    db.add(insight)
    db.commit()
    db.refresh(insight)
    return insight


@router.post("", response_model=InsightRead, status_code=status.HTTP_201_CREATED)
def create_insight(
    body: InsightCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Insight:
    insight = Insight(
        user_id=current_user.id,
        category=body.category.strip().lower(),
        channel=body.channel.strip().lower(),
        observation=body.observation.strip(),
        outcome=body.outcome.strip().lower(),
    )
    db.add(insight)
    db.commit()
    db.refresh(insight)
    return insight


@router.get("", response_model=list[InsightRead])
def list_insights(
    category: str | None = Query(default=None),
    channel: str | None = Query(default=None),
    outcome: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Insight]:
    return get_relevant_insights(
        db,
        current_user.id,
        category=category,
        channel=channel,
        outcome=outcome,
        limit=limit,
    )


@router.delete("/{insight_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_insight(
    insight_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    repo = BaseRepository(db, Insight, current_user.id)
    insight = repo.get_by_id(insight_id)
    if insight is None:
        raise NotFoundError(f"Insight '{insight_id}' not found")
    db.delete(insight)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)