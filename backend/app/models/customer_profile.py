import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


class CustomerProfile(Base):
    __tablename__ = "customer_profiles"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=False, index=True
    )
    company_name: Mapped[str] = mapped_column(String(150), nullable=False)
    website_url: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    product_description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    industry: Mapped[str] = mapped_column(String(150), nullable=False, default="")
    location: Mapped[str] = mapped_column(String(150), nullable=False, default="")
    target_roles: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    target_industries: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    target_geographies: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    company_size: Mapped[str | None] = mapped_column(String(50), nullable=True)
    extra_criteria: Mapped[str | None] = mapped_column(Text, nullable=True)
    linkedin_profile_urls: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    value_proposition: Mapped[str] = mapped_column(Text, nullable=False, default="")
    pain_points: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    is_reviewed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )