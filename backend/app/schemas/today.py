from datetime import datetime

from pydantic import BaseModel


class ReplyToAnswerItem(BaseModel):
    contact_id: str
    lead_id: str
    lead_name: str
    contact_address: str
    reply_text: str
    received_at: datetime


class FollowUpDueItem(BaseModel):
    contact_id: str
    lead_id: str
    lead_name: str
    contact_address: str
    follow_up_at: datetime | None
    follow_up_count: int


class BestNextLeadItem(BaseModel):
    lead_id: str
    name: str
    role: str
    linkedin_url: str
    fit_score: float | None
    fit_reason: str | None


class TodayResponse(BaseModel):
    replies_to_answer: list[ReplyToAnswerItem]
    follow_ups_due: list[FollowUpDueItem]
    best_next_leads: list[BestNextLeadItem]