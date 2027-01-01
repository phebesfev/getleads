from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SearchStartRequest(BaseModel):
    profile_id: str
    max_items: int = Field(default=20, ge=1, le=100)
    search_language: str = Field(default="en", min_length=2, max_length=10)


class LeadRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    run_id: str | None
    company_id: str
    company_name: str = ""
    name: str
    role: str
    linkedin_url: str
    fit_score: float | None = None
    fit_reason: str | None = None
    factors: dict[str, int] = Field(default_factory=dict)
    claims: list[dict[str, str]] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)


class SearchRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    profile_id: str
    user_id: str
    status: str
    search_language: str
    max_items: int
    created_at: datetime
    progress: int = 0
    current_step: str | None = None
    error: str | None = None