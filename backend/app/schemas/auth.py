from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.user import UserRole


def _validate_password_strength(value: str) -> str:
    if not any(ch.isalpha() for ch in value) or not any(ch.isdigit() for ch in value):
        raise ValueError("Password must contain at least one letter and one number")
    return value


class RegisterRequest(BaseModel):
    full_name: str = Field(default="", max_length=100)
    email: str = Field(..., min_length=3, max_length=255)
    phone_number: str | None = Field(default=None, max_length=20)
    password: str = Field(..., min_length=8, max_length=128)
    company_name: str = Field(default="", max_length=150)
    company_role: str = Field(default="", max_length=100)

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return _validate_password_strength(value)


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    full_name: str
    email: str
    phone_number: str | None
    company_name: str
    company_role: str
    role: UserRole
    is_active: bool


class AdminUserCreate(BaseModel):
    full_name: str = Field(default="", max_length=100)
    email: str = Field(..., min_length=3, max_length=255)
    phone_number: str | None = Field(default=None, max_length=20)
    password: str = Field(..., min_length=8, max_length=128)
    company_name: str = Field(default="", max_length=150)
    company_role: str = Field(default="", max_length=100)

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return _validate_password_strength(value)
    role: UserRole = UserRole.SELLER
    is_active: bool = True


class AdminUserUpdate(BaseModel):
    role: UserRole | None = None
    is_active: bool | None = None


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_new_password(cls, value: str) -> str:
        return _validate_password_strength(value)