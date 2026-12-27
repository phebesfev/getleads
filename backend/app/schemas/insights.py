from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class InsightCreate(BaseModel):
    category: str = Field(..., min_length=1, max_length=40)
    channel: str = Field(default="email", pattern="^(email|linkedin|sms|phone)$")
    observation: str = Field(..., min_length=1)
    outcome: str = Field(default="", max_length=20)


class InsightRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    reply_id: str | None
    category: str
    channel: str
    observation: str
    outcome: str
    created_at: datetime