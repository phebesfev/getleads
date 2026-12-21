from typing import Generic, TypeVar

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import Base

ModelT = TypeVar("ModelT", bound=Base)


class BaseRepository(Generic[ModelT]):
    """Base repository that enforces user_id scoping on every query."""

    def __init__(self, db: Session, model: type[ModelT], user_id: str) -> None:
        self.db = db
        self.model = model
        self.user_id = user_id

    def get_by_id(self, record_id: str) -> ModelT | None:
        stmt = select(self.model).where(
            self.model.id == record_id,  # type: ignore[attr-defined]
            self.model.user_id == self.user_id,  # type: ignore[attr-defined]
        )
        return self.db.scalar(stmt)

    def list_all(self, limit: int = 50, offset: int = 0) -> list[ModelT]:
        stmt = (
            select(self.model)
            .where(self.model.user_id == self.user_id)  # type: ignore[attr-defined]
            .offset(offset)
            .limit(limit)
        )
        return list(self.db.scalars(stmt))