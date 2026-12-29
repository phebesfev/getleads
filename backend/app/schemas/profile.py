from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProfileFromWebsiteRequest(BaseModel):
    url: str = Field(..., min_length=4, max_length=2048)


class DraftProfile(BaseModel):
    company_name: str = ""
    website_url: str = ""
    summary: str = ""
    product_description: str = ""
    industry: str = ""
    location: str = ""
    target_buyers: list[str] = Field(default_factory=list)
    target_industries: list[str] = Field(default_factory=list)
    target_geographies: list[str] = Field(default_factory=list)
    company_size: str | None = None
    extra_criteria: str | None = None
    linkedin_profile_urls: list[str] = Field(default_factory=list)
    value_proposition: str = ""
    pain_points: list[str] = Field(default_factory=list)

class CustomerProfileCreate(BaseModel):
    company_name: str = Field(..., min_length=1, max_length=150)
    website_url: str = Field(default="", max_length=500)
    summary: str = ""
    product_description: str = ""
    industry: str = Field(default="", max_length=150)
    location: str = Field(default="", max_length=150)
    target_roles: list[str] = Field(default_factory=list)
    target_industries: list[str] = Field(default_factory=list)
    target_geographies: list[str] = Field(default_factory=list)
    company_size: str | None = Field(default=None, max_length=50)
    extra_criteria: str | None = None
    linkedin_profile_urls: list[str] = Field(default_factory=list)
    value_proposition: str = ""
    pain_points: list[str] = Field(default_factory=list)
class CustomerProfileUpdate(BaseModel):
    company_name: str | None = Field(default=None, min_length=1, max_length=150)
    website_url: str | None = Field(default=None, max_length=500)
    summary: str | None = None
    product_description: str | None = None
    industry: str | None = Field(default=None, max_length=150)
    location: str | None = Field(default=None, max_length=150)
    target_roles: list[str] | None = None
    target_industries: list[str] | None = None
    target_geographies: list[str] | None = None
    company_size: str | None = Field(default=None, max_length=50)
    extra_criteria: str | None = None
    linkedin_profile_urls: list[str] | None = None
    value_proposition: str | None = None
    pain_points: list[str] | None = None
class CustomerProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    user_id: str
    company_name: str
    website_url: str
    summary: str
    product_description: str
    industry: str
    location: str
    target_roles: list[str]
    target_industries: list[str]
    target_geographies: list[str]
    company_size: str | None
    extra_criteria: str | None
    linkedin_profile_urls: list[str]
    value_proposition: str
    pain_points: list[str]
    is_reviewed: bool
    created_at: datetime
    updated_at: datetime