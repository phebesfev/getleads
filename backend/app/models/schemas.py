from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class RunStatus(str, Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class IcpInput(BaseModel):
    company_name: str = Field(..., min_length=1, description="Your company / product name")
    product_description: str = Field(..., min_length=10)
    target_roles: list[str] = Field(default_factory=list, description="e.g. Head of Sales, VP Marketing")
    target_industries: list[str] = Field(default_factory=list)
    target_geographies: list[str] = Field(default_factory=list)
    company_size: Optional[str] = Field(None, description="e.g. 11-50, 51-200")
    extra_criteria: Optional[str] = None
    max_items: int = Field(20, ge=1, le=100, description="Max LinkedIn profiles to pull from Apify search")
    linkedin_profile_urls: list[str] = Field(
        default_factory=list,
        description="Optional LinkedIn profile URLs to enrich via Apify (in addition to search)",
    )
    search_language: str = Field("both", description="Prospect search language: english, amharic, or both")


class Prospect(BaseModel):
    name: Optional[str] = None
    title: Optional[str] = None
    company: Optional[str] = None
    linkedin_url: Optional[str] = None
    location: Optional[str] = None
    fit_score: Optional[float] = None
    fit_reason: Optional[str] = None
    fit_breakdown: dict[str, int] = Field(default_factory=dict)
    fit_evidence: list[str] = Field(default_factory=list)
    fit_gaps: list[str] = Field(default_factory=list)
    raw: dict[str, Any] = Field(default_factory=dict)


class SalesRunCreate(BaseModel):
    icp: IcpInput
    name: Optional[str] = None


class SalesRun(BaseModel):
    id: str
    name: str
    status: RunStatus
    icp: IcpInput
    prospects: list[Prospect] = Field(default_factory=list)
    error: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class HealthResponse(BaseModel):
    status: str
    deepseek_configured: bool
    apify_configured: bool
