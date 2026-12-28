from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.models.user import User, UserRole

password_hash = PasswordHash.recommended()
bearer_scheme = HTTPBearer(auto_error=False)
_REVOKED_TOKENS: set[str] = set()


def revoke_token(token: str) -> None:
    _REVOKED_TOKENS.add(token)


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)


def create_access_token(user_id: str, role: str) -> str:
    settings = get_settings()
    expire = datetime.now(UTC) + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": user_id, "role": role, "exp": expire}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def create_password_reset_token(user_id: str) -> str:
    settings = get_settings()
    expire = datetime.now(UTC) + timedelta(minutes=15)
    payload = {"sub": user_id, "purpose": "password_reset", "exp": expire}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def verify_password_reset_token(token: str) -> str:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise AppError("unauthorized", "Invalid or expired reset token", status_code=401) from exc
    if payload.get("purpose") != "password_reset" or not payload.get("sub"):
        raise AppError("unauthorized", "Invalid reset token", status_code=401)
    return str(payload["sub"])


def get_current_user(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    token = creds.credentials if creds is not None else request.cookies.get("access_token")
    if not token:
        raise AppError("unauthorized", "Missing authentication token", status_code=401)
    if token in _REVOKED_TOKENS:
        raise AppError("unauthorized", "Token has been revoked", status_code=401)
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        user_id: str | None = payload.get("sub")
    except jwt.PyJWTError as exc:
        raise AppError("unauthorized", "Invalid or expired token", status_code=401) from exc

    user = db.get(User, user_id) if user_id else None
    if user is None or not user.is_active:
        raise AppError("unauthorized", "User not found or deactivated", status_code=401)
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != UserRole.ADMIN.value:
        raise AppError("forbidden", "Admin role required", status_code=403)
    return user