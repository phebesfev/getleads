from pydantic import BaseModel, Field


class UserSettingsUpdate(BaseModel):
    interface_language: str | None = Field(default=None, min_length=2, max_length=5)
    follow_up_days: int | None = Field(default=None, ge=1, le=90)
    max_follow_ups: int | None = Field(default=None, ge=0, le=10)
    sender_name: str | None = Field(default=None, max_length=150)
    sender_email: str | None = Field(default=None, max_length=255)
    smtp_host: str | None = Field(default=None, max_length=255)
    smtp_port: int | None = Field(default=None, ge=1, le=65535)
    smtp_username: str | None = Field(default=None, max_length=255)
    smtp_password: str | None = Field(default=None, max_length=512)
    smtp_use_tls: bool | None = None


class UserSettingsRead(BaseModel):
    interface_language: str
    follow_up_days: int
    max_follow_ups: int
    sender_name: str
    sender_email: str
    smtp_host: str
    smtp_port: int
    smtp_username: str
    has_smtp_password: bool
    smtp_use_tls: bool