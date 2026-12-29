from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.smtp import send_email_smtp
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import (
    bearer_scheme,
    create_access_token,
    create_password_reset_token,
    get_current_user,
    hash_password,
    revoke_token,
    verify_password,
    verify_password_reset_token,
)
from app.models.user import User, UserRole
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserRead,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, db: Session = Depends(get_db)) -> User:
    email = body.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise AppError("conflict", "Email already registered", status_code=409)

    phone = body.phone_number.strip() if body.phone_number and body.phone_number.strip() else None
    if phone is not None and db.scalar(select(User).where(User.phone_number == phone)) is not None:
        raise AppError("conflict", "Phone number already registered", status_code=409)

    user = User(
        full_name=body.full_name.strip(),
        email=email,
        phone_number=phone,
        hashed_password=hash_password(body.password),
        company_name=body.company_name.strip(),
        company_role=body.company_role.strip(),
        role=UserRole.SELLER.value,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
def login(
    body: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    email = body.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(body.password, user.hashed_password):
        raise AppError("unauthorized", "Invalid email or password", status_code=401)
    if not user.is_active:
        raise AppError("unauthorized", "Account is deactivated", status_code=401)

    token = create_access_token(user.id, user.role)
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        samesite="lax",
        path="/",
    )
    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserRead)
def me(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    _current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    token = creds.credentials if creds is not None else request.cookies.get("access_token")
    if token:
        revoke_token(token)
    response.delete_cookie("access_token", path="/")
    return {"message": "Logged out successfully."}


@router.post("/forgot-password")
def forgot_password(
    body: ForgotPasswordRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    settings = get_settings()
    if not settings.smtp_host or not settings.smtp_from_email:
        raise AppError(
            "mailbox_not_configured",
            "System SMTP settings are not configured",
            status_code=503,
        )

    email = body.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is not None and user.is_active:
        token = create_password_reset_token(user.id)
        reset_link = f"{settings.frontend_url.rstrip('/')}/reset-password?token={token}"
        send_email_smtp(
            host=settings.smtp_host,
            port=settings.smtp_port,
            username=settings.smtp_username,
            password=settings.smtp_password,
            use_tls=settings.smtp_use_tls,
            from_name=settings.app_name,
            from_email=settings.smtp_from_email,
            to_email=user.email,
            subject="Reset your GetLeads password",
            body=(
                f"Hi,\n\nUse the link below to reset your password (valid for 15 minutes):\n\n"
                f"{reset_link}\n\nIf you did not request this, you can ignore this email."
            ),
        )
    return {"message": "If an account exists, a reset link has been sent."}


@router.post("/reset-password")
def reset_password(
    body: ResetPasswordRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    user_id = verify_password_reset_token(body.token)
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise AppError("unauthorized", "User not found or deactivated", status_code=401)
    user.hashed_password = hash_password(body.new_password)
    db.commit()
    return {"message": "Password updated successfully."}