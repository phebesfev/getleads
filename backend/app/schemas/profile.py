from pydantic import BaseModel, Field


class ProfileFromWebsiteRequest(BaseModel):
    url: str = Field(..., min_length=4, max_length=2048)


class DraftProfile(BaseModel):
    company_name: str = ""
    website_url: str = ""
    summary: str = ""
    product_description: str = ""
    target_buyers: list[str] = Field(default_factory=list)
    value_proposition: str = ""
    pain_points: list[str] = Field(default_factory=list)