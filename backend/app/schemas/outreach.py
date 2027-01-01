from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ContactCreate(BaseModel):
    lead_id: str
    contact_address: str = Field(default="", max_length=255)
    channel: str = Field(default="email", pattern="^(email|linkedin|sms)$")


class ContactUpdate(BaseModel):
    contact_address: str | None = Field(default=None, max_length=255)
    channel: str | None = Field(default=None, pattern="^(email|linkedin|sms)$")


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
    channel: str = Field(default="email", pattern="^(email|linkedin|sms)$")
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
    outbound_message_id: str | None = None
    created_at: datetime


class ReplyCreate(BaseModel):
    contact_id: str
    reply_text: str = Field(..., min_length=1)
    channel: str = Field(default="linkedin", pattern="^(email|linkedin|sms|phone)$")
    asks_to_stop: bool = False


class ReplyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    contact_id: str
    reply_text: str
    channel: str
    outcome: str | None
    asks_to_stop: bool
    external_message_id: str | None
    received_at: datetime


class ReplySyncResult(BaseModel):
    synced: int
    skipped_duplicates: int

class ReplyClassifySuggestion(BaseModel):
    suggested_outcome: str
    reason: str


class ReplyConfirmRequest(BaseModel):
    outcome: str = Field(..., pattern="^(interested|not_now|wrong_person|unsubscribe)$")