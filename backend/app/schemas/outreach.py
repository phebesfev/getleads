from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ContactCreate(BaseModel):
    lead_id: str
    contact_address: str = Field(default="", max_length=255)
    channel: str = Field(default="email", pattern="^(email|linkedin)$")


class ContactUpdate(BaseModel):
    contact_address: str | None = Field(default=None, max_length=255)
    channel: str | None = Field(default=None, pattern="^(email|linkedin)$")


class ContactRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    lead_id: str
    contact_address: str
    status: str
    channel: str
    follow_up_at: datetime | None
    follow_up_count: int
    created_at: datetime


class MessageDraftRequest(BaseModel):
    channel: str = Field(default="email", pattern="^(email|linkedin)$")
    language: str = Field(default="en", min_length=2, max_length=10)


class MessageUpdate(BaseModel):
    subject: str | None = Field(default=None, max_length=255)
    body: str | None = Field(default=None, min_length=1)


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    contact_id: str
    channel: str
    language: str
    subject: str
    body: str
    version: int
    is_approved: bool
    approved_at: datetime | None
    approved_version: int | None
    status: str
    sent_at: datetime | None
    created_at: datetime