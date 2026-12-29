from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError, NotFoundError
from app.core.security import hash_password, require_admin
from app.models.user import User
from app.schemas.auth import AdminUserCreate, AdminUserUpdate, UserRead

router = APIRouter(
    prefix="/admin/users",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)


@router.get("", response_model=list[UserRead])
def list_users(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[User]:
    stmt = select(User).order_by(User.created_at.desc()).offset(offset).limit(limit)
    return list(db.scalars(stmt))


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(body: AdminUserCreate, db: Session = Depends(get_db)) -> User:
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
        role=body.role.value,
        is_active=body.is_active,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.patch("/{user_id}", response_model=UserRead)
def update_user(
    user_id: str,
    body: AdminUserUpdate,
    db: Session = Depends(get_db),
) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError(f"User '{user_id}' not found")

    if body.role is not None:
        user.role = body.role.value
    if body.is_active is not None:
        user.is_active = body.is_active

    db.commit()
    db.refresh(user)
    return user